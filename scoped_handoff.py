"""Strict, scope-bound handoff packets. No title search, diary or legacy fallbacks."""
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
import json
import re

# Synthetic offline IDs. Replace in a private deployment only.
ROUTES = {k: dict(id="sample-" + k, folder_id="sample-folder", max_chars=600)
          for k in ("daily", "intimate")}
CASES = {"id": "sample-cases"}
PREFIX = "<!--handoff:v1 "


class HandoffGap(ValueError):
    """The caller must use present context only; never retry using another scope."""


def _stamp(value):
    try:
        stamp = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    except (TypeError, ValueError) as e:
        raise HandoffGap("missing or malformed coverage") from e
    if stamp.utcoffset() is None:
        raise HandoffGap("timezone required")
    return stamp


def _route(scope):
    if (scope not in ("daily", "intimate") or set(ROUTES) != {"daily", "intimate"}
            or len({v["id"] for v in ROUTES.values()} | {CASES["id"]}) != 3):
        raise HandoffGap("explicit, distinct handoff scope required")
    return ROUTES[scope]


def _unique(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise HandoffGap("duplicate header fields")
    return values


@dataclass(frozen=True)
class Packet:
    scope: str
    revision: int
    covered_until: str | None
    source_id: str
    track: str
    body: str = field(repr=False)
    status: str = "verified"

    def __post_init__(self):
        route = _route(self.scope)
        if (type(self.revision) is not int or self.revision < 1
                or self.track not in ("real", "parallel", "unknown")
                or not isinstance(self.source_id, str)
                or not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,150}", self.source_id)
                or self.source_id in {v["id"] for v in ROUTES.values()} | {CASES["id"]}
                or not isinstance(self.body, str) or not self.body.strip() or PREFIX in self.body):
            raise HandoffGap("invalid packet")
        if self.status == "verified" and isinstance(self.covered_until, str):
            _stamp(self.covered_until)
        elif self.status != "unverified" or self.covered_until is not None:
            raise HandoffGap("invalid coverage status")
        if len(self.encode()) > route["max_chars"]:
            raise HandoffGap("opening card exceeds budget")

    def encode(self):
        fields = {k: getattr(self, k) for k in
                  ("scope", "revision", "covered_until", "source_id", "track")}
        if self.status != "verified":
            fields["status"] = self.status
        return PREFIX + json.dumps(fields, separators=(",", ":")) + "-->\n" + self.body

    @classmethod
    def parse(cls, text, scope):
        if not isinstance(text, str) or len(text) > _route(scope)["max_chars"]:
            raise HandoffGap("missing or oversized packet")
        first, _, body = text.partition("\n")
        if not first.startswith(PREFIX) or not first.endswith("-->"):
            raise HandoffGap("untyped handoff")
        try:
            head = json.loads(first[len(PREFIX):-3], object_pairs_hook=_unique)
            if not isinstance(head, dict) or head.get("scope") != scope:
                raise HandoffGap("misrouted handoff")
            return cls(body=body, **head)
        except (TypeError, ValueError, RecursionError) as e:
            raise HandoffGap("invalid handoff header") from e

    def check_fresh(self, latest=None, track=None):
        if (self.status != "verified" or self.track == "unknown"
                or (track is not None and self.track != track)
                or (latest is not None and _stamp(self.covered_until) < _stamp(latest))):
            raise HandoffGap("unverified, wrong track, or behind latest evidence")

    def check_after(self, previous):
        if (previous.scope != self.scope or self.revision <= previous.revision
                or self.covered_until is None
                or (previous.covered_until is not None
                    and _stamp(self.covered_until) < _stamp(previous.covered_until))):
            raise HandoffGap("revision or coverage regression")


class ScopedHandoffs:
    """fetch(id) supplies complete text plus verified transport metadata."""
    def __init__(self, fetch):
        self.fetch = fetch
        self.watermarks = {}

    def _load(self, scope):
        route = _route(scope)
        payload = self.fetch(route["id"])
        if (not isinstance(payload, dict) or payload.get("id") != route["id"]
                or payload.get("parent_ids") != [route["folder_id"]]
                or payload.get("shared") is not False or payload.get("truncated")
                or payload.get("complete") is not True):
            raise HandoffGap("wrong source, privacy, or incomplete read")
        return Packet.parse(payload.get("content"), scope), payload

    def _mark(self, packet):
        stamp = _stamp(packet.covered_until) if packet.covered_until is not None else None
        fingerprint = sha256(packet.encode().encode("utf-8")).digest()
        old = self.watermarks.get(packet.scope)
        if old and (packet.revision < old[0] or (old[1] and (not stamp or stamp < old[1]))
                    or (packet.revision == old[0] and fingerprint != old[2])):
            raise HandoffGap("cached revision conflict")
        self.watermarks[packet.scope] = packet.revision, stamp, fingerprint

    def inspect(self, scope):
        """Inspect a snapshot without certifying it as current."""
        packet, _ = self._load(scope)
        self._mark(packet)
        return packet

    def read(self, scope, *, latest=None, track=None):
        if latest is None:
            raise HandoffGap("independent coverage required; inspect metadata only")
        packet, _ = self._load(scope)
        packet.check_fresh(latest, track)
        self._mark(packet)
        return packet

    def publish(self, transport, scope, packet, *, evidence):
        """Evidence comes from the host's verified checkpoint, not a search result."""
        if packet.scope != scope or not isinstance(evidence, dict):
            raise HandoffGap("cross-scope or unverified publication")
        if (evidence.get("verified") is not True or evidence.get("scope") != scope
                or evidence.get("track") != packet.track
                or evidence.get("source_id") != packet.source_id
                or _stamp(evidence.get("covered_until")) != _stamp(packet.covered_until)):
            raise HandoffGap("unverified or mismatched checkpoint")
        packet.check_fresh(evidence["covered_until"], evidence["track"])
        prior, raw = self._load(scope)
        self._mark(prior)
        if prior != packet:
            packet.check_after(prior)
            if packet.revision != prior.revision + 1:
                raise HandoffGap("reread and rebase")
            if (prior.body, prior.source_id, prior.track, prior.covered_until) == (
                    packet.body, packet.source_id, packet.track, packet.covered_until):
                raise HandoffGap("revision-only duplicate")
            expected = raw.get("revision")
            if not isinstance(expected, str) or not expected.strip():
                raise HandoffGap("conditional writes unavailable")
            key = _route(scope)["id"]
            if transport.backup(key, expected_revision=expected) is not True:
                raise HandoffGap("private backup unavailable")
            transport.write(key, packet.encode().encode("utf-8"), expected_revision=expected)
        verified, raw = self._load(scope)
        if verified != packet:
            raise HandoffGap("publication readback mismatch")
        if raw["content"] != packet.encode():
            raise HandoffGap("byte mismatch")
        self._mark(verified)
        return verified

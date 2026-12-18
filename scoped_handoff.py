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


@dataclass(frozen=True)
class Checkpoint:
    """Independent event coverage verified by the source host."""
    scope: str
    track: str
    source_id: str
    covered_until: str
    anchor: str


class HandoffReceipts:
    """Optional host workflow; does not schedule reads or writes.

    resolve(scope, reference) verifies an exact same-scope source record and
    returns Checkpoint. It must not infer coverage from provider timestamps,
    the card being checked, or search results.
    """
    def __init__(self, fetch, resolve, transport=None):
        self.cards = ScopedHandoffs(fetch)
        self.resolve = resolve
        self.transport = transport
        self.latest = {}

    def _source(self, scope, track, ref, *, writing=False):
        if track not in ("real", "parallel") or not isinstance(ref, str) or not ref.strip():
            raise HandoffGap("explicit track and source reference required")
        c = self.resolve(scope, ref)
        if (not isinstance(c, Checkpoint) or c.scope != scope or c.track != track
                or not isinstance(c.source_id, str)
                or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,150}", c.source_id)
                or c.source_id in {v["id"] for v in ROUTES.values()} | {CASES["id"]}
                or not isinstance(c.anchor, str) or not c.anchor.strip()):
            raise HandoffGap("independent same-purpose source required")
        stamp, key = _stamp(c.covered_until), (scope, track)
        if key in self.latest:
            newest, prior = self.latest[key]
            if stamp < newest:
                if writing or prior is None:
                    raise HandoffGap("newer or conflicting checkpoint")
                return prior
            if stamp == newest and (prior is None or (c.source_id, c.anchor) !=
                                    (prior.source_id, prior.anchor)):
                self.latest[key] = (stamp, None)
                raise HandoffGap("conflicting checkpoint at same coverage")
        self.latest[key] = (stamp, c)
        return c

    @staticmethod
    def _report(status, scope, card=None):
        return dict(status=status, scope=scope, revision=card.revision if card else None,
                    covered_until=card.covered_until if card else None)

    def check(self, scope, *, track=None, reference=None):
        """Return a receipt and a packet only when its scoped coverage is verified."""
        if scope not in ("daily", "intimate"):
            return self._report("scope_required", None), None
        try:
            card = self.cards.inspect(scope)
        except (ValueError, OSError, KeyError, TypeError, RuntimeError):
            return self._report("unavailable", scope), None
        try:
            e = self._source(scope, track, reference)
        except (ValueError, OSError, KeyError, TypeError, RuntimeError):
            return self._report("unverified", scope, card), None
        if (card.status != "verified" or card.track != track
                or _stamp(card.covered_until) < _stamp(e.covered_until)
                or (_stamp(card.covered_until) == _stamp(e.covered_until) and card.source_id != e.source_id)):
            return self._report("stale", scope, card), None
        return self._report("current", scope, card), card

    def publish_saved(self, scope, *, track, reference, summary):
        """Only report published after a same-ID, exact post-write readback."""
        if scope not in ("daily", "intimate"):
            return self._report("scope_required", None)
        try:
            e = self._source(scope, track, reference, writing=True)
            if self.transport is None:
                return self._report("draft_only", scope)
            prior = self.cards.inspect(scope)
            same = (prior.source_id, prior.track, prior.body) == (e.source_id, track, summary)
            if prior.covered_until is not None:
                old, new = _stamp(prior.covered_until), _stamp(e.covered_until)
                if old > new or (old == new and not same):
                    return self._report("draft_only", scope, prior)
            candidate = prior if (same and prior.covered_until is not None and
                                  _stamp(prior.covered_until) == _stamp(e.covered_until)) else Packet(
                scope, prior.revision + 1, e.covered_until, e.source_id, track, summary)
        except (ValueError, OSError, KeyError, TypeError, RuntimeError):
            return self._report("draft_only", scope)
        try:
            saved = self.cards.publish(self.transport, scope, candidate, evidence=dict(
                verified=True, scope=scope, track=track, source_id=e.source_id,
                covered_until=e.covered_until))
        except (ValueError, OSError, KeyError, TypeError, RuntimeError):
            return self._report("write_unconfirmed", scope, prior)
        return self._report("published", scope, saved)

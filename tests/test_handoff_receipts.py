import unittest
from dataclasses import replace

from scoped_handoff import Checkpoint, HandoffReceipts, Packet, ROUTES

OLD = "2030-01-01T10:00:00+00:00"
NEW = "2030-01-02T10:00:00+00:00"


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.prior = Packet("daily", 1, OLD, "sample-a", "parallel", "toy truck")
        self.card = self.prior
        self.rev = "test-rev"
        self.reads = []
        self.writes = 0
        self.fail_readback = False
        self.sources = {
            "receipt-a": Checkpoint("daily", "parallel", "sample-a", OLD, "event-a"),
            "receipt-b": Checkpoint("daily", "parallel", "sample-b", NEW, "event-b"),
            "receipt-x": Checkpoint("intimate", "parallel", "sample-x", NEW, "event-x"),
        }
        self.flow = HandoffReceipts(self.fetch, lambda scope, ref: self.sources.get(ref), self)

    def fetch(self, key):
        self.reads.append(key)
        self.assertEqual(key, ROUTES["daily"]["id"])
        return dict(id=key, parent_ids=[ROUTES["daily"]["folder_id"]], complete=True,
                    shared=False, revision=self.rev, content=self.card.encode())

    def backup(self, key, *, expected_revision):
        return key == ROUTES["daily"]["id"] and expected_revision == self.rev

    def write(self, key, body, *, expected_revision):
        self.assertTrue(self.backup(key, expected_revision=expected_revision))
        self.writes += 1
        if not self.fail_readback:
            self.card = Packet.parse(body.decode(), "daily")
            self.rev = "test-rev-next"

    def publish(self, ref="receipt-b"):
        return self.flow.publish_saved("daily", track="parallel", reference=ref, summary="toy rocket")

    def test_freshness_remembers_newer_evidence(self):
        for ref, status in [("receipt-a", "current"), ("receipt-b", "stale"), ("receipt-a", "stale")]:
            receipt, packet = self.flow.check("daily", track="parallel", reference=ref)
            self.assertEqual(receipt["status"], status)
            self.assertEqual(packet is None, status != "current")
        self.assertEqual(self.publish("receipt-a")["status"], "draft_only")
        self.assertEqual(self.writes, 0)

    def test_other_scope_and_missing_proof_never_return_a_packet(self):
        self.assertEqual(self.flow.check(None)[0]["status"], "scope_required")
        self.assertFalse(self.reads)
        for ref in (None, "unverified", "receipt-x"):
            receipt, packet = self.flow.check("daily", track="parallel", reference=ref)
            self.assertEqual(receipt["status"], "unverified")
            self.assertIsNone(packet)
        self.assertEqual(self.publish("receipt-x")["status"], "draft_only")

    def test_only_matching_readback_is_published(self):
        self.flow.transport = None
        self.assertEqual(self.publish()["status"], "draft_only")
        self.flow.transport = self
        self.fail_readback = True
        self.assertEqual(self.publish()["status"], "write_unconfirmed")
        self.assertEqual(self.card, self.prior)
        self.fail_readback = False
        self.assertEqual(self.publish()["status"], "published")
        self.assertEqual(self.publish()["status"], "published")
        self.assertEqual(self.writes, 2)  # one false success and one write
        receipt, packet = self.flow.check("daily", track="parallel", reference="receipt-b")
        self.assertEqual((receipt["status"], packet.body), ("current", "toy rocket"))

    def test_same_time_conflicting_proof_is_not_used(self):
        self.sources["conflict"] = replace(self.sources["receipt-b"], source_id="sample-z")
        self.assertEqual(self.publish()["status"], "published")
        self.assertEqual(self.publish("conflict")["status"], "draft_only")
        self.assertEqual(self.flow.check("daily", track="parallel", reference="receipt-b")[0]["status"],
                         "unverified")
        self.assertEqual(self.writes, 1)


if __name__ == "__main__":
    unittest.main()

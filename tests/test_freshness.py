import unittest
from dataclasses import replace
from scoped_handoff import Packet, ScopedHandoffs, HandoffGap

class CardTests(unittest.TestCase):
    def setUp(self):
        self.now = "2030-01-02T12:00:00+08:00"
        self.card = Packet("daily", 2, self.now, "event-2", "real", "sample")
        self.calls = []
        self.reader = ScopedHandoffs(self.fetch)

    def fetch(self, key):
        self.calls.append(key)
        return dict(id=key, shared=False, complete=True, parent_ids=["sample-folder"],
                    content=self.card.encode(), revision="token")

    def test_missing_evidence(self):
        with self.assertRaises(HandoffGap):
            self.reader.read("daily")

    def test_old_date_even_with_high_revision(self):
        self.card = replace(self.card, revision=90, covered_until="2029-11-01T10:00:00Z")
        with self.assertRaises(HandoffGap):
            self.reader.read("daily", latest=self.now)

    def test_no_fallback(self):
        with self.assertRaises(HandoffGap):
            self.reader.read("intimate", latest=self.now)
        self.assertEqual(self.calls, ["sample-intimate"])

    def test_same_revision_changed(self):
        self.assertEqual(self.reader.read("daily", latest="2030-01-02T04:00:00Z"), self.card)
        self.card = replace(self.card, body="changed")
        with self.assertRaises(HandoffGap):
            self.reader.read("daily", latest=self.now)

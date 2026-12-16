import unittest
from docs_transport import DocsTransport


class DocsTests(unittest.TestCase):
    def setUp(self):
        self.saved = {}
        self.args = {}
        self.doc = dict(documentId="x", revisionId="r1", tabs=[dict(tabId="tab", body=dict(
            content=[dict(endIndex=5, paragraph=dict(elements=[dict(textRun=dict(content="🌊卡\n"))]))]))])
        self.adapter = DocsTransport(
            {"daily": dict(id="x", folder_id="active", archive_folder_id="history")},
            lambda key: dict(id=key, shared=False, parent_ids=["active"]),
            lambda key: self.doc, lambda **kw: self.args.update(kw),
            lambda folder, key, digest, body: self.saved.setdefault((folder, key, digest), body))

    def test_history_and_lock(self):
        for _ in range(2):
            self.assertTrue(self.adapter.backup("x", expected_revision="r1"))
        self.assertEqual(list(self.saved.values()), ["🌊卡"])
        self.adapter.write("x", b"next", expected_revision="r1")
        self.assertEqual(self.args["write_control"], {"requiredRevisionId": "r1"})
        self.assertEqual(self.args["requests"][0]["deleteContentRange"]["range"]["endIndex"], 4)

    def test_stale(self):
        with self.assertRaises(ValueError):
            self.adapter.write("x", b"next", expected_revision="r0")
        self.assertFalse(self.args)

    def test_multiple_tabs(self):
        self.doc["tabs"] *= 2
        with self.assertRaises(ValueError):
            self.adapter.fetch("x")

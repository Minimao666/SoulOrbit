"""Single-tab plain text Google Docs transport. Host supplies authenticated callbacks."""
from hashlib import sha256


class DocsTransport:
    def __init__(self, routes, metadata, get_doc, batch_update, archive_once):
        self.routes = routes
        self.metadata = metadata
        self.get_doc = get_doc
        self.batch_update = batch_update
        self.archive_once = archive_once

    def fetch(self, key):
        scope, route = [(s, r) for s, r in self.routes.items() if r["id"] == key][0]
        m = self.metadata(key)
        folder = route["archive_folder_id"]
        if (m.get("id") != key or m.get("shared") is not False
                or m.get("parent_ids") != [route["folder_id"]]
                or not folder or folder == route["folder_id"]
                or sum(r["archive_folder_id"] == folder for r in self.routes.values()) != 1):
            raise ValueError("invalid routing")
        doc = self.get_doc(key)
        if doc["documentId"] != key or not doc["revisionId"] or doc.get("truncated"):
            raise ValueError("invalid document")
        tab, = doc["tabs"]
        if tab.get("childTabs"):
            raise ValueError("multiple tabs")
        rows = tab.get("documentTab", tab)["body"]["content"]
        text = "".join(e["textRun"]["content"] for row in rows if "paragraph" in row
                       for e in row["paragraph"]["elements"])
        if not text.endswith("\n") or rows[-1]["endIndex"] != 1 + len(text.encode("utf-16-le")) // 2:
            raise ValueError("incomplete or non-text document")
        return dict(m, scope=scope, complete=True, content=text[:-1],
                    revision=doc["revisionId"], tab=tab["tabId"], end=rows[-1]["endIndex"]-1)

    def _current(self, key, token):
        data = self.fetch(key)
        if not token or data["revision"] != token:
            raise ValueError("concurrent edit")
        return data

    def backup(self, key, *, expected_revision):
        d = self._current(key, expected_revision)
        folder = self.routes[d["scope"]]["archive_folder_id"]
        digest = sha256(d["content"].encode()).hexdigest()
        # Host must check privacy, deduplicate and return a verified readback.
        return self.archive_once(folder, key, digest, d["content"]) == d["content"]

    def write(self, key, body, *, expected_revision):
        d = self._current(key, expected_revision)
        edits = [{"deleteContentRange": {"range": {"tabId": d["tab"], "startIndex": 1,
                                                    "endIndex": d["end"]}}},
                 {"insertText": {"location": {"tabId": d["tab"], "index": 1},
                                 "text": body.decode("utf-8")}}]
        return self.batch_update(document_id=key, requests=edits,
                                 write_control={"requiredRevisionId": expected_revision})

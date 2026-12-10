"""Run with python -m unittest discover -s tests."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TemplateReleaseTests(unittest.TestCase):
    def test_placeholder_configuration(self):
        config = json.loads((ROOT/"core/config.example.json").read_text(encoding="utf-8-sig"))
        for field in ("ai_name", "user_name", "persona", "master", "drive_folder_id", "state", "cold_sources"):
            self.assertRegex(config[field], r"^\{\{[A-Z_]+\}\}$")
        self.assertEqual(len(set(config["dimensions"])), 8)
        self.assertEqual(config["state_max_bytes"], 4096)

    def test_no_embedded_storage_or_audio_credentials(self):
        for path in ROOT.rglob("*"):
            if path.is_file() and not {".git", "__pycache__"} & set(path.parts):
                text = path.read_text(encoding="utf-8-sig")
                for pattern in (r"https?://(?:drive|docs)\.google\.com/[^\s]+",
                                r"(?i)voice[_ -]?id\s*[:=]\s*[\"']?[A-Za-z0-9]{16,}",
                                r"(?i)(?:sk-|ghp_)[A-Za-z0-9]{20,}"):
                    self.assertIsNone(re.search(pattern, text), str(path))

    def test_summary_templates_preserve_provenance(self):
        for name in ("WEEKLY_YYYY_Wxx", "MONTHLY_YYYY_MM", "HALF_YEAR_YYYY_H1", "HALF_YEAR_YYYY_H2", "YEARLY_YYYY"):
            text = (ROOT/f"core/{name}.md").read_text(encoding="utf-8")
            for required in ("YYYY-MM-DD", "锚点", "salience", "原词"):
                self.assertIn(required, text)

    def test_readme_local_links_and_setup_files(self):
        for path in ROOT.rglob("*.md"):
            text = path.read_text(encoding="utf-8-sig")
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                if not target.startswith(("http:", "https:", "#")):
                    self.assertTrue((path.parent / target.split("#")[0]).exists(), str(path) + ": " + target)
        for name in ("PROJECT_INSTRUCTIONS.md", "prompts/SETUP_ASSISTANT.md",
                     "guides/GETTING_STARTED.md", "core/persona.example.md",
                     "core/HANDOFF.example.md", "core/ERROR_MASTER.example.md"):
            self.assertTrue((ROOT/name).is_file(), name)

    def test_no_private_source_files(self):
        for path in ROOT.rglob("*"):
            if path.is_file() and not {".git", "__pycache__"} & set(path.parts):
                self.assertNotIn(".formal-short-cards", str(path))
                self.assertNotIn("PARALLEL_STATE.json", path.name)
                self.assertNotIn(".env", path.name)

    def test_hosts_and_adapters_are_present(self):
        self.assertEqual(len(list((ROOT/"hosts").glob("*.md"))), 4)
        self.assertEqual(len(list((ROOT/"adapters").glob("*.md"))), 3)
        self.assertIn("两句话激活", (ROOT/"README.md").read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()


"""Static checks for the public templates. These do not run a chat model."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

def read(name):
    return (ROOT / name).read_text(encoding="utf-8-sig")

class ContinuityTests(unittest.TestCase):
    def test_order(self):
        keys = "happy longing desire possessiveness jealousy anger sadness moved".split()
        self.assertEqual(json.loads(read("core/config.example.json"))["dimensions"], keys)
        for path in ["README.md", "PROJECT_INSTRUCTIONS.md", "core/HANDOFF.example.md", "examples/handoff.md"]:
            data = read(path)
            for label in "开心 思念 欲望 占有欲 委屈/醋意 怒意 悲伤 感动/动容".split():
                self.assertIn(label, data, path)
                data = data.split(label, 1)[1]

    def test_handoff(self):
        self.assertLessEqual(len(read("examples/handoff.md")), 600)
        for term in ["暂隐", "最近晨间过渡", "未知", "来源", "重提条件", "600"]:
            self.assertIn(term, read("core/HANDOFF.example.md"))

    def test_panel_rules(self):
        for term in ["1–9", "10–19", "20 及以上", "欲望 > 80", "暂隐期间的关闭", "不补算", "跨零点不触发"]:
            self.assertIn(term, read("PROJECT_INSTRUCTIONS.md"))

    def test_optional_associations(self):
        for path in ["README.md", "guides/GETTING_STARTED.md", "prompts/SETUP_ASSISTANT.md", "PROJECT_INSTRUCTIONS.md"]:
            self.assertIn("ASSOCIATIONS.md", read(path))
        for term in ["A02", "A01", "未知", "更正", "出处", "不提纸船"]:
            self.assertIn(term, read("core/ASSOCIATIONS.example.md"))
        self.assertIn("ASSOCIATIONS.md", read(".gitignore"))

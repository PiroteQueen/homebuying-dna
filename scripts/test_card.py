"""
[INPUT]: 示例小结与本地渲染器
[OUTPUT]: 图像、字段、脱敏、布局和文件保护回归
[POS]: 购房 DNA 排版工具的独立验收
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from render_card import font, lines, render, validate

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "examples/sample.json").read_text(encoding="utf-8"))


class CardTest(unittest.TestCase):
    def test_no_private_fields(self):
        for extra in ("versionB", "buyerProfile", "messages", "dossier", "sessionId"):
            with self.assertRaises(ValueError):
                validate(dict(DATA, **{extra: "private"}))

    def test_private_in_strings(self):
        for text in ("独居", "家庭出资", "姓名 test@example.org", "13800000000", "3号楼"):
            with self.assertRaises(ValueError) as error:
                validate(dict(DATA, solutions=[text]))
            self.assertNotIn(text, str(error.exception))

    def test_weights(self):
        for weights in ([True, 30, 40, 29], [-1, 101, 0, 0], [40, 20, 30, 0], [100]):
            with self.assertRaises(ValueError):
                validate(dict(DATA, weights=weights))
        validate(dict(DATA, weights=[100, 0, 0, 0]))

    def test_wrap(self):
        face = font(32)
        text = "两室一厅，套内不低于 60 ㎡。" * 5
        wrapped = list(lines(text, face, 719))
        self.assertEqual("".join(wrapped), text)
        self.assertTrue(all(face.getlength(line) <= 719 for line in wrapped))
        self.assertGreater(render(dict(DATA, layout=text)).height, render(DATA).height)

    def test_optional_budget_and_limits(self):
        card = DATA.copy()
        del card["budget"]
        validate(card)
        for invalid in ({"reason": ""}, {"layout": "房" * 151}, {"solutions": ["项"] * 4}):
            with self.assertRaises(ValueError):
                validate(dict(card, **invalid))

    def test_cli_stdin_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "brief.png"
            args = [sys.executable, str(ROOT / "scripts/render_card.py"), str(target)]
            data = json.dumps(DATA).encode()
            subprocess.run(args, input=data, check=True)
            with Image.open(target) as image:
                self.assertEqual(image.format, "PNG")
                self.assertEqual(image.width, 1080)
                self.assertFalse(image.info)
                image.verify()
            before = target.read_bytes()
            attempt = subprocess.run(args, input=data, capture_output=True)
            self.assertNotEqual(attempt.returncode, 0)
            self.assertEqual(before, target.read_bytes())


if __name__ == "__main__":
    unittest.main()

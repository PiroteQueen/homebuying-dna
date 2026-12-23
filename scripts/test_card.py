"""
[INPUT]: 示例小结、公开字段校验与本地浏览器 Canvas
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

from render_card import render, validate


def size(png):
    return tuple(int.from_bytes(png[i:i+4], "big") for i in (16, 20))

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

    def test_spec_rows(self):
        blocks = validate(DATA)["blocks"]
        self.assertEqual([r["label"] for r in blocks[0]], ["朝向", "居室", "面积", "格局楼层"])
        self.assertEqual(blocks[2][0]["label"], "上班通勤")
        self.assertEqual(blocks[3][-1]["label"], "装修态度")
        for fields in ({"buyerProfile": "private"}, {"rooms": "独居"}, {}, {"area": 60}):
            with self.assertRaises(ValueError):
                validate(dict(DATA, layout=fields))

    def test_old_text(self):
        old = validate(dict(DATA, layout="两室一厅"))
        self.assertEqual(old["blocks"][0], [{"label": "筛选条件", "value": "两室一厅"}])

    def test_wrap(self):
        text = "两室一厅，套内不低于 60 ㎡。" * 6
        changed = dict(DATA, layout=dict(DATA["layout"], rooms=text))
        self.assertGreater(size(render(changed))[1], size(render(DATA))[1])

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
            before = target.read_bytes()
            self.assertTrue(before.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertTrue(before.endswith(b"IEND\xaeB\x60\x82"))
            self.assertEqual(size(before)[0], 1080)
            self.assertGreater(size(before)[1], 1500)
            attempt = subprocess.run(args, input=data, capture_output=True)
            self.assertNotEqual(attempt.returncode, 0)
            self.assertEqual(before, target.read_bytes())


if __name__ == "__main__":
    unittest.main()

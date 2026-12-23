#!/usr/bin/env python3
"""
[INPUT]: 公开小结、summary.js 与本机 Chrome 或 Chromium
[OUTPUT]: 将网页同款 1080 像素宽的规格单保存为 PNG
[POS]: 购房 DNA 导出入口，负责字段白名单和隔离执行
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROWS = {
    "layout": {"orientation": "朝向", "rooms": "居室", "area": "面积", "floorPlan": "格局楼层"},
    "amenities": {"subway": "地铁", "dailyLife": "生活商圈", "leisure": "休闲医疗"},
    "location": {"commute": "上班通勤", "preferredAreas": "可选区域", "excludedAreas": "拒绝区域"},
    "community": {"property": "物业房型", "parkingAndVibe": "车位环境", "renovation": "装修态度"},
}
GROUPS = {"redLines": 6, "acceptables": 6, "solutions": 3}
FIELDS = {"overview", "budget", "reason", *ROWS}
PRIVATE = re.compile(
    r"独居|单身|一个人住|出资|资助|首付来源|我妈|我爸|女友|男友|离异|门牌号|拍板|身份证|手机号|微信号|"
    r"(?<!\d)1[3-9]\d{9}(?!\d)|\S+@\S+\.\S+|https?://|[0-9]+号楼|[0-9]+单元[0-9]+"
)


# ---- 严格限定可分享的数据，错误消息不回显原文 ----
def check_text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 150:
        raise ValueError("每项须为 1 至 150 个字符的短句，未提供的可选项直接省略。")
    if PRIVATE.search(value) or not value.replace("　", " ").isprintable():
        raise ValueError("疑似私密信息或控制字符，请重新核对可分享小结。")


def validate(card):
    if not isinstance(card, dict) or set(card) - FIELDS - GROUPS.keys() - {"weights"}:
        raise ValueError("只接受公开小结字段，请勿传入完整报告。")
    weights = card.get("weights")
    if not isinstance(weights, list) or len(weights) != 4 or not all(
        type(w) is int and 0 <= w <= 100 for w in weights
    ) or sum(weights) != 100:
        raise ValueError("请传入四个非负整数权重，合计 100。")
    for key in ("overview", "reason"):
        check_text(card.get(key))
    if "budget" in card:
        check_text(card["budget"])
    blocks = [spec_rows(key, card.get(key)) for key in ROWS]
    for key in GROUPS:
        items = card.get(key, [])
        if not isinstance(items, list) or len(items) > GROUPS[key]:
            raise ValueError("排除和接受项各至多六条，空间备选至多三条。")
        for item in items:
            check_text(item)
    return {
        "blocks": blocks, "weights": weights, "overview": card["overview"],
        "budget": card.get("budget", ""), "reason": card["reason"],
        **{key: card.get(key, []) for key in GROUPS},
    }


def spec_rows(key, values):
    # 旧版整段条件保留原文，避免猜测它属于哪个子项。
    if isinstance(values, str):
        check_text(values)
        return [{"label": "筛选条件", "value": values.strip()}]
    if not isinstance(values, dict) or not values or values.keys() - ROWS[key].keys():
        raise ValueError("请按示例填写相应维度下的公开子项。")
    for value in values.values():
        check_text(value)
    return [{"label": label, "value": values[field].strip()}
            for field, label in ROWS[key].items() if field in values]


# ---- 本地浏览器只加载内嵌排版代码与脱敏数据 ----
def browser_path():
    candidates = [
        os.getenv("DNA_CHROME"),
        "google-chrome", "chromium", "chromium-browser", "chrome", "msedge",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if root := os.getenv(variable):
            candidates.extend([str(Path(root) / "Google/Chrome/Application/chrome.exe"),
                               str(Path(root) / "Microsoft/Edge/Application/msedge.exe")])
    for candidate in candidates:
        if candidate and (path := shutil.which(candidate)):
            return path
    raise ValueError("未找到本地浏览器，请将 DNA_CHROME 设为 Chrome 或 Chromium 可执行文件路径。")


def document(data):
    source = Path(__file__).with_name("summary.js").read_text(encoding="utf-8")
    payload = base64.b64encode(json.dumps(data, ensure_ascii=True).encode("ascii")).decode("ascii")
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'">
<body><script>
{source}
const card = JSON.parse(atob('{payload}'))
document.body.textContent = renderSummaryCardPng(card)
</script></body></html>"""


def render(card):
    data = validate(card)
    with tempfile.TemporaryDirectory(prefix="housing-") as work:
        page = Path(work).resolve() / "card.html"
        page.write_text(document(data), encoding="utf-8")
        result = subprocess.run([
            browser_path(), "--headless", "--disable-background-networking",
            "--no-first-run", "--disable-extensions", "--no-default-browser-check",
            f"--user-data-dir={work}/profile", "--dump-dom", page.as_uri(),
        ], capture_output=True, timeout=40)
    match = re.search(rb"<body>data:image/png;base64,([a-zA-Z0-9+/=]+)</body>", result.stdout)
    if result.returncode or not match:
        raise ValueError("浏览器未返回有效规格单，请检查浏览器和小结长度。")
    png = base64.b64decode(match[1], validate=True)
    if not png.startswith(b"\x89PNG\r\n\x1a\n") or int.from_bytes(png[16:20], "big") != 1080:
        raise ValueError("规格单图像无效。")
    return png


def main():
    parser = argparse.ArgumentParser(description="将脱敏小结导出为购房 DNA 长图")
    parser.add_argument("output", type=Path, help="新 PNG 路径")
    parser.add_argument("--input", type=Path, help="公开小结 JSON，默认从标准输入读取")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".png":
        parser.error("输出文件必须使用 .png 扩展名。")
    try:
        raw = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
        if args.output.exists():
            parser.error("文件已存在，请换一个输出文件名。")
        image = render(json.loads(raw))
        with args.output.open("xb") as stream:
            stream.write(image)
    except subprocess.TimeoutExpired:
        parser.error("本地浏览器超时，请稍后重试。")
    except (ValueError, OSError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()

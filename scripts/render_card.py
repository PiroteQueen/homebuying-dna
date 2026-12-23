#!/usr/bin/env python3
"""
[INPUT]: 标准输入或文件中的公开小结、Pillow、系统中文字体
[OUTPUT]: 1080 像素宽的自适应 PNG 规格单
[POS]: 购房 DNA 本地排版工具，不读取对话和自用档案
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
"""
import argparse
import json
import math
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1080
PAPER, GREEN, INK = "#faf8ef", "#183f35", "#203b33"
MUTED, LINE, GOLD = "#506960", "#d6ded2", "#e6c588"
DIMS = ("layout", "amenities", "location", "community")
LABELS = ("户型空间", "周边配套", "区位通勤", "小区环境")
COLORS = ("#1d503f", "#9bb49b", "#4a8570", "#d9b578")
GROUPS = {"redLines": "明确排除", "acceptables": "可接受项", "solutions": "空间备选"}
FIELDS = {"overview", "budget", "reason", *DIMS}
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
    for key in (FIELDS - {"budget"}) | ({"budget"} & card.keys()):
        check_text(card.get(key))
    for key in GROUPS:
        items = card.get(key, [])
        if not isinstance(items, list) or len(items) > (3 if key == "solutions" else 6):
            raise ValueError("排除和接受项各至多六条，空间备选至多三条。")
        for item in items:
            check_text(item)


# ---- 字体与换行 ----
@lru_cache(maxsize=None)
def font(size, bold=False):
    fonts = [
        (os.environ.get("DNA_FONT"), 0),
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2 if bold else 0),
        ("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ]
    for path, index in fonts:
        if path and Path(path).is_file():
            return ImageFont.truetype(path, size, index=index)
    raise ValueError("未找到中文字体，请设置 DNA_FONT 指向中文字体文件。")


def lines(text, face, width):
    length = face.getlength(text)
    count = max(1, math.ceil(length / width))
    limit = min(width, length / count + face.size * 0.95)
    line = ""
    for char in text:
        if line and face.getlength(line + char) > limit:
            if char in "，。；、！？）”" and len(line) > 1:
                yield line[:-1]
                line = line[-1]
            else:
                yield line
                line = ""
        line += char
    yield line


class Card:
    def __init__(self, image=None):
        self.draw = ImageDraw.Draw(image) if image else None
        self.y = 0

    def label(self, x, y, text, size, color, bold=False):
        if self.draw:
            self.draw.text((x, y), text, font=font(size, bold), fill=color, anchor="lt")

    def paragraph(self, text, x=76, size=32, color=INK, bold=False):
        for line in lines(text, font(size, bold), WIDTH - 76 - x):
            self.label(x, self.y, line, size, color, bold)
            self.y += size + 16

    def header(self, data):
        self.y = 156
        if self.draw:
            self.draw.rectangle((0, 0, WIDTH, self.y), fill=GREEN)
        self.label(76, 54, "购房 DNA", 57, PAPER, True)
        self.label(726, 71, "HOME  /  BRIEF", 32, GOLD, True)
        self.y += 54
        self.paragraph(data["overview"], size=43, bold=True)
        if "budget" in data:
            self.y += 10
            self.paragraph(data["budget"], size=33, color=MUTED)

    def weights(self, data):
        self.y += 44
        x = 76
        used = 0
        for i, weight in enumerate(data["weights"]):
            used += weight
            end = 76 + round(used * (WIDTH - 152) / 100)
            if self.draw and weight:
                self.draw.rectangle((x, self.y, end - 1, self.y + 19), fill=COLORS[i])
            self.label(76 + 232 * i, self.y + 55, LABELS[i], 29, MUTED)
            self.label(76 + 232 * i, self.y + 105, str(weight) + "%", 54, GREEN, True)
            x = end
        self.y += 200
        self.paragraph(data["reason"], size=28, color=MUTED)

    def row(self, title, items, color=GREEN):
        self.y += 30
        if self.draw:
            self.draw.line((76, self.y, WIDTH - 76, self.y), fill=LINE, width=2)
        self.y += 36
        self.label(76, self.y, title, 32, color, True)
        for item in items:
            self.paragraph(item, x=285)

    def layout(self, data):
        self.header(data)
        self.weights(data)
        for key, title in zip(DIMS, LABELS):
            self.row(title, [data[key]])
        for key, title in GROUPS.items():
            if data.get(key):
                self.row(title, data[key], "#954d34" if key == "redLines" else GREEN)
        self.y += 52
        self.label(76, self.y, "三主任购房 DNA    /    PiroteQueen", 25, MUTED)
        return self.y + 80


def render(data):
    validate(data)
    height = Card().layout(data)
    if height > 10000:
        raise ValueError("规格单过长，请精简公开条件后重试。")
    image = Image.new("RGB", (WIDTH, height), PAPER)
    Card(image).layout(data)
    return image


def main():
    parser = argparse.ArgumentParser(description="将脱敏小结导出为购房 DNA 长图")
    parser.add_argument("output", type=Path, help="新 PNG 路径")
    parser.add_argument("--input", type=Path, help="公开小结 JSON，默认从标准输入读取")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".png":
        parser.error("输出文件必须使用 .png 扩展名。")
    try:
        raw = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
        image = render(json.loads(raw))
        with args.output.open("xb") as stream:
            image.save(stream, format="PNG")
    except (ValueError, OSError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()

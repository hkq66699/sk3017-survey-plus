# -*- coding: utf-8 -*-
"""演示视频合成脚本：把 assets 下的场景截图 + 标题/字幕卡拼成 1080p MP4。

用法（在项目根目录的 venv 下）：
    python videos/build_video.py
输出：videos/演示视频.mp4（无声，字幕已烧录；旁白可在剪映中另配）
"""
from pathlib import Path
import textwrap

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
ASSETS = BASE / "assets"
OUT = BASE / "演示视频.mp4"

W, H = 1920, 1080
FPS = 24

BG = (244, 246, 251)
WHITE = (255, 255, 255)
INK = (31, 41, 55)
SUB = (107, 114, 128)
BLUE = (79, 109, 245)
BLUE_SOFT = (232, 237, 255)

FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold and Path(FONT_BOLD).exists() else FONT_REG
    return ImageFont.truetype(path, size)


def wrap_by_width(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int):
    lines, cur = [], ""
    for ch in text:
        trial = cur + ch
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def fit_image(src: Path, max_w: int, max_h: int) -> Image.Image:
    im = Image.open(src).convert("RGB")
    ratio = min(max_w / im.width, max_h / im.height)
    return im.resize((int(im.width * ratio), int(im.height * ratio)), Image.LANCZOS)


def new_canvas() -> Image.Image:
    return Image.new("RGB", (W, H), BG)


def draw_scene(frame: dict) -> Image.Image:
    im = new_canvas()
    d = ImageDraw.Draw(im)

    # 顶部标题
    d.rectangle([120, 66, 158, 106], fill=BLUE)
    d.text((184, 62), frame["title"], font=font(40, True), fill=INK)

    # 截图区域
    shot = fit_image(ASSETS / frame["image"], 1600, 660)
    x = (W - shot.width) // 2
    y = 150 + (660 - shot.height) // 2
    # 轻阴影
    d.rectangle([x - 6, y - 6, x + shot.width + 6, y + shot.height + 6], fill=(226, 230, 238))
    im.paste(shot, (x, y))

    # 底部字幕面板
    panel = [160, 878, 1760, 1026]
    d.rounded_rectangle(panel, radius=18, fill=WHITE)
    d.rectangle([160, 878, 172, 1026], fill=BLUE)
    cap_fnt = font(30)
    lines = wrap_by_width(d, frame["caption"], cap_fnt, 1500)
    line_h = 44
    total_h = line_h * len(lines)
    cy = panel[1] + (panel[3] - panel[1] - total_h) // 2
    for line in lines:
        d.text((210, cy), line, font=cap_fnt, fill=INK)
        cy += line_h
    return im


def draw_cover(frame: dict) -> Image.Image:
    im = new_canvas()
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([360, 300, 1560, 760], radius=28, fill=WHITE)
    d.text((W // 2, 380), frame["tag"], font=font(34), fill=BLUE, anchor="mm")
    d.text((W // 2, 480), frame["title"], font=font(64, True), fill=INK, anchor="mm")
    d.text((W // 2, 575), frame["subtitle"], font=font(36), fill=SUB, anchor="mm")
    bullets = "    /    ".join(frame["bullets"])
    d.text((W // 2, 670), bullets, font=font(30), fill=SUB, anchor="mm")
    return im


def draw_end(frame: dict) -> Image.Image:
    im = new_canvas()
    d = ImageDraw.Draw(im)
    d.text((W // 2, 360), frame["title"], font=font(64, True), fill=INK, anchor="mm")
    d.text((W // 2, 470), frame["repo"], font=font(34), fill=BLUE, anchor="mm")
    y = 580
    for line in frame["lines"]:
        d.text((W // 2, y), line, font=font(30), fill=SUB, anchor="mm")
        y += 56
    return im


SEGMENTS = [
    {
        "kind": "cover", "seconds": 10,
        "tag": "SK3017 课程设计 · 题目一 · 在线投票与问卷系统",
        "title": "轻问卷",
        "subtitle": "Flask + MySQL + ECharts",
        "bullets": ["创建者建卷", "免登录填写", "实时统计出图"],
    },
    {
        "kind": "scene", "seconds": 20, "image": "01-login.png",
        "title": "1. 用户模块",
        "caption": "注册、登录、退出。只有登录用户才能创建和管理问卷；演示账号 demo / 123456，密码以哈希形式存储，不保存明文。",
    },
    {
        "kind": "scene", "seconds": 25, "image": "02-dashboard.png",
        "title": "2. 我的问卷列表",
        "caption": "列表展示每份问卷的状态、回收数和截止时间；操作列支持复制填写链接、查看统计、编辑、关闭/重新开放和删除。",
    },
    {
        "kind": "scene", "seconds": 30, "image": "03-builder.png",
        "title": "3. 问卷编辑器",
        "caption": "支持单选、多选、填空三种题型，可设置必填、调整题目顺序、删除本题；也可以用活动报名或满意度调查两套模板一键生成问卷。",
    },
    {
        "kind": "scene", "seconds": 25, "image": "04-fill.png",
        "title": "4. 免登录填写",
        "caption": "填写者不需要登录，凭链接直接进入；页面按题渲染，必填项留空无法提交，支持单选、多选和文本填空。",
    },
    {
        "kind": "scene", "seconds": 20, "image": "05-thanks.png",
        "title": "5. 提交与防重复",
        "caption": "提交成功后进入感谢页。防重复以浏览器 UUID 为主标识、IP 兜底，数据库唯一索引再兜底一次，同一问卷每人只能填一次。",
    },
    {
        "kind": "scene", "seconds": 30, "image": "06-stats.png",
        "title": "6. 统计图表与导出",
        "caption": "统计页实时聚合：单选题环形饼图、多选题横向条形图，填空题展示原始答案；顶部汇总回收人数、题目数和状态，可一键导出 CSV，UTF-8 BOM 保证 Excel 打开无乱码。",
    },
    {
        "kind": "end", "seconds": 20,
        "title": "谢谢观看",
        "repo": "github.com/hkq66699/sk3017-survey-plus",
        "lines": [
            "服务端 SQL 聚合 · ORM 参数化查询 · 密码哈希存储",
            "ECharts 本地离线部署 · 6 张数据表 · 14 项接口级冒烟测试通过",
        ],
    },
]


def main():
    writer = imageio.get_writer(
        OUT, fps=FPS, codec="libx264", macro_block_size=1,
        output_params=["-pix_fmt", "yuv420p", "-crf", "20"],
    )
    total = 0
    for seg in SEGMENTS:
        if seg["kind"] == "cover":
            frame = draw_cover(seg)
        elif seg["kind"] == "end":
            frame = draw_end(seg)
        else:
            frame = draw_scene(seg)
        arr = np.asarray(frame, dtype=np.uint8)
        n = seg["seconds"] * FPS
        for _ in range(n):
            writer.append_data(arr)
        total += seg["seconds"]
        print(f"[{seg['kind']}] {seg['seconds']}s 累计 {total}s")
    writer.close()
    print(f"输出：{OUT}（{total} 秒）")


if __name__ == "__main__":
    main()

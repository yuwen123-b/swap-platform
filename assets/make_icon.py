# -*- coding: utf-8 -*-
"""生成闲物焕新 App 图标 v2（app.ico）。

v2 改进（对比 v1）：
  1. 2048 超采样绘制 → 1024 LANCZOS 缩小，边缘抗锯齿，无锯齿毛边；
  2. 双箭头严格 180° 旋转对称（v1 的两个箭头角度/大小观感不一致）；
  3. 对角线渐变，去掉 v1 的径向白斑高光。

产物：
    D:/Project/assets/app.ico           多尺寸 (256/128/64/48/32/16)
    D:/Project/assets/app_preview.png   预览图
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

SS = 2048                    # 超采样画布
OUT = SS // 2                # 输出 1024
RADIUS_RATIO = 0.225         # 圆角比例（App Store 风格）
TOP_RGB = (74, 222, 128)     # 左上 green-400
BOTTOM_RGB = (15, 118, 110)  # 右下 teal-700
OUT_DIR = Path(__file__).resolve().parent


def build_background() -> Image.Image:
    """垂直渐变圆角方块（RGBA，四角透明）。"""
    grad = Image.new("RGB", (SS, SS))
    d = ImageDraw.Draw(grad)
    for y in range(SS):
        row_t = y / (SS - 1)
        color = tuple(int(TOP_RGB[i] + (BOTTOM_RGB[i] - TOP_RGB[i]) * row_t) for i in range(3))
        d.line([(0, y), (SS, y)], fill=color)

    mask = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, SS - 1, SS - 1], radius=int(SS * RADIUS_RATIO), fill=255
    )
    icon = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    icon.paste(grad, (0, 0), mask)
    return icon


def _arrow_head(d: ImageDraw.ImageDraw, cx: int, cy: int, r: int,
                theta_deg: float, length: float, half_w: float, color) -> None:
    """在圆弧端点 theta_deg 处画顺时针方向的等腰三角形箭头。"""
    th = math.radians(theta_deg)
    px, py = cx + r * math.cos(th), cy + r * math.sin(th)
    dx, dy = -math.sin(th), math.cos(th)          # 顺时针切向
    nx, ny = -math.cos(th), -math.sin(th)         # 法向
    tip = (px + dx * length, py + dy * length)
    left = (px + nx * half_w, py + ny * half_w)
    right = (px - nx * half_w, py - ny * half_w)
    d.polygon([tip, left, right], fill=color)


def build_symbol() -> Image.Image:
    """白色双箭头循环环：两段完全相同的 150° 圆弧，180° 旋转对称，圆头端帽 + 切向箭头。

    注意：PIL arc 的 width 描边向内收缩（外缘=bbox 半径 r，中心线=r-width/2），
    端帽与箭头必须以有效中心线半径 re 计算，否则会偏出环外。
    """
    layer = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    white = (255, 255, 255, 255)
    cx, cy = SS // 2, SS // 2
    r = int(SS * 0.320)          # bbox 半径（外缘）
    width = int(SS * 0.050)      # 描边宽
    re = r - width / 2           # ★ 描边有效中心线半径
    head_len = int(SS * 0.080)   # 箭头长
    head_w = int(SS * 0.058)     # 箭头底宽（半宽）
    cap_r = width / 2            # 圆头端帽半径

    # 两段弧：190°→350° 与 10°→170°（PIL 角度：0°=3点钟方向，顺时针增大）
    for start, end in ((190, 350), (10, 170)):
        d.arc([cx - r, cy - r, cx + r, cy + r], start=start, end=end, fill=white, width=width)
        # 弧两端圆头端帽（中心在有效半径 re 上，恰好封住描边截面）
        for ang in (start, end):
            th = math.radians(ang)
            px, py = cx + re * math.cos(th), cy + re * math.sin(th)
            d.ellipse([px - cap_r, py - cap_r, px + cap_r, py + cap_r], fill=white)
        # 弧终点处箭头（350° 与 170°，彼此严格 180° 对称），底边中心同样在 re 上
        _arrow_head(d, cx, cy, re, end, head_len, head_w, white)
    return layer


def main() -> None:
    icon = build_background()
    icon.alpha_composite(build_symbol())
    icon = icon.resize((OUT, OUT), Image.LANCZOS)   # 超采样 → 抗锯齿
    preview = OUT_DIR / "app_preview.png"
    icon.save(preview)
    ico_path = OUT_DIR / "app.ico"
    icon.save(ico_path, format="ICO",
              sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("已生成:", ico_path, "|", ico_path.stat().st_size, "bytes | 预览:", preview)


if __name__ == "__main__":
    main()

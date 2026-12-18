"""生成「拾刻 · SHIKE」高辨识度青绿色立体超椭圆桌面图标 (PNG + 多尺寸 ICO)"""
import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def create_squircle_mask(size: int, radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=255)
    return mask


def build_icon(output_dir: str) -> None:
    os.makedirs(output_dir, exist_ok=True)
    # 4x 超采样渲染，边缘绝对丝滑抗锯齿
    size = 1024
    margin = 64
    box_size = size - margin * 2
    radius = int(box_size * 0.27)

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))

    # 1. 柔和外投影
    shadow_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    sd.rounded_rectangle(
        (margin, margin + 22, size - margin, size - margin + 22),
        radius=radius,
        fill=(6, 78, 75, 115),
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(28))
    canvas.alpha_composite(shadow_layer)

    # 2. 青绿色立体渐变主体 (左上亮薄荷青 -> 中间翡翠青绿 -> 右下深松石青)
    grad = Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))
    px = grad.load()
    c_top = (34, 211, 188)    # #22D3BC 清透青绿高光
    c_mid = (13, 148, 136)    # #0D9488 核心青绿
    c_bot = (10, 92, 92)      # #0A5C5C 沉稳深青
    for y in range(box_size):
        ty = y / (box_size - 1)
        for x in range(box_size):
            tx = x / (box_size - 1)
            t = min(1.0, max(0.0, tx * 0.45 + ty * 0.65))
            if t < 0.5:
                u = t * 2.0
                r = int(c_top[0] + (c_mid[0] - c_top[0]) * u)
                g = int(c_top[1] + (c_mid[1] - c_top[1]) * u)
                b = int(c_top[2] + (c_mid[2] - c_top[2]) * u)
            else:
                u = (t - 0.5) * 2.0
                r = int(c_mid[0] + (c_bot[0] - c_mid[0]) * u)
                g = int(c_mid[1] + (c_bot[1] - c_mid[1]) * u)
                b = int(c_mid[2] + (c_bot[2] - c_mid[2]) * u)
            px[x, y] = (r, g, b, 255)

    mask = create_squircle_mask(box_size, radius)
    body = Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))
    body.paste(grad, (0, 0), mask)

    # 3. 陶瓷玻璃高光晕
    gloss = Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gloss)
    gd.ellipse(
        (-int(box_size * 0.15), -int(box_size * 0.25), int(box_size * 0.85), int(box_size * 0.55)),
        fill=(255, 255, 255, 58),
    )
    gloss = gloss.filter(ImageFilter.GaussianBlur(42))
    body_gloss = Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))
    body_gloss.paste(gloss, (0, 0), mask)
    body.alpha_composite(body_gloss)

    # 4. 内描边玻璃高光边缘
    rim = Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.rounded_rectangle(
        (8, 8, box_size - 9, box_size - 9),
        radius=radius - 6,
        outline=(180, 255, 245, 110),
        width=10,
    )
    body.alpha_composite(rim)

    # 5. 内部精密 10 刻度表盘环 + 荧光绿时刻光点
    draw = ImageDraw.Draw(body)
    cx = box_size // 2
    cy = box_size // 2
    ring_r = int(box_size * 0.365)

    # 10 个精致时刻点位
    for i in range(10):
        angle = math.radians(-90 + i * 36)
        x1 = cx + math.cos(angle) * (ring_r - 18)
        y1 = cy + math.sin(angle) * (ring_r - 18)
        x2 = cx + math.cos(angle) * (ring_r + 14)
        y2 = cy + math.sin(angle) * (ring_r + 14)
        is_highlight = i in (0, 1, 2)
        color = (57, 255, 136, 255) if is_highlight else (255, 255, 255, 95)
        draw.line((x1, y1, x2, y2), fill=color, width=22 if is_highlight else 14)

    # 顶部荧光绿能量圆弧
    arc_box = (cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r)
    draw.arc(arc_box, start=-90, end=15, fill=(57, 255, 136, 255), width=22)

    # 末端荧光绿发光小圆点
    dot_angle = math.radians(15)
    dx = cx + math.cos(dot_angle) * ring_r
    dy = cy + math.sin(dot_angle) * ring_r
    glow_dot = Image.new("RGBA", (box_size, box_size), (0, 0, 0, 0))
    gdd = ImageDraw.Draw(glow_dot)
    gdd.ellipse((dx - 46, dy - 46, dx + 46, dy + 46), fill=(57, 255, 20, 180))
    glow_dot = glow_dot.filter(ImageFilter.GaussianBlur(18))
    body.alpha_composite(glow_dot)
    draw = ImageDraw.Draw(body)
    draw.ellipse((dx - 24, dy - 24, dx + 24, dy + 24), fill=(215, 255, 230, 255))

    # 6. 中心超大醒目 "10"
    font = None
    for fp in (
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\msyhbd.ttc",
    ):
        if os.path.exists(fp):
            font = ImageFont.truetype(fp, 330)
            break
    if font is None:
        font = ImageFont.load_default()

    text = "10"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = cx - tw // 2 - bbox[0]
    ty = cy - th // 2 - bbox[1] - 8

    # 文字柔阴影
    draw.text((tx, ty + 14), text, font=font, fill=(5, 58, 56, 130))
    # 清晰纯白主体
    draw.text((tx, ty), text, font=font, fill=(255, 255, 255, 255))

    canvas.alpha_composite(body, (margin, margin))

    png_path = os.path.join(output_dir, "shike.png")
    ico_path = os.path.join(output_dir, "shike.ico")
    canvas.resize((256, 256), Image.Resampling.LANCZOS).save(png_path, "PNG")
    canvas.save(
        ico_path,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
    print(f"Icon generated: {png_path}, {ico_path}")


if __name__ == "__main__":
    base = os.path.dirname(os.path.abspath(__file__))
    build_icon(os.path.join(base, "assets"))

"""YouTube 縮圖 1280x720 → out/thumbnail.png"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 720
FB = "C:/Windows/Fonts/msjhbd.ttc"
ORANGE, TEAL, LIME = (249, 115, 22), (20, 184, 166), (190, 242, 100)


def f(s):
    return ImageFont.truetype(FB, s)


# 背景：深藍漸層＋斜線條紋
bg = Image.new("RGB", (W, H))
px = bg.load()
for y in range(H):
    for x in range(W):
        t = (x / W) * 0.6 + (y / H) * 0.4
        px[x, y] = (int(8 + 12 * t), int(14 + 20 * t), int(30 + 30 * t))
d = ImageDraw.Draw(bg, "RGBA")
for i in range(-H, W, 46):
    d.line([(i, H), (i + H, 0)], fill=(255, 255, 255, 10), width=14)
# 光暈
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([620, -120, 1420, 620], fill=TEAL + (90,))
gd.ellipse([-200, 420, 500, 1000], fill=ORANGE + (70,))
bg = Image.alpha_composite(bg.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(120)))


def card(path, box, w, angle):
    im = Image.open(path).convert("RGB").crop(box)
    im = im.resize((w, int(w * im.height / im.width)), Image.LANCZOS)
    pad = 6
    fr = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (255, 255, 255, 255))
    fr.paste(im, (pad, pad))
    mask = Image.new("L", fr.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, fr.width - 1, fr.height - 1], 18, fill=255)
    fr.putalpha(mask)
    fr = fr.rotate(angle, expand=True, resample=Image.BICUBIC)
    sh = Image.new("RGBA", fr.size, (0, 0, 0, 0))
    sh.putalpha(fr.split()[3].point(lambda a: a * 0.6))
    sh = Image.composite(Image.new("RGBA", fr.size, (0, 0, 0, 255)), sh, sh.split()[3]).filter(ImageFilter.GaussianBlur(18))
    return fr, sh


def place(base, item, xy):
    fr, sh = item
    base.alpha_composite(sh, (xy[0] + 14, xy[1] + 22))
    base.alpha_composite(fr, xy)


# 畫面：儀表板（大）、滿場被擋（小）、長者 NT$100 預約
place(bg, card("rec_d/frames/f000009.jpg", (240, 0, 1280, 720), 700, 6), (590, 40))
place(bg, card("rec_b/frames/f001092.jpg", (90, 60, 960, 430), 440, -6), (700, 395))
place(bg, card("rec_a/frames/f000882.jpg", (20, 120, 720, 560), 330, 8), (1000, 385))

# 左側暗化，讓字更清楚
shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
sd = ImageDraw.Draw(shade)
for x in range(760):
    a = int(215 * max(0, 1 - x / 760) ** 0.8)
    sd.line([(x, 0), (x, H)], fill=(6, 10, 24, a))
bg = Image.alpha_composite(bg, shade)
d = ImageDraw.Draw(bg, "RGBA")


def outlined(xy, s, font, fill, stroke=8, sfill=(0, 0, 0)):
    d.text(xy, s, font=font, fill=fill, stroke_width=stroke, stroke_fill=sfill)


# DEMO 標籤
d.rounded_rectangle([56, 58, 270, 128], 14, fill=ORANGE)
d.text((163, 93), "DEMO", font=f(52), fill="white", anchor="mm")
d.text((290, 93), "第十八組", font=f(40), fill=(226, 232, 240), anchor="lm")

# 主標
outlined((52, 160), "運動中心", f(138), "white")
outlined((52, 320), "管理系統", f(138), LIME)

# 三個服務膠囊
x = 58
for s, c in [("場地預約", ORANGE), ("入場票券", TEAL), ("團體課程", (139, 92, 246))]:
    tw = d.textlength(s, font=f(38))
    d.rounded_rectangle([x, 520, x + tw + 44, 584], 32, fill=c)
    d.text((x + 22, 552), s, font=f(38), fill="white", anchor="lm")
    x += tw + 64

d.text((60, 640), "軟體工程期末專案｜完整流程實機展示", font=f(34), fill=(203, 213, 225))

bg.convert("RGB").save("out/thumbnail.png")
print("out/thumbnail.png")

"""python sheet.py rec_a [n每段張數] → rec_a/sheet_XX.png：每個 mark 區間取幾張縮圖檢查。"""
import bisect
import json
import sys
from PIL import Image, ImageDraw, ImageFont

d = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 4
data = json.load(open(f"{d}/frames.json", encoding="utf-8"))
frames, marks = data["frames"], data["marks"]
ts = [f[0] for f in frames]
font = ImageFont.truetype("C:/Windows/Fonts/msjh.ttc", 22)


def frame_at(t):
    i = max(0, bisect.bisect_right(ts, t) - 1)
    return frames[i][1]


W, H = 480, 270
rows = []
for k, (t, name) in enumerate(marks):
    t2 = marks[k + 1][0] if k + 1 < len(marks) else ts[-1]
    row = Image.new("RGB", (W * n, H + 30), "white")
    ImageDraw.Draw(row).text((5, 2), f"{name}  ({t2 - t:.1f}s)", fill="black", font=font)
    for j in range(n):
        tt = t + (t2 - t) * (j + 0.5) / n if j < n - 1 else t2 - 0.15
        im = Image.open(f"{d}/frames/{frame_at(tt)}").resize((W, H))
        row.paste(im, (j * W, 30))
    rows.append(row)
per = 6
for s in range(0, len(rows), per):
    chunk = rows[s:s + per]
    sheet = Image.new("RGB", (W * n, sum(r.height for r in chunk)), "white")
    y = 0
    for r in chunk:
        sheet.paste(r, (0, y)); y += r.height
    sheet.save(f"{d}/sheet_{s // per:02d}.png")
    print(f"{d}/sheet_{s // per:02d}.png")

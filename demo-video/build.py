"""依 edl.py 產生旁白、字幕、疊圖並輸出 demo 影片。python build.py [shot_id ...]"""
import asyncio
import bisect
import hashlib
import json
import os
import re
import subprocess
import sys
import wave

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

import edl

FF = imageio_ffmpeg.get_ffmpeg_exe()
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TMP = os.path.join(HERE, "build")
VOICE, RATE = "zh-TW-HsiaoChenNeural", "+6%"
W, H, FPS = 1920, 1080, 30
LEAD, TAIL = 0.25, 0.45  # 旁白前後留白（秒）
FB = "C:/Windows/Fonts/msjhbd.ttc"
FR = "C:/Windows/Fonts/msjh.ttc"
TEAL, ORANGE, CREAM, INK = (15, 118, 110), (194, 65, 12), (253, 246, 238), (17, 24, 39)
ROLE_COLORS = {"member": (194, 65, 12), "staff": (15, 118, 110), "panel": (75, 85, 99), "guest": (100, 116, 139)}

os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)


def run(args, **kw):
    r = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y"] + args, capture_output=True, text=True, **kw)
    if r.returncode:
        print(r.stderr)
        raise SystemExit("ffmpeg failed: " + " ".join(args[:8]))


def font(path, size):
    return ImageFont.truetype(path, size)


# ---------------- TTS ----------------
def tts(text):
    h = hashlib.md5((VOICE + RATE + text).encode()).hexdigest()[:12]
    mp3, wav = f"{TMP}/tts_{h}.mp3", f"{TMP}/tts_{h}.wav"
    if not os.path.exists(wav):
        asyncio.run(edge_tts.Communicate(text, VOICE, rate=RATE).save(mp3))
        run(["-i", mp3, "-ar", "48000", "-ac", "2", wav])
    with wave.open(wav) as w:
        return wav, w.getnframes() / w.getframerate()


# ---------------- 圖層 ----------------
def text_w(d, s, f):
    return d.textlength(s, font=f)


def wrap(d, s, f, maxw):
    lines, cur = [], ""
    for ch in s:
        if text_w(d, cur + ch, f) > maxw:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def ff_icon(d, x, y, s, color):
    for k in (0, 0.55):
        x0 = x + k * s
        d.polygon([(x0, y), (x0 + s * 0.55, y + s / 2), (x0, y + s)], fill=color)


def overlay_png(path, role=None, cap=None):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if role:
        name, kind = role
        f = font(FB, 34)
        label = "目前身分　" if kind != "panel" else ""
        tw = text_w(d, label + name, f)
        x, y, h = 28, H - 28 - 64, 64
        d.rounded_rectangle([x, y, x + tw + 44, y + h], 32, fill=ROLE_COLORS[kind] + (235,), outline=(255, 255, 255, 230), width=3)
        d.text((x + 22, y + h / 2), label + name, font=f, fill="white", anchor="lm")
    if cap:
        ff = cap.startswith("FF")
        s = cap[2:] if ff else cap
        f = font(FB, 46)
        tw = text_w(d, s, f) + (70 if ff else 0)
        bw, bh = tw + 80, 88
        x, y = (W - bw) / 2, 118
        color = (234, 88, 12, 240) if ff else (17, 24, 39, 225)
        d.rounded_rectangle([x + 4, y + 6, x + bw + 4, y + bh + 6], 22, fill=(0, 0, 0, 70))
        d.rounded_rectangle([x, y, x + bw, y + bh], 22, fill=color)
        tx = x + 40
        if ff:
            ff_icon(d, tx, y + bh / 2 - 19, 38, "white")
            tx += 70
        d.text((tx, y + bh / 2), s, font=f, fill=(255, 230, 120) if not ff else "white", anchor="lm")
    im.save(path)


def subtitle_png(path, s):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(FB, 44)
    lines = wrap(d, s, f, 1180)
    lh = 60
    total = lh * len(lines)
    y0 = H - 40 - total
    for i, ln in enumerate(lines):
        tw = text_w(d, ln, f)
        x = (W - tw) / 2
        y = y0 + i * lh
        d.rounded_rectangle([x - 18, y - 6, x + tw + 18, y + lh - 4], 10, fill=(0, 0, 0, 175))
        d.text((W / 2, y + (lh - 10) / 2), ln, font=f, fill="white", anchor="mm",
               stroke_width=2, stroke_fill=(0, 0, 0))
    im.save(path)


def split_sub(text):
    """依標點切成字幕句，每句盡量 ≤ 26 字。"""
    parts = re.split(r"(?<=[，。；：、！？])", text)
    out, cur = [], ""
    for p in parts:
        if not p:
            continue
        if len(cur) + len(p) <= 26:
            cur += p
        else:
            if cur:
                out.append(cur)
            cur = p
    if cur:
        out.append(cur)
    return [re.sub(r"[，。；：、]$", "", x) for x in out]


def card_png(path, shot):
    im = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(im)
    kind = shot["card"]
    if kind == "title":
        d.rectangle([0, 0, W, 14], fill=ORANGE)
        d.rounded_rectangle([160, 300, 260, 400], 22, fill=TEAL)
        d.text((210, 350), "運", font=font(FB, 64), fill="white", anchor="mm")
        d.text((300, 350), edl.TITLE, font=font(FB, 104), fill=INK, anchor="lm")
        d.text((165, 500), edl.SUBTITLE, font=font(FB, 56), fill=ORANGE, anchor="lm")
        d.text((165, 590), "場地預約　｜　入場票券　｜　團體課程", font=font(FR, 44), fill=(71, 85, 105), anchor="lm")
        if edl.TEAM:
            d.text((165, 680), edl.TEAM, font=font(FR, 40), fill=(71, 85, 105), anchor="lm")
        d.rectangle([0, H - 14, W, H], fill=TEAL)
    elif kind == "section":
        d.rectangle([0, 0, 28, H], fill=ORANGE)
        d.text((150, 330), shot["head"], font=font(FB, 96), fill=INK, anchor="lm")
        d.line([150, 420, 520, 420], fill=TEAL, width=8)
        y = 500
        fs = 48 if len(shot["lines"]) <= 2 else 44
        for ln in shot["lines"]:
            d.text((155, y), ln, font=font(FR, fs), fill=(51, 65, 85), anchor="lm")
            y += fs + 34
    else:
        d.text((W / 2, H / 2 - 40), "謝謝觀看", font=font(FB, 110), fill=INK, anchor="mm")
        d.text((W / 2, H / 2 + 80), edl.TITLE, font=font(FR, 48), fill=TEAL, anchor="mm")
    im.save(path)


# ---------------- 影格 ----------------
_cache = {}


def load(rec):
    if rec not in _cache:
        data = json.load(open(f"{HERE}/{rec}/frames.json", encoding="utf-8"))
        marks = {}
        for t, n in data["marks"]:
            marks.setdefault(n, t)
        _cache[rec] = (data["frames"], [f[0] for f in data["frames"]], marks)
    return _cache[rec]


def seg_video(sg, idx, sid):
    frames, ts, marks = load(sg["rec"])
    t0 = marks[sg["m0"]] + sg.get("o0", 0)
    t1 = marks[sg["m1"]] + sg.get("o1", 0)
    sp = sg.get("sp", 1.0)
    i0 = max(0, bisect.bisect_right(ts, t0) - 1)
    i1 = bisect.bisect_left(ts, t1)
    lst = f"{TMP}/{sid}_{idx}.txt"
    total, last = 0, i0
    with open(lst, "w", encoding="utf-8") as f:
        f.write("ffconcat version 1.0\n")
        for i in range(i0, max(i1, i0 + 1)):
            a = max(ts[i], t0)
            b = min(ts[i + 1] if i + 1 < len(ts) else t1, t1)
            dur = max(b - a, 0) / sp
            if dur <= 0:
                continue
            f.write(f"file '{HERE}/{sg['rec']}/frames/{frames[i][1]}'\nduration {dur:.4f}\n")
            total += dur
        f.write(f"file '{HERE}/{sg['rec']}/frames/{frames[min(i1, len(frames) - 1) - 0][1] if i1 > i0 else frames[i0][1]}'\n")
    ov = f"{TMP}/{sid}_{idx}_ov.png"
    overlay_png(ov, sg.get("role"), sg.get("cap"))
    out = f"{TMP}/{sid}_{idx}.mp4"
    run(["-f", "concat", "-safe", "0", "-i", lst, "-i", ov,
         "-filter_complex", f"[0:v]scale={W}:{H}:flags=lanczos,fps={FPS},format=yuv420p[b];[b][1:v]overlay=0:0:format=auto,format=yuv420p",
         "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), out])
    return out, total


def build_shot(shot):
    sid = shot["id"]
    out = f"{TMP}/shot_{sid}.mp4"
    if "card" in shot:
        png = f"{TMP}/{sid}.png"
        card_png(png, shot)
        dur = shot["dur"]
        run(["-loop", "1", "-framerate", str(FPS), "-i", png, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
             "-vf", "format=yuv420p,fade=t=in:st=0:d=0.4,fade=t=out:st=%.2f:d=0.4" % (dur - 0.4),
             "-t", str(dur), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS),
             "-c:a", "aac", "-b:a", "192k", "-shortest", out])
        return out, dur
    wav, da = tts(shot["text"])
    parts, dv = [], 0
    for i, sg in enumerate(shot["segs"]):
        p, d = seg_video(sg, i, sid)
        parts.append(p)
        dv += d
    lst = f"{TMP}/{sid}_parts.txt"
    with open(lst, "w", encoding="utf-8") as f:
        for p in parts:
            f.write(f"file '{p}'\n")
    raw = f"{TMP}/{sid}_raw.mp4"
    run(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", raw])
    T = max(dv, LEAD + da + TAIL)
    # 字幕依字數分配時間
    subs = split_sub(shot["text"])
    n = sum(len(s) for s in subs)
    inputs, filt, t = [], [], LEAD
    last = "[v0]"
    filt.append(f"[0:v]tpad=stop_mode=clone:stop_duration={max(T - dv, 0) + 0.1:.3f}[v0]")
    for k, s in enumerate(subs):
        png = f"{TMP}/{sid}_sub{k}.png"
        subtitle_png(png, s)
        inputs += ["-i", png]
        dt = da * len(s) / n
        a, b = t, t + dt if k < len(subs) - 1 else T
        filt.append(f"{last}[{k + 2}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[v{k + 1}]")
        last = f"[v{k + 1}]"
        t += dt
    filt.append(f"{last}format=yuv420p[vout]")
    filt.append(f"[1:a]adelay={int(LEAD * 1000)}|{int(LEAD * 1000)},apad[aout]")
    run(["-i", raw, "-i", wav] + inputs + ["-filter_complex", ";".join(filt), "-map", "[vout]", "-map", "[aout]",
         "-t", f"{T:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS),
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", out])
    print(f"{sid}: video {dv:5.1f}s  voice {da:5.1f}s  → {T:5.1f}s" + ("   ⚠ 畫面多出 %.1fs" % (dv - da - LEAD - TAIL) if dv > da + 3.5 else ""))
    return out, T


def main(only):
    results = []
    meta_path = f"{TMP}/durations.json"
    durs = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    for shot in edl.SHOTS:
        out = f"{TMP}/shot_{shot['id']}.mp4"
        if only and shot["id"] not in only and os.path.exists(out) and shot["id"] in durs:
            results.append((shot, out, durs[shot["id"]]))
            continue
        o, d = build_shot(shot)
        durs[shot["id"]] = d
        results.append((shot, o, d))
    json.dump(durs, open(meta_path, "w"))
    # 串接
    lst = f"{TMP}/all.txt"
    with open(lst, "w", encoding="utf-8") as f:
        for _, o, _ in results:
            f.write(f"file '{o}'\n")
    final = f"{OUT}/sports-center-demo.mp4"
    run(["-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
         "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final])
    # 章節與字幕稿
    t = 0
    chap, srt, idx = [], [], 1
    for shot, _, d in results:
        if shot.get("chapter"):
            chap.append(f"{int(t // 60):02d}:{int(t % 60):02d} {shot['chapter']}")
        if "text" in shot:
            _, da = tts(shot["text"])
            subs = split_sub(shot["text"])
            n = sum(len(s) for s in subs)
            tt = t + LEAD
            for k, s in enumerate(subs):
                dt = da * len(s) / n
                b = tt + dt if k < len(subs) - 1 else t + d
                srt.append(f"{idx}\n{fmt(tt)} --> {fmt(b)}\n{s}\n")
                idx += 1
                tt += dt
        t += d
    open(f"{OUT}/youtube-chapters.txt", "w", encoding="utf-8").write("\n".join(chap) + "\n")
    open(f"{OUT}/subtitles.srt", "w", encoding="utf-8").write("\n".join(srt))
    print("TOTAL %.1fs (%d:%02d)" % (t, t // 60, t % 60))
    print("\n".join(chap))


def fmt(t):
    return "%02d:%02d:%02d,%03d" % (t // 3600, t % 3600 // 60, int(t % 60), int((t % 1) * 1000))


if __name__ == "__main__":
    main(set(sys.argv[1:]))

#!/usr/bin/env python3
"""Make one SimranKaro promo post (carousel, single image or reel) from promo/content.json.

Usage:
    python3 promo/make_promo.py POST_ID [YYYY-MM-DD]
Writes promo/out/<date>/ : slide_01.jpg.. (carousel) | post.jpg (image) | reel.mp4 + cover.jpg (reel),
caption.txt and meta.json. Prints meta.json.

Reels need the Kokoro TTS model files in promo/tts/ (kokoro-v1.0.onnx, voices-v1.0.bin), downloaded from
https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0 (too big for git; see .gitignore).
"""
import sys, os, json, datetime, subprocess, tempfile, shutil
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = os.path.join(ROOT, "fonts")
F = lambda n: os.path.join(FONTS, n)
PA_B, PA_R = F("NotoSansGurmukhi-Bold.ttf"), F("NotoSansGurmukhi-Regular.ttf")
EN_B, EN_R, EN_SERIF = F("DejaVuSans-Bold.ttf"), F("DejaVuSans.ttf"), F("DejaVuSerif-Bold.ttf")

SAFFRON, GOLD, WHITE, MUTED = (255, 170, 60), (255, 215, 130), (255, 255, 255), (190, 195, 225)
ANDROID = "https://play.google.com/store/apps/details?id=com.makingyoulive.simrankaro"
IPHONE = "https://apps.apple.com/app/simran-karo/id6785572304"
HASHTAGS = "#WaheguruSimran #SimranKaro #Sikhi #Waheguru #Gurbani #Sikh #Simran #Nitnem #Hukamnama #Punjab #SikhCommunity #Khalsa"
VOICE = os.environ.get("SIMRAN_VOICE", "hf_beta")

_fc = {}
def font(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    return _fc[k]


def background(W, H, glow_y=0.0):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    top, bot = (12, 18, 48), (30, 20, 70)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gy = int(H * glow_y)
    ImageDraw.Draw(glow).ellipse([W * 0.13, gy - H * 0.12, W * 0.87, gy + H * 0.3], fill=(255, 153, 51, 85))
    return Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(int(W * 0.11))))


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def noemoji(t):
    return "".join(ch for ch in t if ord(ch) < 0x2190 or 0x0A00 <= ord(ch) <= 0x0A7F or ch in "·—→").strip()


def block(d, text, path, size, fill, y, W, maxw, gap=1.25, min_size=30, max_lines=4):
    """Draw centred wrapped text, shrinking the font until it fits max_lines. Returns new y."""
    text = noemoji(text)
    while True:
        f = font(path, size)
        lines = wrap(d, text, f, maxw)
        if len(lines) <= max_lines or size <= min_size:
            break
        size -= 4
    lh = int(size * gap * (1.35 if path in (PA_B, PA_R) else 1.0))
    for ln in lines:
        d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=fill)
        y += lh
    return y


def brand(d, W, H, page=None):
    f = font(EN_B, 28)
    t = "SIMRAN KARO"
    d.text(((W - d.textlength(t, font=f)) / 2, 60), t, font=f, fill=GOLD)
    f2 = font(EN_B, 32)
    t2 = "simrankaro.com"
    d.text(((W - d.textlength(t2, font=f2)) / 2, H - 95), t2, font=f2, fill=GOLD)
    if page:
        i, n = page
        x = W / 2 - (n * 26) / 2
        for k in range(n):
            r = 7 if k == i else 5
            c = SAFFRON if k == i else (255, 255, 255, 90)
            d.ellipse([x + k * 26 + 7 - r, H - 140 - r, x + k * 26 + 7 + r, H - 140 + r], fill=c)


def card(img, box, hl=False):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(box, radius=36,
        fill=(255, 170, 60, 45) if hl else (255, 255, 255, 20),
        outline=(255, 190, 90, 200) if hl else (255, 255, 255, 60), width=3)
    return Image.alpha_composite(img, layer)


def gurbani_panel(img, s, W, y0, y1):
    """Tuk in gold, source, English meaning, inside a card from y0 to y1."""
    img = card(img, [70, y0, W - 70, y1], hl=True)
    d = ImageDraw.Draw(img)
    y = y0 + 70
    y = block(d, "ੴ", PA_B, 60, SAFFRON, y, W, W - 200, max_lines=1) + 10
    y = block(d, s["gurbani"], PA_B, 70, GOLD, y, W, W - 220, max_lines=4) + 10
    src = s["source"].split(" · ")
    y = block(d, src[0], PA_R, 34, SAFFRON, y, W, W - 220, max_lines=1) + 6
    if len(src) > 1:
        gm = any("਀" <= ch <= "੿" for ch in src[1])  # Gurmukhi needs the Gurmukhi font
        y = block(d, src[1], PA_R if gm else EN_R, 28, SAFFRON, y, W, W - 220, max_lines=1)
    y += 40
    d.line([(W / 2 - 80, y), (W / 2 + 80, y)], fill=(255, 190, 90), width=2)
    block(d, s["en"], EN_R, 36, WHITE, y + 40, W, W - 240, max_lines=5)
    return img


def gurbani_panel_reel(img, sc, W):
    # narrower panel so the slow zoom never crops it
    big = Image.new("RGBA", (W + 120, img.height), (0, 0, 0, 0))
    inner = gurbani_panel(Image.new("RGBA", (W, img.height), (0, 0, 0, 0)), sc, W, 330, 1280)
    small = inner.resize((int(W * 0.86), int(img.height * 0.86)))
    img.alpha_composite(small, (int(W * 0.07), int(img.height * 0.04)))
    return img


def slide(s, W, H, page=None):
    kind = s.get("kind", "gurbani" if "gurbani" in s else "point")
    img = background(W, H, 0.05 if kind != "cover" else 0.3)
    d = ImageDraw.Draw(img)
    if kind == "cover":
        y = block(d, s["pa"], PA_B, 96, WHITE, H * 0.30, W, W - 220, max_lines=3) + 30
        y = block(d, s["en"], EN_SERIF, 46, SAFFRON, y, W, W - 180, max_lines=3) + 60
        if s.get("tag"):
            block(d, s["tag"], EN_B, 30, MUTED, y, W, W)
    elif kind == "point":
        img = card(img, [80, H * 0.24, W - 80, H * 0.76])
        d = ImageDraw.Draw(img)
        y = block(d, s["num"], EN_SERIF, 120, SAFFRON, H * 0.29, W, W) + 40
        y = block(d, s["pa"], PA_B, 82, WHITE, y, W, W - 240, max_lines=3) + 30
        block(d, s["en"], EN_R, 40, MUTED, y, W, W - 260, max_lines=4)
    elif kind == "gurbani":
        img = gurbani_panel(img, s, W, int(H * 0.17), int(H * 0.83))
        d = ImageDraw.Draw(img)
    elif kind == "cta":
        y = block(d, s["pa"], PA_B, 92, WHITE, H * 0.26, W, W - 160, max_lines=3) + 30
        y = block(d, s["en"], EN_SERIF, 42, SAFFRON, y, W, W - 180, max_lines=3) + 70
        img = card(img, [140, y, W - 140, y + 230], hl=True)
        d = ImageDraw.Draw(img)
        block(d, "Android · iPhone", EN_B, 46, WHITE, y + 50, W, W)
        block(d, "Link in bio / caption", EN_R, 34, GOLD, y + 135, W, W)
    elif kind == "question":
        img = card(img, [80, H * 0.25, W - 80, H * 0.75], hl=True)
        d = ImageDraw.Draw(img)
        y = block(d, s["pa"], PA_B, 92, WHITE, H * 0.31, W, W - 240, max_lines=3) + 40
        y = block(d, s["en"], EN_R, 42, MUTED, y, W, W - 260, max_lines=3) + 40
        if s.get("sub_pa"):
            block(d, s["sub_pa"], PA_B, 50, GOLD, y, W, W - 240, max_lines=2)
    brand(d, W, H, page)
    return img.convert("RGB")


def caption(p):
    return (f"{p['caption_pa']}\n\n{p['caption_en']}\n\n"
            "🙏 Simran Karo app — Waheguru Simran counter, Nitnem, daily Hukamnama\n"
            f"Android: {ANDROID}\niPhone: {IPHONE}\nwww.simrankaro.com\n\n{HASHTAGS}")


# ---------- reel ----------
def reel_frame(sc, W=1080, H=1920):
    img = background(W, H, 0.12)
    d = ImageDraw.Draw(img)
    if "gurbani" in sc:
        img = gurbani_panel(img, sc, W, 330, 1280) if False else gurbani_panel_reel(img, sc, W)
        d = ImageDraw.Draw(img)
    else:
        y = block(d, sc["pa"], PA_B, 104, WHITE, 560, W, W - 280, max_lines=3) + 40
        block(d, sc["en"], EN_SERIF, 50, SAFFRON, y, W, W - 280, max_lines=3)
    # subtitle box (Roman Hindi)
    ss = 44
    while True:
        sf = font(EN_B, ss)
        lines = wrap(d, sc["sub"], sf, W - 300)
        if len(lines) <= 3 or ss <= 32:
            break
        ss -= 2
    lines = lines[:4]
    bh = 70 * len(lines) + 50
    by = 1500
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle([120, by, W - 120, by + bh], radius=28, fill=(0, 0, 0, 150))
    img = Image.alpha_composite(img, layer)
    d = ImageDraw.Draw(img)
    y = by + 25
    for ln in lines:
        d.text(((W - d.textlength(ln, font=sf)) / 2, y), ln, font=sf, fill=WHITE)
        y += 70
    f = font(EN_B, 30)
    d.text(((W - d.textlength("SIMRAN KARO", font=f)) / 2, 150), "SIMRAN KARO", font=f, fill=GOLD)
    return img.convert("RGB")


def make_reel(p, out):
    import soundfile as sf
    from kokoro_onnx import Kokoro
    tts = os.path.join(HERE, "tts")
    k = Kokoro(os.path.join(tts, "kokoro-v1.0.onnx"), os.path.join(tts, "voices-v1.0.bin"))
    tmp = tempfile.mkdtemp()
    parts = []
    for i, sc in enumerate(p["scenes"]):
        samples, sr = k.create(sc["vo"], voice=VOICE, speed=0.92, lang="hi")
        wav = os.path.join(tmp, f"a{i}.wav")
        sf.write(wav, samples, sr)
        dur = len(samples) / sr + 0.6
        png = os.path.join(tmp, f"f{i}.png")
        reel_frame(sc).save(png)
        if i == 0:
            reel_frame(sc).save(os.path.join(out, "cover.jpg"), "JPEG", quality=92)
        clip = os.path.join(tmp, f"c{i}.mp4")
        # slow push-in zoom on the still, voice + 0.6s tail of silence
        vf = (f"scale=1188:2112,crop=1080:1920:'(iw-1080)/2*(1-t/{dur:.2f})':'(ih-1920)/2*(1-t/{dur:.2f})',"
              "fps=30,format=yuv420p")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", png, "-i", wav,
                        "-af", "apad", "-t", f"{dur:.2f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k", clip], check=True)
        parts.append(clip)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as fh:
        fh.writelines(f"file '{c}'\n" for c in parts)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", "-movflags", "+faststart", os.path.join(out, "reel.mp4")], check=True)
    shutil.rmtree(tmp)
    return ["reel.mp4", "cover.jpg"]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    pid = int(sys.argv[1])
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    date = sys.argv[2] if len(sys.argv) > 2 else datetime.datetime.now(ist).date().isoformat()
    posts = json.load(open(os.path.join(HERE, "content.json")))["posts"]
    p = next(x for x in posts if x["id"] == pid)
    out = os.path.join(HERE, "out", date)
    os.makedirs(out, exist_ok=True)
    W, H = 1080, 1350
    if p["format"] == "carousel":
        files = []
        for i, s in enumerate(p["slides"]):
            name = f"slide_{i + 1:02d}.jpg"
            slide(s, W, H, (i, len(p["slides"]))).save(os.path.join(out, name), "JPEG", quality=90)
            files.append(name)
    elif p["format"] == "image":
        s = dict(p)
        if "gurbani" in p:
            s["kind"] = "gurbani"
        else:
            s.update(kind="question", pa=p["headline_pa"])
        slide(s, W, H).save(os.path.join(out, "post.jpg"), "JPEG", quality=92)
        files = ["post.jpg"]
    else:
        files = make_reel(p, out)
    cap = caption(p)
    open(os.path.join(out, "caption.txt"), "w").write(cap)
    meta = {"date": date, "post_id": pid, "format": p["format"], "theme": p["theme"], "files": files,
            "gurbani": [x for x in [p.get("gurbani")] + [s.get("gurbani") for s in p.get("slides", []) + p.get("scenes", [])] if x]}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

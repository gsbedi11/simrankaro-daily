#!/usr/bin/env python3
"""Draw the daily "Yesterday's Top 5" Waheguru Simran leaderboard (1080x1080 JPEG) and its caption.

Usage:
    python3 make_top5.py STATS_JSON YYYY-MM-DD

STATS_JSON is the response of https://www.simrankaro.com/api/global-stats.php (fetched by the
GitHub Action, never by Claude). The leaderboard is read from its "top5_yesterday" list, found at
the top level or one level down (e.g. under "data"). Each entry may be a dict with a name field
(name / display_name / user_name / username / user) and a count field (count / total / simran /
simran_count / score / value), or a [name, count] pair.

Writes top5/images/<date>.jpg, top5/captions/<date>.txt and top5/data/<date>.json.
Exits with code 3 and prints "top5_yesterday is empty" when nobody did Simran that day.
"""
import json, os, sys, datetime
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
F = lambda n: os.path.join(FONTS, n)
SERIF_B, SANS_B, SANS = F("DejaVuSerif-Bold.ttf"), F("DejaVuSans-Bold.ttf"), F("DejaVuSans.ttf")
GURMUKHI_B, DEVANAGARI = F("NotoSansGurmukhi-Bold.ttf"), F("NotoSansDevanagari-Regular.ttf")

ANDROID = "https://play.google.com/store/apps/details?id=com.makingyoulive.simrankaro"
IPHONE = "https://apps.apple.com/app/simran-karo/id6785572304"

NAME_KEYS = ("name", "display_name", "displayName", "user_name", "username", "user", "full_name")
COUNT_KEYS = ("count", "total", "simran", "simran_count", "simranCount", "score", "value", "jaap")


def find_top5(d):
    if isinstance(d, dict):
        if "top5_yesterday" in d:
            return d["top5_yesterday"]
        for v in d.values():
            if isinstance(v, dict) and "top5_yesterday" in v:
                return v["top5_yesterday"]
    return None


def parse_rows(raw):
    rows = []
    for e in raw or []:
        if isinstance(e, (list, tuple)) and len(e) >= 2:
            name, cnt = e[0], e[1]
        elif isinstance(e, dict):
            name = next((e[k] for k in NAME_KEYS if e.get(k) not in (None, "")), None)
            cnt = next((e[k] for k in COUNT_KEYS if e.get(k) not in (None, "")), None)
        else:
            continue
        if name is None or cnt is None:
            continue
        try:
            cnt = int(str(cnt).replace(",", "").split(".")[0])
        except ValueError:
            continue
        name = " ".join(str(name).split()) or "Anonymous"
        rows.append((name, cnt))
    rows.sort(key=lambda r: -r[1])
    return rows[:5]


def fmt(n: int) -> str:
    return f"{n:,}"


def caption(rows, date):
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    lines = [f"🏆 Yesterday's Top 5 — Waheguru Simran ({date.day} {date:%B %Y})", ""]
    lines += [f"{medals[i]} {n} — {fmt(c)}" for i, (n, c) in enumerate(rows)]
    lines += [
        "",
        "Waheguru Ji 🙏 Congratulations to everyone who did Simran yesterday!",
        "Join the leaderboard — download Simran Karo:",
        f"Android: {ANDROID}",
        f"iPhone: {IPHONE}",
        "www.simrankaro.com",
        "#WaheguruSimran #SimranKaro #Sikhi #Waheguru #DailySimran #Leaderboard",
    ]
    return "\n".join(lines)


def font_for(text, size):
    if any("\u0a00" <= ch <= "\u0a7f" for ch in text):
        return ImageFont.truetype(GURMUKHI_B, size)
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return ImageFont.truetype(DEVANAGARI, size)
    return ImageFont.truetype(SANS_B, size)


def fit(d, text, size, max_w):
    """Shrink the font (down to 30px), then ellipsize, so the name never runs past max_w."""
    while size > 30 and d.textlength(text, font=font_for(text, size)) > max_w:
        size -= 2
    f = font_for(text, size)
    if d.textlength(text, font=f) > max_w:
        while len(text) > 1 and d.textlength(text + "…", font=f) > max_w:
            text = text[:-1]
        text = text.rstrip() + "…"
    return text, f


def draw(rows, date, out_path):
    W = H = 1080
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    top, bot = (12, 18, 48), (30, 20, 70)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([140, -120, 940, 420], fill=(255, 153, 51, 90))
    img = Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(img)

    SAFFRON, GOLD, WHITE, MUTED = (255, 170, 60), (255, 215, 130), (255, 255, 255), (190, 195, 225)
    RANK = [(255, 205, 80), (215, 220, 235), (225, 150, 90), SAFFRON, SAFFRON]

    def center(text, y, font, fill):
        d.text(((W - d.textlength(text, font=font)) / 2, y), text, font=font, fill=fill)

    center("SIMRAN KARO", 60, ImageFont.truetype(SANS_B, 30), GOLD)
    center("Yesterday's Top 5", 115, ImageFont.truetype(SERIF_B, 66), WHITE)
    center("Waheguru Simran", 195, ImageFont.truetype(SERIF_B, 58), SAFFRON)
    center(f"{date.day} {date:%B %Y}", 275, ImageFont.truetype(SANS, 30), MUTED)

    x0, x1, rh, gap, y0 = 90, 990, 104, 16, 340
    num_f, rank_f = ImageFont.truetype(SERIF_B, 50), ImageFont.truetype(SERIF_B, 46)
    for i, (name, cnt) in enumerate(rows):
        y = y0 + i * (rh + gap)
        card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle(
            [x0, y, x1, y + rh], radius=26,
            fill=(255, 170, 60, 55) if i == 0 else (255, 255, 255, 22),
            outline=(255, 190, 90, 200) if i == 0 else (255, 255, 255, 60), width=3)
        img = Image.alpha_composite(img, card)
        d = ImageDraw.Draw(img)
        # rank badge
        cx, cy, r = x0 + 58, y + rh / 2, 34
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RANK[i])
        rt = str(i + 1)
        bb = d.textbbox((0, 0), rt, font=rank_f)
        d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1]), rt, font=rank_f, fill=(25, 20, 55))
        # count (right aligned)
        ct = fmt(cnt)
        cw = d.textlength(ct, font=num_f)
        bb = d.textbbox((0, 0), ct, font=num_f)
        d.text((x1 - 36 - cw, cy - (bb[3] - bb[1]) / 2 - bb[1]), ct, font=num_f, fill=GOLD if i == 0 else WHITE)
        # name
        nx = x0 + 120
        name_t, nf = fit(d, name, 44, (x1 - 36 - cw - 40) - nx)
        bb = d.textbbox((0, 0), name_t, font=nf)
        d.text((nx, cy - (bb[3] - bb[1]) / 2 - bb[1]), name_t, font=nf, fill=WHITE)

    center("Waheguru Ji Ka Khalsa, Waheguru Ji Ki Fateh", 945, ImageFont.truetype(SANS, 28), MUTED)
    center("simrankaro.com", 993, ImageFont.truetype(SANS_B, 34), GOLD)
    img.convert("RGB").save(out_path, "JPEG", quality=92)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    data = json.load(open(sys.argv[1]))
    date = datetime.date.fromisoformat(sys.argv[2])
    raw = find_top5(data)
    if raw is None:
        print("top5_yesterday not found in the API response; keys:", list(data)[:30] if isinstance(data, dict) else type(data))
        sys.exit(2)
    rows = parse_rows(raw)
    if not rows:
        print("top5_yesterday is empty")
        sys.exit(3)
    out = os.path.join(HERE, "top5")
    for sub in ("images", "captions", "data"):
        os.makedirs(os.path.join(out, sub), exist_ok=True)
    img_path = os.path.join(out, "images", f"{date}.jpg")
    draw(rows, date, img_path)
    cap = caption(rows, date)
    open(os.path.join(out, "captions", f"{date}.txt"), "w").write(cap)
    json.dump({"date": str(date), "top5": [{"name": n, "count": c} for n, c in rows]},
              open(os.path.join(out, "data", f"{date}.json"), "w"), indent=2, ensure_ascii=False)
    print(img_path)
    print("---")
    print(cap)

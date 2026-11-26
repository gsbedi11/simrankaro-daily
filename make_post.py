#!/usr/bin/env python3
"""Draw the daily 'Today's Waheguru Simran' image (1080x1080 JPEG) and print the caption.

Usage:
    python3 make_post.py TODAY WEEK MONTH TOTAL [YYYY-MM-DD]
Numbers are the exact counts from https://www.simrankaro.com/api/global-stats.php
(today_total, week_total, month_total, all_time_total). The date defaults to today in IST.
Writes images/<date>.jpg and captions/<date>.txt.
"""
import sys, os, datetime
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
FB, FS, FR = (os.path.join(FONTS, f) for f in ("DejaVuSerif-Bold.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"))

ANDROID = "https://play.google.com/store/apps/details?id=com.makingyoulive.simrankaro"
IPHONE = "https://apps.apple.com/app/simran-karo/id6785572304"


def short(n: int) -> str:
    """Exact below 10,000 (like '5082'), then k / M with one decimal."""
    if n >= 1_000_000:
        s = f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
    elif n >= 10_000:
        s = f"{n / 1_000:.1f}".rstrip("0").rstrip(".") + "k"
    else:
        s = str(n)
    return s


def caption(today, week, month, total):
    return (
        "🙏 Today's Waheguru Simran\n"
        f"Today: {short(today)}\n"
        f"This Week: {short(week)}\n"
        f"This Month: {short(month)}\n"
        f"Total Simran: {short(total)}\n"
        "Do Daily Waheguru Simran — Download our app\n"
        f"Android: {ANDROID}\n"
        f"iPhone: {IPHONE}\n"
        "www.simrankaro.com\n"
        "#WaheguruSimran #SimranKaro #Sikhi #Waheguru #DailySimran"
    )


def draw(today, week, month, total, date: datetime.date, out_path):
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

    def center(text, y, font, fill, x0=0, w=W):
        d.text((x0 + (w - d.textlength(text, font=font)) / 2, y), text, font=font, fill=fill)

    center("SIMRAN KARO", 70, ImageFont.truetype(FS, 30), GOLD)
    center("Today's", 135, ImageFont.truetype(FB, 64), WHITE)
    center("Waheguru Simran", 210, ImageFont.truetype(FB, 78), SAFFRON)
    center(f"{date.day} {date:%B %Y}", 315, ImageFont.truetype(FR, 30), MUTED)

    stats = [("TODAY'S SIMRAN", today), ("THIS WEEK", week), ("THIS MONTH", month), ("TOTAL SIMRAN", total)]
    cw, ch, gap = 430, 230, 40
    x0, y0 = (W - 2 * cw - gap) / 2, 390
    num_f, lab_f = ImageFont.truetype(FB, 84), ImageFont.truetype(FS, 26)
    for i, (label, val) in enumerate(stats):
        cx, cy = x0 + (i % 2) * (cw + gap), y0 + (i // 2) * (ch + gap)
        hl = i == 3
        card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle(
            [cx, cy, cx + cw, cy + ch], radius=28,
            fill=(255, 170, 60, 55) if hl else (255, 255, 255, 22),
            outline=(255, 190, 90, 200) if hl else (255, 255, 255, 60), width=3)
        img = Image.alpha_composite(img, card)
        d = ImageDraw.Draw(img)
        center(short(val), cy + 40, num_f, GOLD if hl else WHITE, cx, cw)
        center(label, cy + 160, lab_f, SAFFRON, cx, cw)

    center("Waheguru Ji Ka Khalsa, Waheguru Ji Ki Fateh", 920, ImageFont.truetype(FR, 28), MUTED)
    center("simrankaro.com", 975, ImageFont.truetype(FS, 34), GOLD)
    img.convert("RGB").save(out_path, "JPEG", quality=92)


if __name__ == "__main__":
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    nums = [int(str(a).replace(",", "")) for a in sys.argv[1:5]]
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    date = (datetime.date.fromisoformat(sys.argv[5]) if len(sys.argv) > 5
            else datetime.datetime.now(ist).date())
    os.makedirs(os.path.join(HERE, "images"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "captions"), exist_ok=True)
    img_path = os.path.join(HERE, "images", f"{date.isoformat()}.jpg")
    draw(*nums, date, img_path)
    cap = caption(*nums)
    with open(os.path.join(HERE, "captions", f"{date.isoformat()}.txt"), "w") as f:
        f.write(cap)
    print(img_path)
    print("---")
    print(cap)

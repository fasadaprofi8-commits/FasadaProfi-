#!/usr/bin/env python3
"""Vytvoří vertikální video (1080x1920) z fotek realizace fasády.

Použití:  python3 make_video.py [výstup.mp4]
Potřebuje: Pillow, ffmpeg.
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).parent
PHOTOS = HERE / "photos"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "fasadaprofi_realizace.mp4"

W, H = 1080, 1920
FPS = 30
SLIDE = 3.6      # délka jednoho snímku (s)
FADE = 0.6       # prolínání (s)
# --- Barvy značky FASADAPROFI (změňte zde) ---
ACCENT = (242, 145, 0)     # oranžová  #F29100
DARK = (27, 36, 44)        # grafit    #1B242C
LIGHT = (236, 240, 243)    # světlá    #ECF0F3
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

STEPS = [
    ("01_sokl_xps.jpg", "KROK 1", "Zateplení soklu", "XPS desky Fibran"),
    ("02_rost_konzoly.jpg", "KROK 2", "Dřevěný rošt", "kotvený na ocelových konzolách"),
    ("03_rost_stit.jpg", "KROK 3", "Rošt a ostění oken", "připraveno na celém štítu"),
    ("04_vata_bok.jpg", "KROK 4", "Tepelná izolace", "desky z minerální vaty"),
    ("05_vata_stit.jpg", "KROK 4", "Izolace štítu", "minerální vata mezi rošt"),
    ("06_folie_juta.jpg", "KROK 5", "Difuzní fólie", "JUTADACH 135 – ochrana izolace"),
]


def font(path, size):
    return ImageFont.truetype(path, size)


def load(name):
    return ImageOps.exif_transpose(Image.open(PHOTOS / name)).convert("RGB")


def make_bg(img):
    """Rozmazané pozadí přes celou výšku."""
    bg = ImageOps.fit(img, (W // 4, H // 4))
    bg = bg.filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.BILINEAR)
    return Image.blend(bg, Image.new("RGB", (W, H), DARK), 0.55)


def ease(x):
    return x * x * (3 - 2 * x)


class Slide:
    def __init__(self, img, zoom_in=True):
        self.bg = make_bg(img)
        fw = W
        fh = round(img.height * fw / img.width)
        # foto ve vyšším rozlišení kvůli zoomu
        self.fg = img.resize((round(fw * 1.12), round(fh * 1.12)), Image.LANCZOS)
        self.fw, self.fh = fw, fh
        self.zoom_in = zoom_in
        self.top = (H - fh) // 2 - 60

    def base(self, p):
        z = 1.0 + 0.10 * (p if self.zoom_in else 1 - p)
        cw, ch = self.fw * 1.12 / z, self.fh * 1.12 / z
        cx, cy = self.fg.width / 2, self.fg.height / 2
        crop = self.fg.crop((round(cx - cw / 2), round(cy - ch / 2),
                             round(cx + cw / 2), round(cy + ch / 2)))
        frame = self.bg.copy()
        frame.paste(crop.resize((self.fw, self.fh), Image.BILINEAR), (0, self.top))
        return frame


def overlay_caption(frame, step, title, sub, t):
    """Popisek s animací vyjetí zespodu."""
    a = ease(min(1.0, max(0.0, (t - 0.25) / 0.5)))
    if a <= 0:
        return frame
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    off = round((1 - a) * 60)
    y0 = H - 400 + off
    d.rounded_rectangle((50, y0, W - 50, y0 + 290), 28, fill=DARK + (round(225 * a),))
    d.rounded_rectangle((50, y0, 64, y0 + 290), 7, fill=ACCENT + (round(255 * a),))
    d.text((100, y0 + 34), step, font=font(FONT_B, 40), fill=ACCENT + (round(255 * a),))
    d.text((100, y0 + 92), title, font=font(FONT_B, 72), fill=(255, 255, 255, round(255 * a)))
    d.text((100, y0 + 190), sub, font=font(FONT_R, 44), fill=LIGHT + (round(255 * a),))
    return Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB")


def brand_top(frame):
    d = ImageDraw.Draw(frame)
    x0, x1 = wordmark(d, 110, 44, 255)
    d.rectangle((x0, 172, x1, 178), fill=ACCENT)
    return frame


def wordmark(d, y, size, alpha):
    """Logotyp: FASADA bílou + PROFI oranžovou."""
    f = font(FONT_B, size)
    w1, w2 = d.textlength("FASADA", font=f), d.textlength("PROFI", font=f)
    x = (W - w1 - w2) / 2
    d.text((x, y), "FASADA", font=f, fill=(255, 255, 255, alpha))
    d.text((x + w1, y), "PROFI", font=f, fill=ACCENT + (alpha,))
    return x, x + w1 + w2


def centered(d, y, text, f, fill):
    tw = d.textlength(text, font=f)
    d.text(((W - tw) / 2, y), text, font=f, fill=fill)


def card(bg, lines, t, dur):
    a = ease(min(1.0, t / 0.6))
    frame = bg.copy()
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for y, text, f, col in lines:
        if text == "FASADAPROFI":
            wordmark(d, y + round((1 - a) * 40), f.size, round(255 * a))
            continue
        centered(d, y + round((1 - a) * 40), text, f, col + (round(255 * a),))
    return Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB")


def main():
    imgs = [load(s[0]) for s in STEPS]
    slides = [Slide(im, zoom_in=(i % 2 == 0)) for i, im in enumerate(imgs)]
    intro_bg = Image.blend(make_bg(imgs[0]), Image.new("RGB", (W, H), DARK), 0.5)
    outro_bg = Image.blend(make_bg(imgs[-1]), Image.new("RGB", (W, H), DARK), 0.5)

    intro_lines = [
        (720, "FASADAPROFI", font(FONT_B, 110), (255, 255, 255)),
        (870, "Odvětrávaná fasáda", font(FONT_B, 64), ACCENT),
        (960, "průběh realizace", font(FONT_R, 54), LIGHT),
    ]
    outro_lines = [
        (640, "Zateplení a fasády", font(FONT_B, 72), (255, 255, 255)),
        (740, "na klíč", font(FONT_B, 72), (255, 255, 255)),
        (900, "FASADAPROFI", font(FONT_B, 100), ACCENT),
        (1060, "Poptejte nezávazně", font(FONT_R, 52), LIGHT),
    ]

    # segmenty: (délka, funkce(t)->frame)
    segs = [(2.8, lambda t: card(intro_bg, intro_lines, t, 2.8))]
    for s, (_, step, title, sub) in zip(slides, STEPS):
        def render(t, s=s, step=step, title=title, sub=sub):
            fr = s.base(t / SLIDE)
            fr = brand_top(fr)
            return overlay_caption(fr, step, title, sub, t)
        segs.append((SLIDE, render))
    segs.append((3.4, lambda t: card(outro_bg, outro_lines, t, 3.4)))

    starts, acc = [], 0.0
    for dur, _ in segs:
        starts.append(acc)
        acc += dur - FADE
    total = acc + FADE

    music = HERE / "music.wav"
    subprocess.run([sys.executable, str(HERE / "make_music.py"), f"{total:.2f}", str(music)], check=True)

    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(music),
           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(OUT)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    n = round(total * FPS)
    for i in range(n):
        t = i / FPS
        active = [(k, t - st) for k, st in enumerate(starts) if 0 <= t - st < segs[k][0]]
        k, lt = active[-1]
        frame = segs[k][1](lt)
        if len(active) > 1 and lt < FADE:
            pk, plt = active[-2]
            frame = Image.blend(segs[pk][1](plt), frame, ease(lt / FADE))
        proc.stdin.write(frame.tobytes())
        if i % 150 == 0:
            print(f"{i}/{n}", flush=True)
    proc.stdin.close()
    proc.wait()
    print("Hotovo:", OUT, f"({total:.1f} s)")


if __name__ == "__main__":
    main()

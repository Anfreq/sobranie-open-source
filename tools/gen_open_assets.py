#!/usr/bin/env python3
"""Свободные заменители ресурсов для публичной (open source) копии «Собрания».

Всё здесь создаётся кодом и принадлежит проекту (лицензия проекта): никаких чужих записей и фотографий.
  • sounds(out_dir)  — 10 коротких звуков интерфейса (синтез, MP3 моно) под теми же именами, что ждёт SND_LIB;
  • banners()        — 10 баннеров 680×380 (градиент + простой символ) вместо фото;
Запуск вручную:  python3 tools/gen_open_assets.py --sounds src/public/sounds
Нужны: Python 3, numpy, Pillow, ffmpeg.
"""
import io, math, os, subprocess, sys, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)  # детерминированно: одинаковый результат при каждом запуске

def env(n, a=.01, r=.08):
    e = np.ones(n); na, nr = min(int(a * SR), n // 2), min(int(r * SR), n // 2)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] = np.minimum(e[-nr:], np.linspace(1, 0, nr))
    return e

def tone(f, d, vol=.35, a=.008, r=.12, f2=None):
    n = int(d * SR); t = np.arange(n) / SR
    fr = np.linspace(f, f2 if f2 else f, n)
    ph = 2 * np.pi * np.cumsum(fr) / SR
    return (np.sin(ph) + .25 * np.sin(2 * ph)) * env(n, a, r) * vol

def place(parts, total):
    out = np.zeros(int(total * SR))
    for at, s in parts:
        i = int(at * SR); out[i:i + len(s)] += s[:len(out) - i]
    return out

def lowpass_noise(d, cutoff, vol):
    n = int(d * SR); x = rng.standard_normal(n); y = np.zeros(n); k = math.exp(-2 * math.pi * cutoff / SR)
    for i in range(1, n): y[i] = (1 - k) * x[i] + k * y[i - 1]
    y /= max(1e-9, np.abs(y).max()); return y * vol

SPEC = {
  'sob-bubbles':      lambda: place([(i * .09, tone(500 + 140 * i, .09, .22, r=.05, f2=700 + 160 * i)) for i in range(6)], .8),
  'sob-ihti-appear':  lambda: place([(0, tone(660, .18, .3)), (.12, tone(990, .3, .3))], .5),
  'sob-ihti-hide':    lambda: place([(0, tone(990, .15, .28)), (.1, tone(660, .3, .28))], .45),
  'sob-ihti-tap':     lambda: tone(880, .07, .3, r=.05),
  'sob-message':      lambda: place([(0, tone(784, .12, .3)), (.1, tone(1175, .22, .3))], .4),
  'sob-notify':       lambda: place([(0, tone(660, .1, .3)), (.12, tone(880, .1, .3)), (.24, tone(1100, .25, .3))], .6),
  'sob-start':        lambda: place([(0, tone(300, .6, .3, a=.1, r=.3, f2=520)), (.35, tone(780, .4, .25, r=.25))], 1.0),
  'sob-step':         lambda: tone(520, .06, .25, r=.04),
  'sob-success':      lambda: place([(i * .1, tone(f, .35, .3, r=.2)) for i, f in enumerate((523, 659, 784, 1047))], .9),
  'sob-tree':         lambda: lowpass_noise(1.6, 900, .22) * env(int(1.6 * SR), .25, .5),
}

def _wav(x):
    x = np.clip(x, -1, 1); b = io.BytesIO()
    with wave.open(b, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
    return b.getvalue()

def sounds(out_dir, names=None):
    """Пишет MP3 в out_dir. names — список готовых имён файлов вида 'sob-start.<хеш>.mp3'; хеш берётся из них."""
    os.makedirs(out_dir, exist_ok=True)
    for key, fn in SPEC.items():
        fname = next((n for n in (names or []) if n.startswith(key + '.')), key + '.mp3')
        p = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'wav', '-i', 'pipe:0', '-ac', '1', '-ar', '44100',
                            '-b:a', '48k', os.path.join(out_dir, fname)], input=_wav(fn()), capture_output=True)
        if p.returncode: raise SystemExit('ffmpeg: ' + p.stderr.decode()[:300])

BANNERS = {  # ключ → (цвет1, цвет2, символ)
  'star': ('#1d2a5b', '#6a5acd', 'star'), 'dove': ('#2b6cb0', '#bee3f8', 'circle'), 'fish': ('#0b5563', '#38b2ac', 'fish'),
  'light': ('#7b4a12', '#f6ad55', 'rays'), 'rainbow': ('#553c9a', '#ed64a6', 'arcs'), 'fire': ('#9b2c2c', '#f6ad55', 'flame'),
  'wheat': ('#744210', '#ecc94b', 'lines'), 'lamp': ('#22543d', '#9ae6b4', 'circle'), 'eagle': ('#2a4365', '#90cdf4', 'wing'),
  'waters': ('#0c4a6e', '#7dd3fc', 'waves'),
}

def banners(w=680, h=380):
    from PIL import Image, ImageDraw
    out = {}
    for key, (c1, c2, shape) in BANNERS.items():
        a = np.array([int(c1[i:i + 2], 16) for i in (1, 3, 5)], float); b = np.array([int(c2[i:i + 2], 16) for i in (1, 3, 5)], float)
        t = np.linspace(0, 1, h)[:, None, None]; grad = (a * (1 - t) + b * t) * np.ones((1, w, 1))
        im = Image.fromarray(grad.astype('uint8'), 'RGB'); d = ImageDraw.Draw(im, 'RGBA'); cx, cy = w // 2, h // 2
        col = (255, 255, 255, 150)
        if shape == 'star':
            pts = [(cx + (110 if i % 2 == 0 else 45) * math.sin(i * math.pi / 5), cy - (110 if i % 2 == 0 else 45) * math.cos(i * math.pi / 5)) for i in range(10)]; d.polygon(pts, fill=col)
        elif shape == 'circle': d.ellipse((cx - 90, cy - 90, cx + 90, cy + 90), fill=col)
        elif shape == 'fish': d.ellipse((cx - 110, cy - 55, cx + 70, cy + 55), fill=col); d.polygon([(cx + 60, cy), (cx + 130, cy - 55), (cx + 130, cy + 55)], fill=col)
        elif shape == 'rays':
            for i in range(12): ang = i * math.pi / 6; d.line((cx, cy, cx + 260 * math.cos(ang), cy + 260 * math.sin(ang)), fill=col, width=9)
        elif shape == 'arcs':
            for r in (150, 115, 80): d.arc((cx - r, cy - r + 60, cx + r, cy + r + 60), 180, 360, fill=col, width=14)
        elif shape == 'flame': d.polygon([(cx, cy - 120), (cx + 70, cy + 20), (cx + 35, cy + 110), (cx - 35, cy + 110), (cx - 70, cy + 20)], fill=col)
        elif shape == 'lines':
            for i in range(-5, 6): d.line((cx + i * 40, cy + 110, cx + i * 40 + 15, cy - 110), fill=col, width=7)
        elif shape == 'wing': d.polygon([(cx - 190, cy + 60), (cx, cy - 110), (cx + 190, cy + 60), (cx, cy + 20)], fill=col)
        elif shape == 'waves':
            for k in range(4): d.line([(x, cy - 60 + k * 40 + 14 * math.sin(x / 28)) for x in range(40, w - 40, 6)], fill=col, width=8)
        buf = io.BytesIO(); im.save(buf, 'JPEG', quality=80); out[key] = buf.getvalue()
    return out

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['--sounds'] and len(a) > 1: sounds(a[1]); print('звуки →', a[1])
    else: print(__doc__)


def icons(out_dir):
    """Значки приложения для ПУБЛИЧНОЙ копии: рисуются кодом (градиент + контур рыбки), без текста и сторонних шрифтов.
    Происхождение приватных значков не задокументировано, поэтому в открытую копию они не попадают."""
    from PIL import Image, ImageDraw
    os.makedirs(out_dir, exist_ok=True)
    def draw(size, maskable):
        S = size * 4
        im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        g = Image.new('RGB', (S, S))
        px = g.load()
        for y in range(S):
            for x in range(S):
                t = (x + y) / (2 * S)
                px[x, y] = (int(255 - 70 * t), int(150 - 20 * t), int(120 + 90 * t))
        mask = Image.new('L', (S, S), 0)
        d = ImageDraw.Draw(mask)
        if maskable: d.rectangle([0, 0, S, S], fill=255)
        else: d.rounded_rectangle([int(S * .06), int(S * .06), int(S * .94), int(S * .94)], radius=int(S * .22), fill=255)
        im.paste(g, (0, 0), mask)
        d = ImageDraw.Draw(im)
        k = .40 if maskable else .52            # доля ширины значка, занятая рыбкой (maskable — в безопасной зоне)
        w = S * k / 2; cx, cy = S / 2 - .175 * w, S / 2
        pts = [(cx + w * x / 100, cy - w * .55 * (1 - (x / 100) ** 2) * 1.0) for x in range(-100, 101, 2)]
        pts += [(cx + w * x / 100, cy + w * .55 * (1 - (x / 100) ** 2) * 1.0) for x in range(100, -101, -2)]
        n = len(pts) // 2
        for part in (pts[:n], pts[n:]):
            d.line(part, fill=(255, 255, 255, 255), width=int(S * .028), joint='curve')
        rr = S * .014
        for (px_, py_) in (pts[0], pts[n - 1]):
            d.ellipse([px_ - rr, py_ - rr, px_ + rr, py_ + rr], fill='white')
        tx = cx + w
        d.line([(tx - w * .12, cy), (tx + w * .35, cy - w * .38)], fill='white', width=int(S * .028))
        d.line([(tx - w * .12, cy), (tx + w * .35, cy + w * .38)], fill='white', width=int(S * .028))
        r = S * .018
        d.ellipse([cx - w * .62 - r, cy - w * .08 - r, cx - w * .62 + r, cy - w * .08 + r], fill='white')
        return im.resize((size, size), Image.LANCZOS)
    for name, size, mk in (('icon-180.png', 180, False), ('icon-192.png', 192, False), ('icon-512.png', 512, False), ('maskable-512.png', 512, True)):
        draw(size, mk).save(os.path.join(out_dir, name))

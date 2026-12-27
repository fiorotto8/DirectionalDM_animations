"""Words on the 3D clips: python3 labels.py [clip ...] [--at t ...] [--clean]

The frames come from Blender (build/frames/<clip>, or the film's own frames for the wind) and build/<clip>.json says
where the parts of the scene fall on the page. --clean writes the same clips without a word on them.
"""
import json
import sys
from multiprocessing import get_context
from pathlib import Path

import cairo
import numpy as np

import flat
from flat import INK, NOTE, SOFT, W, H, arrow, dots, ease, halo, line, text

HERE = Path(__file__).parent
BUILD, FILM = HERE / "build", HERE.parent / "film" / "build" / "frames"
OUT = flat.OUT
WORDS = True


class Shot:
    """Frames on disk and the page positions of the anchors."""

    def __init__(self, name, folder):
        d = json.loads((BUILD / f"{name}.json").read_text())
        self.fps, self.at, self.folder = d["fps"], d["at"], folder / name
        self.length = len(self.at) / self.fps

    def paint(self, c, t, alpha=1.0):
        f = min(max(round(t * self.fps), 0), len(self.at) - 1)
        s = cairo.ImageSurface.create_from_png(str(self.folder / f"{f:04d}.png"))
        c.save()
        c.scale(W / s.get_width(), H / s.get_height())
        c.set_source_surface(s)
        c.paint_with_alpha(alpha)
        c.restore()

    def __call__(self, t, name):
        f = min(max(t * self.fps, 0), len(self.at) - 1)
        a, b = (np.array(self.at[k][name][:2]) for k in (int(f), min(int(f) + 1, len(self.at) - 1)))
        x, y = a + (b - a) * (f % 1)
        return np.array([x * W, (1 - y) * H])


def tag(c, at, words, by, alpha=1.0, size=34, sub=None, align=None):
    """A name beside its thing, joined to it by a thin line; by = where the words go, relative to the thing."""
    if alpha <= 0:
        return
    at = np.asarray(at, float)
    p = at + by
    align = align if align is not None else (0.0 if by[0] > 60 else 1.0 if by[0] < -60 else 0.5)
    up = np.sign(by[1]) or 1
    end = p - [0, up * size * 0.8] if align == 0.5 else p + [(-14 if align == 0 else 14), 0]
    if align == 0.5 and sub and up < 0:
        end = end + [0, size * 1.1]
    line(c, (at, end), "#070b14", 6, 0.35 * alpha)
    line(c, (at, end), INK, 2, 0.85 * alpha)
    dots(c, [at], 5, INK, alpha)
    text(c, *p, words, size, INK, align, alpha, "bold", 0.6)
    if sub:
        text(c, p[0], p[1] + size * 1.15, sub, size * 0.8, "#d5dcea", align, alpha, "normal", 0.6)


def note(c, words):
    text(c, W - 48, H - 26, words, 24, INK, 1.0, 0.7, edge=1.0)


def shade(c, top, alpha):
    """Darkens the page from the height top down to the bottom edge, so that words stay readable."""
    g = cairo.LinearGradient(0, top, 0, H)
    g.add_color_stop_rgba(0, *flat.rgb(flat.SURFACE), 0)
    g.add_color_stop_rgba(0.45, *flat.rgb(flat.SURFACE), alpha)
    g.add_color_stop_rgba(1, *flat.rgb(flat.SURFACE), alpha)
    c.set_source(g)
    c.paint()


# ---------------------------------------------------------------- the working principle
def tpc():
    shot = Shot("tpc", BUILD / "frames")
    ev = np.load(BUILD / "tpc-event.npz")
    arrive, land = ev["arrive"], ev["land"]
    order = np.argsort(arrive)
    rng = np.random.default_rng(2)
    # the camera's picture of the last foil, 2.6 x 2.16 units wide
    shape = (216, 260)
    many = np.repeat(land[order], 9, 0)
    chunks = np.array_split(np.arange(len(many)), 60)
    pics = []
    for q in chunks:
        at = many[q] + rng.normal(scale=0.028, size=(len(q), 2))
        pics.append(np.histogram2d(at[:, 1], at[:, 0], bins=shape, range=((-1.08, 1.08), (-1.3, 1.3)))[0] * 6)
    stack = np.cumsum(np.stack([np.zeros(shape), *pics]), 0)
    when = np.array([arrive.min() - 0.01, *(arrive[order[q[-1] // 9]] for q in chunks)])
    noise = rng.normal(scale=0.7, size=shape)
    ts = np.linspace(arrive.min() - 0.9, arrive.max() + 0.7, 500)
    wave = np.exp(-(ts[:, None] - arrive[None]) ** 2 / (2 * 0.07 ** 2)).sum(1)
    wave /= wave.max()
    steps = ((2.2, 3.6, "A nucleus recoils and frees electrons"), (3.8, 6.4, "The electrons drift to the GEMs"),
             (6.7, 9.2, "The GEMs multiply them and give light"), (9.5, 99, "Camera and PMTs together: a track in 3D"))
    lo, hi = np.quantile(arrive, [0.02, 0.98])

    def draw(c, t):
        shot.paint(c, t)
        if not WORDS:
            return
        q = float(ease(t, 0.2, 1.0))
        tag(c, shot(t, "cathode"), "cathode", (0, -78), q)
        tag(c, shot(t, "gas"), "He:CF<sub>4</sub>  60:40", (20, -98), q, align=0.5)
        tag(c, shot(t, "gems"), "triple GEM", (10, -108), q, align=0.5)
        tag(c, shot(t, "camera"), "sCMOS camera", (70, -190), q, align=0.5)
        tag(c, shot(t, "pmt"), "PMTs", (112, -44), q)
        tag(c, shot(t, "cage"), "field cage", (0, 86), q)
        a = float(ease(t, 1.3, 1.6) * (1 - ease(t, 2.6, 3.2)))
        text(c, 226, 66, "WIMP", 36, INK, 1.0, a, "bold", 0.6)
        for a, b, words in steps:
            text(c, 72, 918, words, 40, INK, 0.0, float(ease(t, a, a + 0.5) * (1 - ease(t, b, b + 0.3))), "bold")
        # what the two of them see
        q = float(ease(t, 5.6, 6.4))
        if q > 0:
            i = np.interp(t, when, np.arange(len(when)))
            img = noise + stack[int(i)] * (1 - i % 1) + stack[min(int(i) + 1, len(stack) - 1)] * (i % 1)
            x, y, w, h = 1010, 800, 289, 240
            text(c, x, 764, "Camera: x, y, energy", 32, INK, 0, q, "bold")
            flat.picture(c, flat.film(img, 45)[::-1], x, y, w, h, q)
            c.rectangle(x, y, w, h)
            c.set_source_rgba(*flat.rgb(SOFT), 0.6 * q)
            c.set_line_width(2)
            c.stroke()
            x, w, base = 1440, 400, 1000
            text(c, x, 764, "PMTs: time, so Δz", 32, INK, 0, q, "bold")
            line(c, ((x, base), (x + w, base)), SOFT, 2, 0.8 * q)
            k = ts <= t
            if k.sum() > 2:
                line(c, np.stack([x + (ts[k] - ts[0]) / np.ptp(ts) * w, base - wave[k] * 170], -1), "#ff9d4d", 4, q)
            u = float(ease(t, 8.9, 9.5))
            a, b = (x + (v - ts[0]) / np.ptp(ts) * w for v in (lo, hi))
            line(c, ((a, base + 22), (b, base + 22)), INK, 4, u)
            for v in (a, b):
                line(c, ((v, base + 14), (v, base + 30)), INK, 4, u)
            text(c, (a + b) / 2, base + 50, "Δt", 30, INK, 0.5, u, "bold")
        text(c, 72, 984, "illustration, not to scale", 24, NOTE)
    return shot.length, draw


# ---------------------------------------------------------------- the amplification
def gem():
    shot = Shot("gem", BUILD / "frames")

    def draw(c, t):
        shot.paint(c, t)
        if not WORDS:
            return
        a = float(ease(t, 0.3, 0.7) * (1 - ease(t, 1.2, 1.6)))
        text(c, *(shot(t, "hero") + [44, 0]), "one electron", 38, INK, 0, a, "bold", 0.6)
        a = float(ease(t, 0.4, 0.9) * (1 - ease(t, 1.7, 2.2)))
        if a > 0:
            p, q = shot(t, "hole") + [0, 88], shot(t, "pitch") + [0, 88]
            q = np.array([q[0], p[1]])
            line(c, (p, q), INK, 4, a)
            for v in (p, q):
                line(c, (v - [0, 12], v + [0, 12]), INK, 4, a)
            text(c, *((p + q) / 2 + [0, 38]), "140 µm", 34, INK, 0.5, a, "bold", 0.6)
        k = float(ease(t, 5.4, 6.4))
        for i, n in enumerate(("gem1", "gem2", "gem3")):
            y = shot(t, n)[1] + (50 if i == 0 else -58)
            text(c, 60, y, f"GEM {i + 1}", 38, INK, 0, k * float(ease(y, 30, 80)), "bold", 0.8)    # not cut by the top edge
        q = float(ease(t, 9.4, 10.4))
        shade(c, 840, 0.82 * q)
        text(c, 60, 950, "1 electron in, up to 10<sup>6</sup> out", 42, INK, 0, q, "bold", 0.85)
        text(c, 60, 1004, "light at 620 nm and in the UV, about 0.07 photons per electron", 32, "#d5dcea", 0, q, "normal", 0.85)
        note(c, "illustration, gaps not to scale")
    return shot.length, draw


# ---------------------------------------------------------------- the next detector
def cygno04():
    shot = Shot("cygno04", BUILD / "frames")

    def draw(c, t):
        shot.paint(c, t)
        if not WORDS:
            return
        a = float(ease(t, 0.2, 0.9) * (1 - ease(t, 8.2, 8.9)))
        text(c, 64, 76, "CYGNO-04", 58, INK, 0, a, "bold", 0.6)
        text(c, 64, 138, "0.4 m³ of He:CF<sub>4</sub> underground at LNGS", 34, "#d5dcea", 0, a, "normal", 0.6)
        tag(c, shot(t, "water"), "100 cm of water", (0, -120), float(ease(t, 0.7, 1.3) * (1 - ease(t, 2.4, 3.0))), 38)
        tag(c, shot(t, "copper"), "10 cm of copper", (360, -120), float(ease(t, 4.1, 4.7) * (1 - ease(t, 5.6, 6.2))), 38)
        tag(c, shot(t, "base"), "polyethylene base", (420, 40), float(ease(t, 4.3, 4.9) * (1 - ease(t, 5.6, 6.2))), 38)
        c.set_source_rgba(*flat.rgb(flat.SURFACE), 0.24 * float(ease(t, 9.0, 10.2)))
        c.paint()
        q = [float(ease(t, 9.6 + 0.35 * k, 10.2 + 0.35 * k)) for k in range(6)]
        tag(c, shot(t, "cathode"), "common cathode", (0, 170), q[0], 36)
        tag(c, shot(t, "cage"), "field cage", (-210, 200), q[1], 36, "2 × 50 cm drift", 0.5)
        tag(c, shot(t, "gem"), "triple GEMs", (0, -190), q[2], 36, "50 × 80 cm²")
        tag(c, shot(t, "gem2"), "triple GEMs", (0, -190), q[2], 36, "50 × 80 cm²")
        tag(c, shot(t, "camera"), "3 + 3 cameras", (-30, -300), q[3], 36, "ORCA Quest", 0.5)
        tag(c, shot(t, "pmt"), "8 + 8 PMTs", (-40, 190), q[4], 36, None, 0.5)
        note(c, "illustration")
    return shot.length, draw


# ---------------------------------------------------------------- the wind
def wind():
    """Three shots of the film, one after the other: the halo, the Sun through it, the wind from Cygnus."""
    shots = [(Shot(n, FILM), a, b) for n, a, b in (("galaxy", 18.6, 24.6), ("sun", 10.2, 16.4), ("swan", 14.0, 22.0))]
    fade, starts, t0 = 0.7, [], 0.0
    for _, a, b in shots:
        starts.append(t0)
        t0 += b - a - fade
    length = t0 + fade

    def galaxy(c, s, t, q):
        text(c, 72, 84, "The Milky Way in its dark matter halo", 44, INK, 0, q, "bold", 0.6)
        p = s(t, "sun")
        u = q * float(ease(t, 20.0, 20.8))
        halo(c, *p, 30, flat.SUN, u)
        tag(c, p, "Sun", (150, 90), u, 38)

    def sun(c, s, t, q):
        text(c, 72, 84, "The Sun moves through it at about 230 km/s", 44, INK, 0, q, "bold", 0.6)
        p, d = s(t, "sun"), s(t, "ahead") - s(t, "behind")
        d = d / np.linalg.norm(d)
        a = p + d * 330
        arrow(c, a, a + d * 210, flat.SUN, 7, q, 32)
        text(c, *(a + d * 105 + [0, 62]), "Sun", 38, INK, 0.5, q, "bold", 0.6)
        a = p - d * 330
        u = q * float(ease(t, 12.0, 12.8))
        arrow(c, a, a - d * 210, "#9fb0ff", 7, u, 32)
        text(c, *(a - d * 105 + [0, 62]), "dark matter wind", 38, INK, 0.5, u, "bold", 0.6)

    def swan(c, s, t, q):
        text(c, 72, 84, "On Earth the wind comes from Cygnus", 44, INK, 0, q, "bold", 0.6)
        text(c, *(s(t, "swan") + [230, -178]), "Cygnus", 42, INK, 0, q * float(ease(t, 17.0, 17.8)), "bold", 0.6)

    def draw(c, t):
        for (s, a, b), at, words in zip(shots, starts, (galaxy, sun, swan)):
            here = t - at + a
            if a - 1e-6 <= here <= b + 1e-6 or (words is swan and here > b):
                into = 1.0 if words is galaxy else float(np.clip((here - a) / fade, 0, 1))
                s.paint(c, here, into)
                if WORDS:
                    out = 1.0 if words is swan else 1 - float(ease(here, b - 0.9, b - 0.5))
                    words(c, s, here, float(ease(here, a + 0.7, a + 1.3)) * out)
        if WORDS:
            note(c, "illustration")
    return length, draw


CLIPS = dict(wind=wind, tpc=tpc, gem=gem, cygno04=cygno04)

if __name__ == "__main__":
    args = sys.argv[1:]
    at = [float(a) for a in args[args.index("--at") + 1:] if not a.startswith("-")] if "--at" in args else None
    WORDS = "--clean" not in args
    names = [a for a in (args[:args.index("--at")] if at else args) if not a.startswith("-")] or list(CLIPS)
    folder = OUT if WORDS else OUT / "no-labels"
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        seconds, flat.DRAW = CLIPS[name]()
        frames = int(seconds * flat.FPS)
        with get_context("fork").Pool(8) as pool:
            if at:
                pool.starmap(flat.still, [(t, str(BUILD / f"{name}_{t:04.1f}.png")) for t in at])
                continue
            with flat.encoder(folder / f"{name}-1080p.mp4") as enc:
                for data in pool.imap(flat.raw, range(frames), 4):
                    enc.stdin.write(data)
                enc.stdin.close()
            pool.apply(flat.still, ((frames - 1) / flat.FPS, str(folder / f"{name}.png")))
        flat.smaller(folder, name)
        print(name, f"{seconds:.1f} s", f"{(folder / f'{name}-1080p.mp4').stat().st_size / 1e6:.1f} MB", flush=True)

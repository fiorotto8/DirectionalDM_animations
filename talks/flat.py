"""The drawn clips: python3 flat.py [clip ...] [--at t t ...]

A clip is a function that prepares its data once and returns (seconds, draw(c, t)); c is a cairo context on a
1920 x 1080 page. Everything on screen comes from the simulations in sim.py.
"""
import subprocess
import sys
from multiprocessing import get_context
from pathlib import Path

import cairo
import gi
import numpy as np

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

import sim  # noqa: E402

FPS, W, H = 30, 1920, 1080
OUT = Path(__file__).parent.parent / "media" / "talks"
SURFACE, INK, SOFT, NOTE, FAINT = "#070b14", "#eef2fa", "#a3aec4", "#8d98ae", "#5d6880"
DARK, NUCLEAR, ELECTRON, SUN = "#7d86f2", "#e09a2b", "#22b4ca", "#ffb13d"
FONT = "Ubuntu Sans"
CREDIT = "Davide Fiorina · CC BY 4.0 · github.com/fiorotto8/DirectionalDM_animations"


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def ease(t, a, b):
    x = np.clip((t - a) / (b - a), 0, 1)
    return x * x * x * (x * (6 * x - 15) + 10)


# ---------------------------------------------------------------- drawing
def text(c, x, y, s, size=34, color=INK, align=0.0, alpha=1.0, weight="normal", edge=0.0):
    """Pango markup, centred on y; align 0 left, 0.5 centre, 1 right; edge darkens what is behind."""
    if alpha <= 0:
        return
    lay = PangoCairo.create_layout(c)
    lay.set_font_description(Pango.FontDescription(f"{FONT} {weight} {size * 0.75}"))
    PangoCairo.context_set_resolution(lay.get_context(), 96)
    lay.set_alignment(Pango.Alignment.CENTER if align == 0.5 else Pango.Alignment.LEFT)
    lay.set_markup(s)
    w, h = lay.get_pixel_size()
    if edge:
        c.move_to(x - align * w, y - h / 2)
        PangoCairo.layout_path(c, lay)
        c.set_source_rgba(*rgb(SURFACE), edge * alpha)
        c.set_line_width(size * 0.22)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.stroke()
    c.set_source_rgba(*rgb(color), alpha)
    c.move_to(x - align * w, y - h / 2)
    PangoCairo.show_layout(c, lay)


def line(c, pts, color=INK, width=2.0, alpha=1.0, dash=None):
    c.set_source_rgba(*rgb(color), alpha)
    c.set_line_width(width)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_dash(dash or [])
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.stroke()
    c.set_dash([])


def arrow(c, a, b, color=INK, width=4.0, alpha=1.0, head=16):
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([-d[1], d[0]])
    line(c, (a, b - d * head * 0.8), color, width, alpha)
    c.move_to(*b)
    c.line_to(*(b - d * head + n * head * 0.5))
    c.line_to(*(b - d * head - n * head * 0.5))
    c.close_path()
    c.fill()


def dots(c, xy, r, color, alpha=1.0):
    """Many small discs; r and alpha are numbers or one value per point."""
    col = rgb(color)
    for (x, y), r_, a in zip(xy, np.broadcast_to(r, len(xy)), np.broadcast_to(alpha, len(xy))):
        if a > 0.01 and r_ > 0.05:
            c.set_source_rgba(*col, a)
            c.arc(x, y, r_, 0, 2 * np.pi)
            c.fill()


def halo(c, x, y, r, color, alpha=1.0):
    if alpha <= 0.003:
        return
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    for s, a in ((0, 1), (0.25, 0.45), (0.6, 0.10), (1, 0)):
        g.add_color_stop_rgba(s, *rgb(color), a * alpha)
    c.set_operator(cairo.OPERATOR_ADD)
    c.set_source(g)
    c.arc(x, y, r, 0, 2 * np.pi)
    c.fill()
    c.set_operator(cairo.OPERATOR_OVER)


def picture(c, img, x, y, w, h, alpha=1.0):
    """An (rows, columns, 3) image in 0..1, fitted to a rectangle."""
    rows, cols = img.shape[:2]
    px = np.full((rows, cols, 4), 255, np.uint8)
    px[..., 2::-1] = np.clip(img, 0, 1) * 255 + 0.5
    s = cairo.ImageSurface.create_for_data(bytearray(px.tobytes()), cairo.FORMAT_ARGB32, cols, rows, cols * 4)
    c.save()
    c.translate(x, y)
    c.scale(w / cols, h / rows)
    c.set_source_surface(s)
    c.get_source().set_filter(cairo.FILTER_BILINEAR)
    c.get_source().set_extend(cairo.EXTEND_PAD)
    c.rectangle(0, 0, cols, rows)
    c.clip()
    c.paint_with_alpha(alpha)
    c.restore()


def simulated(c):
    text(c, W - 48, H - 26, "simulation", 24, NOTE, 1.0)


# ---------------------------------------------------------------- the sky
def ramp(v, stops):
    v = np.clip(v, 0, 1)
    at = [s for s, _ in stops]
    return np.stack([np.interp(v, at, [rgb(h)[i] for _, h in stops]) for i in range(3)], -1)


NIGHT = ((0.0, "#0b1122"), (0.25, "#232c66"), (0.6, "#5f69dc"), (1.0, "#e6e9ff"))


class Sky:
    """A Mollweide map of the sky in galactic coordinates; what is 4 times denser than isotropy is brightest."""

    def __init__(self, cx, cy, h, rows=220):
        self.cx, self.cy, self.h = cx, cy, h
        self.grid, _ = sim.map_grid(rows)
        y, x = np.mgrid[0:rows, 0:2 * rows]
        edge = 1 - ((x + 0.5) / rows - 1) ** 2 - ((y + 0.5) / rows * 2 - 1) ** 2
        self.mask = np.clip(edge * rows / 4, 0, 1)

    def at(self, v):
        x, y = sim.mollweide(*sim.lonlat(np.asarray(v, float)))
        return np.stack([self.cx + x * self.h / 2, self.cy - y * self.h / 2], -1)

    def fill(self, c, colour):
        self.outline(c)
        c.save()
        c.clip()
        picture(c, colour, self.cx - self.h, self.cy - self.h / 2, 2 * self.h, self.h)
        c.restore()
        lat = np.radians(np.linspace(-90, 90, 61))
        for lon in range(-120, 121, 60):
            x, y = sim.mollweide(np.full(61, np.radians(lon + 1e-6)), lat)
            line(c, np.stack([self.cx + x * self.h / 2, self.cy - y * self.h / 2], -1), INK, 1.2, 0.13)
        lon = np.radians(np.linspace(-179.99, 179.99, 91))
        for la in (-60, -30, 0, 30, 60):
            x, y = sim.mollweide(lon, np.full(91, np.radians(la)))
            line(c, np.stack([self.cx + x * self.h / 2, self.cy - y * self.h / 2], -1), INK, 1.2, 0.13 + 0.12 * (la == 0))
        self.outline(c)
        c.set_source_rgba(*rgb(SOFT), 0.7)
        c.set_line_width(2)
        c.stroke()

    def outline(self, c):
        c.save()
        c.translate(self.cx, self.cy)
        c.scale(self.h, self.h / 2)
        c.arc(0, 0, 1, 0, 2 * np.pi)
        c.restore()

    def cygnus(self, c, size):
        x, y = self.at(sim.CYGNUS)
        r = 15 * size / 30
        c.set_source_rgb(1, 1, 1)
        for k in range(8):
            q = r if k % 2 == 0 else r * 0.28
            c.line_to(x + q * np.sin(k * np.pi / 4), y - q * np.cos(k * np.pi / 4))
        c.close_path()
        c.fill_preserve()
        c.set_source_rgba(*rgb(SURFACE), 0.8)
        c.set_line_width(1.5)
        c.stroke()
        text(c, x, y - r - size * 0.85, "Cygnus", size, INK, 0.5, 1.0, "bold", 0.55)


def grow(t, a, b, n):
    """How many events have been seen: one by one at first, then faster and faster."""
    x = np.clip((t - a) / (b - a), 0, 1)
    return np.minimum(n, (np.exp(x * np.log(n / 4 + 1)) - 1) * 4)


def sky():
    """Dark matter and an isotropic background with the same energies: only the directions differ."""
    n, t0, t1 = 1500, 0.8, 9.0
    d, e = sim.wimp_recoils(2 * n)
    dirs = [-d[:n], sim.isotropic(n)]
    energy = [e[:n], e[n:]]
    steps = np.unique(np.geomspace(4, n, 70).astype(int))
    maps, stacks = [Sky(500, 345, 420), Sky(1420, 345, 420)], []
    for m, v in zip(maps, dirs):
        stacks.append(sim.density(m.grid, v, 14, steps) / steps[:, None, None])
    born = np.interp(np.arange(n), grow(np.linspace(t0, t1, 4000), t0, t1, n), np.linspace(t0, t1, 4000))
    bins = np.linspace(3, 30, 19)
    top = max(np.histogram(q, bins)[0].max() for q in energy) * 1.06

    def draw(c, t):
        k = int((born <= t).sum())
        for m, v, stack, q, name, col in zip(maps, dirs, stacks, energy, ("Dark matter", "Isotropic background"), (DARK, "#8b96ad")):
            text(c, m.cx, 72, name, 46, INK, 0.5, weight="bold")
            i = np.interp(k, steps, np.arange(len(steps)))
            i0 = int(i)
            now = stack[i0] * (1 - i + i0) + stack[min(i0 + 1, len(steps) - 1)] * (i - i0)
            m.fill(c, ramp(now / 4 * k / (k + 45), NIGHT))
            age = t - born[:k]
            xy = m.at(v[:k])
            late = 1 / (1 + (np.arange(k) / 150))
            dots(c, xy, 2.6 + 3 * late * np.exp(-age / 0.5), INK, 0.18 + 0.75 * np.exp(-age / 0.6))
            for (x, y), a, l_ in zip(xy[-40:], age[-40:], late[-40:]):
                halo(c, x, y, 42, col, 0.8 * l_ * np.exp(-a / 0.35))
            m.cygnus(c, 30)
            text(c, m.cx, 598, "where each recoil points back to", 28, SOFT, 0.5)
            x0, y0, w, h = m.cx - 330, 942, 660, 256
            counts = np.histogram(q[:k], bins)[0] / top * h
            bw = w / (len(bins) - 1)
            c.set_source_rgba(*rgb(col), 1)
            for j, b in enumerate(counts):
                if b > 0.3:
                    r = min(4, b / 2)
                    c.new_sub_path()
                    c.arc(x0 + j * bw + 1 + r, y0 - b + r, r, np.pi, 1.5 * np.pi)
                    c.arc(x0 + (j + 1) * bw - 1 - r, y0 - b + r, r, 1.5 * np.pi, 2 * np.pi)
                    c.line_to(x0 + (j + 1) * bw - 1, y0)
                    c.line_to(x0 + j * bw + 1, y0)
                    c.close_path()
                    c.fill()
            line(c, ((x0, y0), (x0 + w, y0)), SOFT, 2)
            for v_ in (5, 10, 15, 20, 25, 30):
                text(c, x0 + (v_ - 3) / 27 * w, y0 + 26, str(v_), 26, SOFT, 0.5)
            text(c, m.cx, y0 + 66, "recoil energy (keV)", 28, SOFT, 0.5)
        q = float(ease(t, 9.0, 9.8))
        text(c, 960, 790, "same\nenergies", 38, INK, 0.5, q, "bold")
        simulated(c)
    return 12.0, draw


def headtail():
    """Losing the head-tail turns one spot into two."""
    n, t0, t1 = 1200, 0.3, 3.8
    d = -sim.wimp_recoils(n)[0]
    m = Sky(1262, 520, 610, 300)
    rng = np.random.default_rng(4)
    turn = rng.random(n) < 0.5
    when = 5.2 + 2.4 * rng.random(n) ** 0.8
    steps = np.unique(np.geomspace(4, n, 50).astype(int))
    stack = sim.density(m.grid, d, 14, steps) / steps[:, None, None]
    cuts = np.linspace(5.2, 7.6, 25)
    gone = np.stack([sim.density(m.grid, np.where((turn & (when <= q))[:, None], -d, d), 14) for q in cuts])
    born = np.interp(np.arange(n), grow(np.linspace(t0, t1, 4000), t0, t1, n), np.linspace(t0, t1, 4000))
    s = np.linspace(0, 1, 260)
    track = np.stack([200 + 330 * s + rng.normal(size=260) * 13, 630 - 190 * s - 24 * s ** 2 + rng.normal(size=260) * 13], -1)

    def draw(c, t):
        k = int((born <= t).sum())
        q = float(ease(t, 4.6, 5.6))
        if t < cuts[0]:
            i = np.interp(k, steps, np.arange(len(steps)))
            i0 = int(i)
            now = (stack[i0] * (1 - i + i0) + stack[min(i0 + 1, len(steps) - 1)] * (i - i0)) * k / (k + 45)
        else:
            i = np.interp(t, cuts, np.arange(len(cuts)))
            i0 = int(i)
            now = (gone[i0] * (1 - i + i0) + gone[min(i0 + 1, len(cuts) - 1)] * (i - i0)) * n / (n + 45)
        m.fill(c, ramp(now / 3.2, NIGHT))
        v = np.where((turn & (when <= t))[:, None], -d, d)[:k]
        new = np.where(turn & (when <= t), when, born)[:k]
        age = t - new
        dots(c, m.at(v), 2.8 + 2.5 * np.exp(-age / 0.4) * (turn[:k] | (t < 2)), INK, 0.20 + 0.65 * np.exp(-age / 0.45))
        m.cygnus(c, 36)
        text(c, m.cx, 872, "where each recoil points back to", 30, SOFT, 0.5)
        # the track: brighter where the recoil starts, until we cannot tell
        bright = (0.95 - 0.75 * s) * (1 - q) + 0.55 * q
        dots(c, track, 7, NUCLEAR, 0.75 * bright)
        for (x, y), b in zip(track[::6], bright[::6]):
            halo(c, x, y, 46, NUCLEAR, 0.20 * b)
        a, b = np.array([168.0, 530.0]), np.array([500.0, 336.0])
        arrow(c, a, b, INK, 5, 1.0, 26)
        if q > 0:
            arrow(c, (a + b) / 2, a, INK, 5, q, 26)
        for alpha, title, sub in ((max(0, 1 - 2 * q), "Head–tail known", "one spot, on Cygnus"), (max(0, 2 * q - 1), "Head–tail unknown", "two spots, still not isotropic")):
            text(c, 365, 180, title, 46, INK, 0.5, alpha, "bold")
            text(c, 365, 244, sub, 32, SOFT, 0.5, alpha)
        simulated(c)
    return 10.5, draw


def neutrinos():
    """One year: the wind stays on Cygnus while the Sun goes around. Ends where it starts, so it can loop."""
    length = 14.0
    m = Sky(960, 560, 830, 360)
    cos = np.linspace(-1, 1, 181)

    def profile(x, width):
        """Density on the sphere, over isotropy, against the angle from the source, for one angular smearing."""
        v = sim.tilt(np.tile([0.0, 0, 1], (len(x), 1)), x, np.random.default_rng(1))
        g = np.stack([np.sqrt(1 - cos ** 2), 0 * cos, cos], -1)[None]
        return sim.density(g, v, width)[0]
    back = -sim.wimp_recoils(6000)[0] @ sim.CYGNUS
    wimp, nu = profile(back, 30), profile(sim.neutrino_cosines(6000), 30)
    blue = np.interp(m.grid @ sim.CYGNUS, cos, wimp / wimp.max())
    year = np.arange(0, 366)
    path = m.at(sim.sun_direction(year))
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    start = np.cumsum([0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30])

    def draw(c, t):
        day = 365 * (t / length)
        sun = sim.sun_direction(day)
        gold = np.interp(m.grid @ sun, cos, nu / nu.max())
        base = np.array(rgb("#0b1122"))
        img = base + np.array(rgb("#7580ff"))[None, None] * (blue ** 1.3 * 0.90)[..., None] + np.array(rgb("#ff9a2e"))[None, None] * (gold ** 1.3 * 0.80)[..., None]
        m.fill(c, img / (1 + 0.35 * np.clip(img.max(-1, keepdims=True) - 1, 0, None)))
        # the ecliptic, with a jump where it leaves one side of the map and enters the other
        cut = np.flatnonzero(np.linalg.norm(np.diff(path, axis=0), axis=1) > 200)
        for a, b in zip([0, *(cut + 1)], [*(cut + 1), len(path)]):
            if b - a > 1:
                line(c, path[a:b], SUN, 2, 0.55, [2, 9])
        w = float(np.arccos(sun @ sim.CYGNUS))
        x, y = m.at(sun)
        halo(c, x, y, 70, SUN, 0.9)
        dots(c, [(x, y)], 13, "#fff1cf")
        m.cygnus(c, 36)
        side = 1 if x < 1500 else -1
        text(c, x + side * 34, y + 40, "Sun", 36, INK, 0.0 if side > 0 else 1.0, 1.0, "bold", 0.45)
        k = int(np.searchsorted(start, day % 365, "right")) - 1
        text(c, 960, 66, months[k], 52, INK, 0.5, weight="bold")
        for q, name in enumerate(months):
            text(c, 960 + (q - 5.5) * 62, 114, name[0], 26, INK if q == k else FAINT, 0.5)
        text(c, 70, 72, "Dark matter wind", 38, INK, weight="bold")
        halo(c, 48, 73, 26, "#7580ff", 1.0)
        dots(c, [(48, 73)], 9, "#8d96ff")
        text(c, 70, 122, "Solar neutrinos (<sup>8</sup>B)", 38, INK, weight="bold")
        halo(c, 48, 123, 26, SUN, 1.0)
        dots(c, [(48, 123)], 9, SUN)
        text(c, W - 60, 72, f"{np.degrees(w):.0f}°", 64, INK, 1.0, weight="bold")
        text(c, W - 60, 124, "Sun to Cygnus", 28, SOFT, 1.0)
        text(c, 960, 1016, "where the recoils point back to, with 30° angular resolution", 28, SOFT, 0.5)
        simulated(c)
    return length, draw


# ---------------------------------------------------------------- the camera
def film(counts, top=60.0):
    """Counts to grey, compressing the bright end as the eye would."""
    v = np.arcsinh(np.clip(counts + 0.8, 0, None) / 2.2) / np.arcsinh(top / 2.2)
    return ramp(v, ((0.0, "#05070c"), (0.28, "#394150"), (0.6, "#aeb3b8"), (1.0, "#fff8ea")))


def developing(parts, shape, corner, z, rng):
    """The picture of a track as it grows: a stack of 31 images."""
    xyz = sim.electrons(parts, rng)
    chunks = np.array_split(np.arange(len(xyz)), 30)
    img = np.stack([sim.picture(xyz[q], shape, rng, z, corner, noise=0) for q in chunks])
    return np.concatenate([np.zeros((1, *shape)), np.cumsum(img, 0)]), xyz


def frame_of(stack, p):
    i = p * (len(stack) - 1)
    return stack[int(i)] * (1 - i % 1) + stack[min(int(i) + 1, len(stack) - 1)] * (i % 1)


def particles():
    """One camera picture, three particles, and where each lands in the light-density plot."""
    side, n = 9.0, 580
    rng = np.random.default_rng(11)
    kinds = (("mip", "Muon", "minimum ionising", "#97a3ba"), ("electron", "Electron recoil", "35 keV", ELECTRON), ("nuclear", "Nuclear recoil", "helium, 35 keV<sub>ee</sub>", NUCLEAR))
    e_he = 47.0                                             # quenched to about 36 keVee
    mip = sim.mip_track((-1, 1.35, 0), (10, 2.75, 1), rng)
    best = None
    for s in range(60):                                     # an electron that curls inside the frame
        r = np.random.default_rng(100 + s)
        tr = sim.electron_track(35, r, (2.3, 5.6, 0), (1, 0.5, 0.15))
        ext = np.ptp(tr[0][:, :2], axis=0)
        score = ext.min() + 0.4 * ext.max()
        if best is None or score > best[0]:
            best = (score, tr)
    helium = sim.helium_track(e_he, rng, (6.6, 5.9, 0), (0.8, 0.6, 0.1))
    corner, z = (0, 0), 25.0
    tracks = [developing(mip, (n, n), corner, z, rng), developing([best[1]], (n, n), corner, z, rng), developing([helium], (n, n), corner, z, rng)]
    noise = rng.normal(scale=0.7, size=(n, n))
    points = [sim.light_density(xyz, np.random.default_rng(3), z) for _, xyz in tracks]
    cloud = [sim.population(k, m, 7 + i) for i, (k, m) in enumerate((("mip", 420), ("electron", 520), ("nuclear", 380)))]
    X0, Y0, S = 70, 100, 880                                # picture on the page
    px, py, pw, ph = 1130, 140, 720, 730
    lo, hi = np.log10(0.0019), np.log10(0.28)
    on = (1.0, 3.0, 5.0)                                    # when each track appears
    took = (0.5, 1.4, 0.35)
    fly = 7.6

    def place(e, d):
        return np.stack([px + np.asarray(e) / 105 * pw, py + ph - (np.log10(d) - lo) / (hi - lo) * ph], -1)

    def screen(x, y):
        return X0 + x / side * S, Y0 + S - y / side * S
    spots = [screen(5.2, 2.14), screen(*tracks[1][1][:, :2].mean(0)), screen(6.62, 5.92)]
    tags = [screen(5.0, 3.55), screen(best[1][0][:, 0].min() - 0.1, best[1][0][:, 1].max() + 1.05), screen(6.2, 7.3)]

    def draw(c, t):
        img = noise.copy()
        for (stack, _), a, b in zip(tracks, on, took):
            img += frame_of(stack, float(np.clip((t - a) / b, 0, 1)))
        picture(c, film(img)[::-1], X0, Y0, S, S)
        c.rectangle(X0, Y0, S, S)
        c.set_source_rgba(*rgb(SOFT), 0.6)
        c.set_line_width(2)
        c.stroke()
        text(c, X0, 56, "Camera picture", 38, INK, weight="bold")
        line(c, (screen(7.6, 0.45), screen(8.6, 0.45)), INK, 5)
        text(c, screen(8.1, 0)[0], screen(0, 0.78)[1], "1 cm", 28, INK, 0.5)
        for (_, name, sub, col), a, (x, y) in zip(kinds, on, tags):
            q = float(ease(t, a + 0.3, a + 0.9))
            dots(c, [(x + 10, y)], 9, col, q)
            text(c, x + 30, y, name, 34, INK, 0, q, "bold")
            text(c, x + 30, y + 38, sub, 27, SOFT, 0, q)
        # the plot
        q = float(ease(t, fly - 1.2, fly - 0.4))
        if q > 0:
            text(c, px, 56, "Light density against energy", 38, INK, 0, q, "bold")
            line(c, ((px, py), (px, py + ph), (px + pw, py + ph)), SOFT, 2, q)
            for v in (0, 20, 40, 60, 80, 100):
                x = px + v / 105 * pw
                text(c, x, py + ph + 28, str(v), 26, SOFT, 0.5, q)
                if v:
                    line(c, ((x, py), (x, py + ph)), SOFT, 1, 0.12 * q)
            text(c, px + pw / 2, py + ph + 72, "energy (keV<sub>ee</sub>)", 30, SOFT, 0.5, q)
            c.save()
            c.translate(px - 34, py + ph / 2)
            c.rotate(-np.pi / 2)
            text(c, 0, 0, "light per pixel (log scale)", 30, SOFT, 0.5, q)
            c.restore()
            born = [fly + 2.6 + 3.4 * np.linspace(0, 1, len(p)) ** 0.6 for p in cloud]
            for (kind, name, sub, col), p, b, one, spot, label in zip(kinds, cloud, born, points, spots, ((80, 0.0024, "Muons"), (76, 0.036, "Electron recoils"), (30, 0.17, "Nuclear recoils"))):
                dots(c, place(p[:, 0], p[:, 1]), 5, col, 0.75 * np.clip((t - b) / 0.15, 0, 1))
                i = [k[0] for k in kinds].index(kind)
                f = float(ease(t, fly + 0.35 * i, fly + 0.35 * i + 1.3))
                if f > 0:
                    a, e = np.array(spot), place(*one)
                    at = a + (e - a) * f - [0, 90 * np.sin(np.pi * f)]
                    halo(c, *at, 60, col, 0.9)
                    dots(c, [at], 13, INK)
                    dots(c, [at], 10, col)
                u = float(ease(t, fly + 3.6, fly + 4.6))
                x, y = place(*label[:2])
                text(c, x, y, label[2], 34, INK, 0.5, u, "bold")
        simulated(c)
    return 16.0, draw


# ---------------------------------------------------------------- the third coordinate
def depth():
    """Two tracks, one picture; the time profile tells them apart."""
    rng = np.random.default_rng(3)
    n, length = 640, 4.0
    s = np.sort(rng.random(n))
    line_xy = np.stack([(s - 0.5) * length * 0.95, (s - 0.5) * length * 0.42 + 0.10 * np.sin(5 * s)], -1)
    cases = []
    for tiltz in (0.0, 3.0):
        z = -6.6 + tiltz * (s - 0.5)                           # distance to the GEM plane at 0, in cm
        xyz = np.concatenate([line_xy, z[:, None]], 1)
        cases.append((xyz, rng.normal(size=(n, 3)) * 0.018 * np.sqrt(6.6), tiltz))
    v, t0 = 1.35, 1.6                                          # cm per second of film
    shape, crop = (250, 390), (-3.02, -1.94)
    rows = []
    for xyz, blur, tiltz in cases:
        arrive = t0 - (xyz[:, 2] + blur[:, 2]) / v
        order = np.argsort(arrive)
        many = np.repeat(np.concatenate([xyz[:, :2], 0 * xyz[:, :1]], 1)[order], 7, 0)
        r = np.random.default_rng(9)
        chunks = np.array_split(np.arange(len(many)), 40)
        stack = np.cumsum(np.concatenate([np.zeros((1, *shape)), np.stack([sim.picture(many[q], shape, r, 25, crop, noise=0) for q in chunks])]), 0)
        when = np.concatenate([[arrive.min() - 0.01], [arrive[order[q[-1] // 7]] for q in chunks]])
        ts = np.linspace(4.4, 9.4, 600)
        wave = np.exp(-(ts[:, None] - arrive[None]) ** 2 / (2 * 0.075 ** 2)).sum(1)
        lo, hi = np.quantile(arrive, [0.02, 0.98])
        rows.append((xyz, blur, arrive, stack, when, ts, wave, lo - 0.08, hi + 0.08))
    peak = rows[0][6].max()
    noise = rng.normal(scale=0.7, size=shape)
    sc = 46.0                                                  # pixels per cm in the volume

    def spot(x, y, z, cy):
        return np.stack([645 + z * sc + 0.42 * sc * np.asarray(x), cy - np.asarray(y) * sc * 1.15 - 0.30 * sc * np.asarray(x)], -1)

    def draw(c, t):
        for x, name, sub in ((400, "In the gas", "electrons drift to the GEMs"), (1040, "Camera", "x, y and energy"), (1590, "PMT", "arrival times")):
            text(c, x, 46, name, 42, INK, 0.5, weight="bold")
            text(c, x, 92, sub, 28, SOFT, 0.5)
        for (xyz, blur, arrive, stack, when, ts, wave, lo, hi), cy, name in zip(rows, (360, 822), ("Track parallel to the GEMs", "Tilted track")):
            # the volume: cathode on the left, GEMs on the right
            X, Y, Z = 2.6, 2.7, -11.0
            def ring(z):
                return spot(np.array([-X, X, X, -X, -X]), np.array([-Y, -Y, Y, Y, -Y]) * 0.86, z, cy)
            for z in np.linspace(Z, 0, 9)[1:-1]:
                line(c, ring(z), "#b5714a", 2, 0.30)
            for i in range(4):
                line(c, (ring(Z)[i], ring(0)[i]), SOFT, 1.5, 0.35)
            for z, col, a in ((Z, SOFT, 0.13), (0.0, "#d98c57", 0.30)):
                c.move_to(*ring(z)[0])
                for p in ring(z)[1:]:
                    c.line_to(*p)
                c.set_source_rgba(*rgb(col), a)
                c.fill_preserve()
                c.set_source_rgba(*rgb(col), 0.9)
                c.set_line_width(2.5)
                c.stroke()
            text(c, spot(0, 0, Z, cy)[0] - 22, cy + 188, "cathode", 26, SOFT, 0.5)
            text(c, spot(0, 0, 0, cy)[0] + 10, cy + 188, "GEMs", 26, SOFT, 0.5)
            grown = float(ease(t, 0.3, 1.1)) * 1.02
            born = np.linspace(0, 1, n) <= grown
            zt = np.minimum(xyz[:, 2] + v * max(t - t0, 0), 0)
            spread = np.sqrt(np.clip(t - t0, 0, None) / 4.9)
            alive = born & (t < arrive)
            dots(c, spot(*xyz.T, cy)[::5], 2.4, ELECTRON, 0.42 * float(ease(t, t0 + 0.2, t0 + 1.2)))      # where it was
            pos = spot(xyz[:, 0] + blur[:, 0] * spread * 1.6, xyz[:, 1] + blur[:, 1] * spread * 1.6, np.minimum(zt + blur[:, 2] * spread, 0), cy)
            dots(c, pos[alive], 3.2, ELECTRON, 0.9)
            fresh = np.exp(-(t - arrive) / 0.16) * (t >= arrive)
            at = spot(xyz[:, 0], xyz[:, 1], 0, cy)
            for i in np.flatnonzero(fresh > 0.05)[::4]:
                halo(c, *at[i], 34, "#ff8f3a", 0.55 * fresh[i])
            if 1.2 < t < 4.9:
                a = float(ease(t, 1.2, 1.7) * (1 - ease(t, 4.3, 4.9)))
                arrow(c, (615, cy - 206), (700, cy - 206), SOFT, 3, a, 14)
                text(c, 602, cy - 206, "drift", 26, SOFT, 1.0, a)
            # the camera
            i = np.interp(t, when, np.arange(len(when)))
            img = noise + stack[int(i)] * (1 - i % 1) + stack[min(int(i) + 1, len(stack) - 1)] * (i % 1)
            w, h = 468, 300
            picture(c, film(img, 45)[::-1], 1040 - w / 2, cy - h / 2, w, h)
            c.rectangle(1040 - w / 2, cy - h / 2, w, h)
            c.set_source_rgba(*rgb(SOFT), 0.6)
            c.set_line_width(2)
            c.stroke()
            # the photomultiplier
            x0, w, base, top = 1360, 470, cy + 118, 250
            line(c, ((x0, base), (x0 + w, base)), SOFT, 2, 0.8)
            text(c, x0 + w, base + 26, "time", 26, SOFT, 1.0)
            k = ts <= t
            if k.sum() > 2:
                line(c, np.stack([x0 + (ts[k] - ts[0]) / np.ptp(ts) * w, base - wave[k] / peak * top], -1), "#ff9d4d", 4)
            q = float(ease(t, 9.2, 9.9))
            if q > 0:
                a, b = (x0 + (u - ts[0]) / np.ptp(ts) * w for u in (lo, hi))
                y = base + 24
                line(c, ((a, y), (b, y)), INK, 4, q)
                for u in (a, b):
                    line(c, ((u, y - 9), (u, y + 9)), INK, 4, q)
                text(c, (a + b) / 2, y + 30, "Δt", 32, INK, 0.5, q, "bold")
            text(c, 95, cy - 214, name, 32, INK, weight="bold")
        q = float(ease(t, 10.2, 11.0))
        text(c, 1040, 1036, "same picture", 38, INK, 0.5, q, "bold")
        text(c, 1590, 1040, "Δz = v<sub>drift</sub> × Δt", 38, INK, 0.5, q, "bold")
        text(c, 365, 1010, "simulation, not to scale", 24, NOTE, 0.5)
    return 13.5, draw


CLIPS = dict(sky=sky, headtail=headtail, neutrinos=neutrinos, particles=particles, depth=depth)


# ---------------------------------------------------------------- output
def page(draw, t):
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(s)
    c.set_source_rgb(*rgb(SURFACE))
    c.paint()
    draw(c, t)
    text(c, 48, H - 26, CREDIT, 22, INK, alpha=0.7, edge=1.0)
    s.flush()
    return s


def raw(f):
    return bytes(page(DRAW, f / FPS).get_data())


def still(t, path):
    page(DRAW, t).write_to_png(path)


TAGS = ["-metadata", "artist=Davide Fiorina", "-metadata", "copyright=Davide Fiorina, CC BY 4.0", "-metadata", "comment=https://github.com/fiorotto8/DirectionalDM_animations"]


def encoder(path):
    """H.264 that PowerPoint, Keynote and Google Slides all play."""
    return subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-tune", "animation", "-threads", "8",
                             *TAGS, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)


# without the grain a GIF is much lighter
GIF = ("fps=10,scale=400:-2:flags=lanczos,hqdn3d=4:3:12:12,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
       "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle")


def smaller(folder, name):
    """The 720p and 480p copies of a clip, and the GIF of the front page, which rests on its last picture."""
    ff = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i"]
    for rows, crf in ((720, 19), (480, 22)):
        subprocess.run([*ff, str(folder / f"{name}-1080p.mp4"), "-vf", f"scale=-2:{rows}:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(folder / f"{name}-{rows}p.mp4")], check=True)
    subprocess.run([*ff, str(folder / f"{name}-1080p.mp4"), "-filter_complex", GIF, "-final_delay", "250", str(folder / f"{name}.gif")], check=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    at = [float(a) for a in args[args.index("--at") + 1:]] if "--at" in args else None
    names = [a for a in (args[:args.index("--at")] if at else args)] or list(CLIPS)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        seconds, DRAW = CLIPS[name]()
        if at:
            (Path(__file__).parent / "build").mkdir(exist_ok=True)
            for t in at:
                page(DRAW, t).write_to_png(str(Path(__file__).parent / "build" / f"{name}_{t:04.1f}.png"))
            continue
        frames = round(seconds * FPS)
        with get_context("fork").Pool(8) as pool, encoder(OUT / f"{name}-1080p.mp4") as enc:
            for data in pool.imap(raw, range(frames), 4):
                enc.stdin.write(data)
            enc.stdin.close()
            # drawn by a worker: once Pango has run here, the workers of the next clip would freeze
            pool.apply(still, (9.4 if name == "neutrinos" else (frames - 1) / FPS, str(OUT / f"{name}.png")))
        smaller(OUT, name)
        print(name, f"{seconds:.1f} s", f"{(OUT / f'{name}-1080p.mp4').stat().st_size / 1e6:.1f} MB", flush=True)

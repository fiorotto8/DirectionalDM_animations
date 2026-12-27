"""The 3D clips: blender -b -P scenes.py -- clip [--at t t ...] [--scale 50] [--track]

A clip is a function that builds a scene and returns (seconds, update(t), anchors(t)). The anchors are points of the
scene that need a label: where they fall on the page is saved in build/<clip>.json, and labels.py writes the words.
--track saves the anchors without rendering, which is all the film's own shots need.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "film")]
import script  # noqa: E402
from kit import *  # noqa: F403,E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
import detector  # noqa: E402

BUILD = HERE / "build"
AMBER = (1.0, 0.45, 0.12)


def soft(name, strength=1.0):
    """Points of light without an edge."""
    def build(n):
        col, alpha = (n("Attribute", attribute_name="col", out=o) for o in ("Color", "Alpha"))
        fall = n.math("POWER", n("MapRange", n.disc(), 0.0, 1.0, 1.0, 0.0), 2.5)
        return n("AddShader", n("BsdfTransparent"), n("Emission", col, n.math("MULTIPLY", n.math("MULTIPLY", alpha, fall), strength)))
    return material(name, build)


def dim_room(low=(0.010, 0.012, 0.018), high=(0.004, 0.006, 0.014)):
    world(lambda n: n("Background", n.ramp(n.math("MULTIPLY_ADD", n("SeparateXYZ", n("NewGeometry", out="Incoming"), out="Z"), -0.5, 0.5),
                                           (0.2, low), (0.9, high)), 1.0))


# ---------------------------------------------------------------- how the detector works
def tpc():
    """A struck nucleus, a trail of electrons, the drift, the light, and who sees it."""
    new_scene("CYCLES", samples=44, bloom=(1.0, 0.5, 0.55))
    dim_room()
    rng = np.random.default_rng(6)
    XC, XG, Y, Z = -3.1, 1.25, 1.30, 1.08
    hit, v = 2.2, 0.80
    # ---- the drift volume
    # a rectangle with round corners, starting halfway along the bottom
    q, r0 = np.linspace(0, TAU / 4, 9), 0.12
    turn = [(cy + r0 * np.sin(q + k * TAU / 4), cz - r0 * np.cos(q + k * TAU / 4))
            for k, (cy, cz) in enumerate(((Y - r0, r0 - Z), (Y - r0, Z - r0), (r0 - Y, Z - r0), (r0 - Y, r0 - Z)))]
    loop = np.concatenate([[[0, -Z]], *(np.stack(a, -1) for a in turn), [[0, -Z]]])
    ring = tube("Ring", np.concatenate([0 * loop[:, :1], loop], 1), 0.020, detector.copper("RingCu", 0.24), 12)
    scatter("Rings", ring, [(x, 0, 0) for x in np.linspace(XC + 0.28, XG - 0.22, 15)])
    sheet = material("Cathode", lambda n: n("MixShader", 0.55, n("BsdfTransparent"), n("BsdfPrincipled", Base_Color=(0.55, 0.60, 0.68), Metallic=1.0, Roughness=0.35)))
    box("Cathode", (0.02, 2 * Y, 2 * Z), (XC, 0, 0), sheet)

    def holes(n):
        p = n("VectorMath", n("TexCoord", out="Object"), (0, 1 / 0.085, 1 / 0.085), operation="MULTIPLY")
        cell = n("VectorMath", n("VectorMath", p, operation="FRACTION"), (0, 0.5, 0.5), operation="SUBTRACT")
        solid = n("MapRange", n("VectorMath", cell, operation="LENGTH", out="Value"), 0.26, 0.32, 0.0, 0.80)
        return n("MixShader", solid, n("BsdfTransparent"), n("BsdfPrincipled", Base_Color=detector.COPPER, Metallic=1.0, Roughness=0.36))
    gem = material("GEM", holes)
    for k in range(3):
        box("GEM", (0.012, 2 * Y, 2 * Z), (XG + 0.10 * k, 0, 0), gem)
    XL = XG + 0.20                                             # the last foil: here is the light
    frame = principled("Frame", (0.05, 0.055, 0.065), 0.4, 1.0)
    for x in (XC, XL + 0.02):
        tube("Edge", np.concatenate([0 * loop[:, :1] + x, loop * [1.03, 1.035]], 1), 0.035, frame, 12)
    for y in (-Y, Y):
        for z in (-Z, Z):
            tube("Rod", [(x, y * 0.995, z * 0.995) for x in np.linspace(XC, XL, 8)], 0.016, frame, 10)
    # ---- the eyes
    black, silver = principled("Body", (0.03, 0.032, 0.038), 0.40), principled("Silver", (0.42, 0.44, 0.48), 0.28, 1.0)
    glass = principled("Glass", (0.02, 0.012, 0.05), 0.03, Coat_Weight=1.0)
    purple = principled("Photocathode", (0.20, 0.09, 0.26), 0.08, 0.4, Coat_Weight=1.0)
    XE = 4.15
    box("Camera", (0.86, 0.66, 0.66), (XE + 0.55, 0, 0), black, 0.03)
    barrel = lathe("Barrel", [(0, 0), (0.25, 0), (0.25, 0.10), (0.27, 0.10), (0.27, 0.26), (0.235, 0.28), (0.235, 0.42), (0.20, 0.42), (0.19, 0.36), (0, 0.34)], black, 64)
    lens = sphere("Lens", 0.19, glass, (0, 0, 0.27), 48)
    lens.parent = barrel
    barrel.rotation_euler, barrel.location = (0, -math.pi / 2, 0), (XE + 0.13, 0, 0)
    pmts = [(y, z) for y in (-0.88, 0.88) for z in (-0.72, 0.72)]
    for y, z in pmts:
        can = lathe("PMT", [(0, 0), (0.17, 0), (0.17, 0.62), (0.155, 0.66)], silver, 48)
        face = lathe("Face", [(0.155, 0.655), (0.10, 0.675), (0, 0.68)], purple, 48)
        for ob in (can, face):
            ob.rotation_euler, ob.location = (0, -math.pi / 2, 0), (XE + 0.45, y, z)
    # ---- light on things
    light("AREA", (-3.5, -6.0, 5.0), 1100, (1.0, 0.86, 0.70), 3.5, target=(-0.6, 0, 0))
    light("AREA", (5.5, 4.5, 3.5), 900, (0.42, 0.62, 1.0), 3.0, target=(2.0, 0, 0))
    light("AREA", (5.0, -6.0, 2.0), 420, (0.80, 0.88, 1.0), 2.5, target=(4.2, 0, 0))
    # ---- the event
    P0 = np.array([-2.15, -0.15, 0.52])
    along = unit(np.array([0.80, 0.10, -0.62]))
    n = 760
    u = np.sort(rng.random(n) ** 1.25)                         # denser where the recoil starts
    path = P0 + along * (1.75 * u)[:, None] + np.stack([0 * u, 0.05 * np.sin(5 * u), 0.07 * u ** 2.2], -1)
    foot = path + rng.normal(scale=0.022, size=(n, 3))
    drift0 = hit + 1.5
    blur = rng.normal(size=(n, 3)) * [0.022, 0.030, 0.030]
    reach = XG - foot[:, 0]
    arrive = drift0 + 0.45 + reach / v + blur[:, 0] * np.sqrt(reach) / v
    land = foot[:, 1:] + blur[:, 1:] * np.sqrt(reach)[:, None]
    BUILD.mkdir(exist_ok=True)
    np.savez(BUILD / "tpc-event.npz", arrive=arrive, land=land)
    trail = Points("Trail", n, emitter("Trail", 3.0))
    hero = Points("Hero", 1, atom("Hero", 4.5))
    few = slice(0, n, 7)                                       # too many clear discs in a row would render black
    flash = Points("Flash", len(range(n)[few]), soft("Flash", 5.0))
    mark = Points("Mark", len(range(n)[few]), emitter("Mark", 1.0))
    bpy.context.scene.cycles.transparent_max_bounces = 48
    m = 170
    gas = Points("Gas", m, atom("Gas", 1.5))
    gp = rng.uniform((XC + 0.1, -Y * 0.92, -Z * 0.9), (XG - 0.1, Y * 0.92, Z * 0.9), (m, 3))
    gv = rng.normal(scale=0.006, size=(m, 3))
    ghost = Lines("Ghost", 2, 40, additive("Ghost", 5.0))
    came = unit(np.array([0.46, 0.20, -0.86]))
    left = unit(np.array([-0.40, 0.55, -0.73]))
    f = 60
    field = Lines("Field", f, 48, additive("Field", 0.8))
    fy, fz = rng.uniform(-Y * 0.85, Y * 0.85, f), rng.uniform(-Z * 0.85, Z * 0.85, f)
    fx, fph = np.linspace(XC, XG, 48), rng.random(f)
    r = 620
    rays = Lines("Rays", r, 8, additive("Rays", 2.2))
    who = rng.integers(0, n, r)
    aims = np.concatenate([np.tile([[XE - 0.28, 0, 0]], (r // 2, 1)), np.array([(XE - 0.24, *pmts[k]) for k in rng.integers(0, 4, r - r // 2)])])
    aims = aims + np.concatenate([np.zeros((r, 1)), rng.normal(scale=0.06, size=(r, 2))], 1)
    w = np.linspace(0, 1, 40)
    lamp = light("POINT", (XL + 0.12, 0, 0), 0, AMBER, 0.25)
    lamp.visible_camera = False                                # a lamp that is off would show as a black ball

    def update(t):
        p = 1 - (1 - np.clip((t - hit) / 1.1, 0, 1)) ** 2.2
        gone = float(ease(t, hit + 1.0, hit + 1.8))
        head = P0 + along * 1.75 * p + [0, 0.05 * math.sin(5 * p), 0.07 * p ** 2.2]
        hero.set(head[None], 0.055 * (1 - gone) + 1e-6, (*GOLD, 1))
        near = np.exp(-((gp - head) ** 2).sum(1) / 0.05) * (1 - gone) * (t > hit)
        gas.set(gp + gv * t, 0.017, np.concatenate([np.array([0.55, 0.62, 0.75]) * 0.30 + np.array(GOLD) * near[:, None], np.ones((m, 1))], 1))
        born = np.clip((p - u) * 12, 0, 1) if t > hit else np.zeros(n)
        run_ = max(0.0, t - drift0)
        x = foot[:, 0] + v * float(run_ - 0.45 * (1 - math.exp(-run_ / 0.45)))
        done = np.clip((x - foot[:, 0]) / reach, 0, 1)
        pos = np.concatenate([np.minimum(x + blur[:, 0] * np.sqrt(np.maximum(x - foot[:, 0], 0)), XG)[:, None], foot[:, 1:] + blur[:, 1:] * np.sqrt(done * reach)[:, None]], 1)
        inside = t < arrive
        trail.set(pos, 0.0125 * born * inside + 1e-6, (*ELECTRON, 1))
        age = t - arrive
        a = age[few]
        glow_ = np.where(a > 0, 0.10 + 0.35 * np.exp(-a / 0.9) + np.exp(-a / 0.12), 0)
        flash.set(np.concatenate([np.full((len(a), 1), XL + 0.02), land[few]], 1), (0.06 + 0.07 * np.exp(-np.maximum(a, 0) / 0.12)) * (a > 0) + 1e-6, np.concatenate([np.tile(AMBER, (len(a), 1)), glow_[:, None]], 1))
        # where it happened, left behind as a memory
        mark.set(foot[few], 0.012 * float(ease(t, drift0 + 0.3, drift0 + 1.3)) + 1e-6, (*(0.45 * np.array(GOLD)), 1))
        now = float((np.exp(-age / 0.20) * (age > 0)).sum() / 70)
        lamp.data.energy = 30 * now
        busy = np.exp(-np.maximum(age, 0) / 0.2) * (age > 0)
        if busy.sum() > 0:
            lamp.location = (XL + 0.15, *(land * busy[:, None]).sum(0) / busy.sum())
        # light on its way to the camera and the photomultipliers
        s = np.linspace(0, 1, 8)
        a = np.concatenate([np.full((r, 1), XL + 0.02), land[who]], 1)
        since = t - arrive[who]
        front = np.clip(since / 0.22, 0, 1)[:, None]
        back = np.clip(since / 0.22 - 0.55, 0, 1)[:, None]
        k = back + (front - back) * s
        col = np.empty((r, 8, 4))
        stay = (np.arange(r) % 9 == 0) * ease(t, arrive.max() + 0.2, arrive.max() + 1.2)
        k = np.where(stay[:, None] > 0, s, k)
        col[..., :3], col[..., 3] = AMBER, 0.55 * np.sin(np.pi * s) * ((since > 0) & (since < 0.36))[:, None] + 0.13 * stay[:, None]
        rays.set(a[:, None] + (aims - a)[:, None] * k[..., None], 0.0045, col)
        # the visitor nobody sees
        col = np.zeros((2, 40, 4))
        col[..., :3] = DARK
        pts = np.empty((2, 40, 3))
        pts[0] = P0 - came * 6 * max(hit - t, 0) - came * (1.7 * (1 - w))[:, None]
        pts[1] = P0 + left * 5 * max(t - hit, 0) - left * (min(1.5, 5 * max(t - hit, 0)) * (1 - w))[:, None]
        col[0, :, 3] = w ** 1.5 * float(ease(t, hit - 0.9, hit - 0.4) * (t < hit))
        col[1, :, 3] = w ** 1.5 * float((1 - ease(t, hit + 0.2, hit + 1.0)) * (t >= hit))
        ghost.set(pts, 0.012 * np.sin(np.pi * np.clip(w, 0.05, 0.97)) + 0.002, col)
        # the field that pulls the electrons
        lev = float(ease(t, drift0 - 0.7, drift0 + 0.3) * (1 - 0.7 * ease(t, arrive.max(), arrive.max() + 1.0)))
        wave = np.exp(-((((fx[None] - XC) / (XG - XC) - 0.30 * t + fph[:, None]) % 1.0 - 0.5) / 0.15) ** 2)
        col = np.empty((f, 48, 4))
        col[..., :3], col[..., 3] = (0.35, 0.62, 0.95), (0.05 + 0.30 * wave) * lev * np.sin(np.pi * np.linspace(0, 1, 48)) ** 0.4
        field.set(np.stack([np.repeat(fx[None], f, 0), np.repeat(fy[:, None], 48, 1), np.repeat(fz[:, None], 48, 1)], -1), 0.004, col)
        k = float(ease(t, 0, 13))
        look(mix((3.4, -9.3, 2.5), (4.6, -8.8, 2.4), k), mix((1.02, 0, -0.62), (1.12, 0, -0.62), k), lens=31)

    def anchors(t):
        return dict(cathode=(XC, -Y, Z), cage=(-0.95, -Y, -Z), gas=(-0.9, -Y, Z), gems=(XL, -Y, Z), camera=(XE + 0.45, -0.33, 0.33), pmt=(XE + 0.12, -1.05, -0.70))
    return 12.5, update, anchors


# ---------------------------------------------------------------- the amplification
def gem():
    """One electron falls through three foils; the last avalanches shine."""
    new_scene("CYCLES", samples=44, bloom=(1.0, 0.6, 0.6))
    dim_room((0.006, 0.007, 0.011), (0.03, 0.045, 0.075))
    G = 2.15                                                   # from foil to foil (really 2 mm: 14 holes apart)
    first = detector.foil(27, 13)
    for k in (1, 2):
        ob = link("Foil", first.data)
        ob.location = (0, 0, -G * k)
    light("AREA", (-7, -3, 6), 420, (1.0, 0.82, 0.62), 3.0, target=(0, 1, -2))
    light("AREA", (7, 8, 3), 420, (0.45, 0.65, 1.0), 3.0, target=(0, 2, -2))
    light("AREA", (1, -9, 0.5), 230, (0.9, 0.95, 1.0), 4.0, target=(0, 0, -2.4))
    rng = np.random.default_rng(5)
    row = math.sqrt(3) / 2

    def hole(p):
        """The nearest hole of the honeycomb, never in front of the cut."""
        j = np.maximum(np.round(p[:, 1] / row), 0)
        x = np.round(p[:, 0] - 0.5 * (j % 2)) + 0.5 * (j % 2)
        return np.stack([x, j * row], -1)
    # cascades: the first one is followed closely, the others come later in a crowd
    many = 34
    T = np.concatenate([[1.5], 5.0 + np.sort(rng.uniform(0, 4.6, many))])
    top = hole(np.stack([np.concatenate([[0.0], rng.uniform(-4.2, 4.2, many)]), np.concatenate([[0.0], rng.uniform(0, 3.2, many) * (rng.random(many) < 0.65)])], -1))
    D = 1.55                                                   # seconds from foil to foil
    n1, n2, n3 = 9, 7, 26
    M = n1 * n2 * n3
    C = len(T)
    c = np.repeat(np.arange(C), M)
    i1, i2, i3 = (np.tile(a, C) for a in (np.repeat(np.arange(n1), n2 * n3), np.tile(np.repeat(np.arange(n2), n3), n1), np.tile(np.arange(n3), n1 * n2)))
    a1 = c * n1 + i1
    a2 = a1 * n2 + i2
    h1 = top
    h2 = hole(h1[np.repeat(np.arange(C), n1)] + rng.normal(scale=0.62, size=(C * n1, 2)))
    h3 = hole(h2[np.repeat(np.arange(C * n1), n2)] + rng.normal(scale=0.62, size=(C * n1 * n2, 2)))
    k0, k1, k2 = rng.normal(size=(C, 2)), rng.normal(size=(C * n1, 2)), rng.normal(size=(C * n1 * n2, 2))
    k3 = rng.normal(size=(len(c), 2))
    k3 /= np.maximum(1, np.linalg.norm(k3, axis=1, keepdims=True) / 1.7)
    l1, l2, l3 = rng.random(C * n1) ** 1.5 * 0.45, rng.random(C * n1 * n2) ** 1.5 * 0.45, rng.random(len(c)) ** 1.5 * 0.5
    front = h3[a2][:, 1] == 0
    k3[front, 1] = np.abs(k3[front, 1]) * 0.8 - 0.25
    lead1, lead2 = (i2 == 0) & (i3 == 0), i3 == 0              # who is drawn before the siblings are born
    pts = Points("Electrons", len(c), emitter("Electrons", 4.0))
    # the light: lamps in the busiest holes of the last foil, a haze, and photons leaving
    spots, inv = np.unique(h3, axis=0, return_inverse=True)
    inv = inv.ravel()
    when3 = T[np.repeat(np.arange(C), n1 * n2)] + 2 * D + 0.25 + 0.5 * (np.repeat(l1, n2) + l2)
    order = np.argsort(-np.bincount(inv))[:26]
    lamps = [light("POINT", (spots[o][0], max(spots[o][1], 0.02), -2 * G - 0.02), 0, AMBER, 0.12) for o in order]
    for l in lamps:
        l.visible_camera = False
    haze = Points("Haze", len(spots), soft("Haze", 2.4))
    R = 3200
    photons = Lines("Photons", R, 6, additive("Photons", 2.6))
    src = rng.integers(0, len(when3), R)
    pdir = unit(np.stack([rng.normal(scale=0.55, size=R), rng.normal(scale=0.4, size=R) - 0.15, -np.abs(rng.normal(1.0, 0.25, R))], -1))
    pt = when3[src] + rng.uniform(0.0, 0.35, R)

    def update(t):
        s = t - T[c]
        ramp1, ramp2, ramp3 = (np.clip((s - b) / 0.8, 0, 1) for b in (0.15, D + 0.15, 2 * D + 0.15))
        s = s - l1[a1] * ramp1 - l2[a2] * ramp2 - l3 * ramp3
        z = np.interp(s, [-3, 0, 0.42, D, D + 0.42, 2 * D, 2 * D + 0.42, 2 * D + 2.4], [3.6, 0.2, -0.2, 0.2 - G, -0.2 - G, 0.2 - 2 * G, -0.2 - 2 * G, -1.9 - 2 * G])
        e0, e1, e2 = ease(s, -1.1, -0.05), ease(s, 0.40, D - 0.05), ease(s, D + 0.40, 2 * D - 0.05)
        b1, b2 = 4 * e1 * (1 - e1), 4 * e2 * (1 - e2)
        xy = h1[c] + (k0[c] * 0.35) * (1 - e0)[:, None]
        xy = xy + (h2[a1] - h1[c]) * e1[:, None] + (h3[a2] - h2[a1]) * e2[:, None]
        born1, born2, born3 = (np.clip((s - b) / 0.25, 0, 1) for b in (0.08, D + 0.08, 2 * D + 0.08))
        xy = xy + k1[a1] * (0.07 * born1 * (1 - e1) + 0.16 * b1)[:, None] + k2[a2] * (0.07 * born2 * (1 - e2) + 0.16 * b2)[:, None]
        out = np.clip(s - 2 * D - 0.42, 0, None)
        xy = xy + k3 * (0.075 * born3 + 0.17 * np.sqrt(out))[:, None]
        shown = np.where(born3 > 0, True, np.where(born2 > 0, lead2, np.where(born1 > 0, lead1, lead1 & (i1 == 0))))
        fade = np.clip((2 * D + 1.35 - s) / 0.7, 0, 1) * (z < 3.2)
        rad = np.where(born1 == 0, 0.030, np.where(born3 > 0, 0.0115, np.where(born2 > 0, 0.016, 0.021)))
        pts.set(np.concatenate([xy, z[:, None]], 1), rad * shown * fade + 1e-6, (*ELECTRON, 1))
        age = t - when3
        burst = np.where(age > 0, np.exp(-age / 0.55), 0)
        per = np.bincount(inv, burst, len(spots))
        for l, o in zip(lamps, order):
            l.data.energy = 3.4 * min(per[o], 6.0)
        haze.set(np.concatenate([spots, np.full((len(spots), 1), -2 * G - 0.12)], 1), 0.62, np.concatenate([np.tile(AMBER, (len(spots), 1)), np.minimum(per, 5)[:, None] * 0.045], 1))
        w = np.linspace(0, 1, 6)
        since = (t - pt)[:, None]
        far = np.clip(since - 0.10 * (1 - w), 0, None) * 5.0
        a = np.concatenate([h3[src], np.full((R, 1), -2 * G - 0.10)], 1)
        col = np.empty((R, 6, 4))
        col[..., :3], col[..., 3] = AMBER, np.sin(np.pi * np.clip(w, 0.02, 0.98)) * np.where(since > 0, np.clip(1 - far.max(1, keepdims=True) / 4.0, 0, 1), 0) * 0.8
        photons.set(a[:, None] + pdir[:, None] * far[..., None], 0.008, col)
        down = float(np.interp(t, [0, 1.5, 1.5 + D, 1.5 + 2 * D], [0.55, 0.05, -G + 0.1, -2 * G - 0.1]))
        k = float(ease(t, 1.5 + 2 * D - 0.7, 1.5 + 2 * D + 2.6))
        eye = mix((0.75, -4.3, down + 0.75), (0.9, -11.0, -1.35), k)
        aim = mix((0.0, 0.1, down - 0.15), (0.0, 0.4, -G - 0.75), k)
        look(eye, aim, lens=36, focus=float(np.linalg.norm(np.array(eye) - [0, 0, aim[2]])), fstop=mix(0.9, 4.0, k))

    def anchors(t):
        return dict(gem1=(-3.6, 0, 0), gem2=(-3.6, 0, -G), gem3=(-3.6, 0, -2 * G), hero=(0, 0, 0.2 - 1.133 * min(t - 1.5, 0)), hole=(0.0, 0, 0.0), pitch=(1.0, 0, 0.0))
    return 12.5, update, anchors


# ---------------------------------------------------------------- the next detector
def cygno04():
    """The film's box, opened slowly and seen from further away."""
    times = dict(water=2.6, copper=5.0)
    script.event = lambda shot, name: times[name]
    script.clock = lambda shot: ([(0.0, 1.0), (1.0, 60.0), (900.0, 901.0)], 1000.0)
    inner = detector.the_box()
    silver, purple = principled("PmtCan", (0.42, 0.44, 0.48), 0.28, 1.0), principled("PmtFace", (0.20, 0.09, 0.26), 0.08, 0.4, Coat_Weight=1.0)
    MID = 1.72
    pmts = [(y, z) for y in (-0.40, -0.135, 0.135, 0.40) for z in (-0.22, 0.22)]
    warm = bpy.data.collections["Copper"]
    lamps = [l for l in bpy.data.objects if l.type == "LIGHT" and abs(l.location.z - MID - 0.60) < 1e-3]
    volume = material("Volume", lambda n: n("AddShader", n("BsdfTransparent"), n("Emission", (0.16, 0.42, 1.0), n("Value"))))
    for s in (-1, 1):
        ob = box("Volume", (0.49, 0.82, 0.52), (s * 0.255, 0, MID), volume)
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
    level = next(k for k in volume.node_tree.nodes if k.type == "VALUE").outputs[0]
    for s in (-1, 1):
        for y, z in pmts:
            can, face = lathe("PMT", [(0, 0), (0.032, 0), (0.032, 0.15), (0.028, 0.155)], silver, 24), lathe("Face", [(0.028, 0.155), (0, 0.158)], purple, 24)
            for ob in (can, face):
                ob.rotation_euler, ob.location = (0, -s * math.pi / 2, 0), (s * 1.04, y, MID + z)
                warm.objects.link(ob)

    def update(t):
        inner(t)
        for l in lamps:
            l.data.energy *= 1 - 0.62 * float(ease(t, 6.5, 9.0))
        level.default_value = 0.085 * float(ease(t, 7.0, 9.0))
        k, k2 = ease(t, 1.6, 6.0), ease(t, 5.2, 10.5)
        eye = mix(mix((4.6, -9.6, 2.9), (2.6, -6.4, 2.35), k), (0.50, -2.75, 2.02), k2)
        aim = mix(mix((0.1, 0, 1.72), (0, 0, 1.72), k), (0.0, 0, 1.70), k2)
        look(eye, aim, lens=mix(31, 32, k))

    def anchors(t):
        return dict(water=(-1.2, -1.62, 3.0), copper=(0.35, -0.75, MID + 0.70), base=(0.0, -0.9, 0.9),
                    cathode=(0, -0.41, MID - 0.26), cage=(-0.30, -0.42, MID - 0.22), gem=(0.505, -0.41, MID + 0.24), gem2=(-0.505, -0.41, MID + 0.24), camera=(0.97, -0.27, MID), pmt=(0.97, -0.40, MID - 0.22))
    return 13.5, update, anchors


# ---------------------------------------------------------------- shots of the film that only need labels
def film_shot(name, points):
    def build():
        script.FPS = 24
        module = __import__("space" if name in ("galaxy", "sun") else "nature")
        seconds = script.clock(name)[1] + 1.0
        return seconds, module.SHOTS[name](), points
    return build


def in_galaxy(t):
    a = -0.55 + 0.035 * t
    return dict(sun=(5.6 * math.cos(a), 5.6 * math.sin(a), 0))


def by_sun(t):
    return dict(sun=(0, 0, 0), ahead=(0, 7.0, 0), behind=(0, 1.4, 0))


def in_swan(t):
    curve = bpy.data.objects["Swan"].data.attributes["position"].data
    xyz = np.empty(3 * len(curve), np.float32)
    curve.foreach_get("vector", xyz)
    xyz = xyz.reshape(-1, 3)
    return dict(swan=tuple(xyz.mean(0).tolist()))


CLIPS = dict(tpc=tpc, gem=gem, cygno04=cygno04, galaxy=film_shot("galaxy", in_galaxy), sun=film_shot("sun", by_sun), swan=film_shot("swan", in_swan))


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    name, opt, key = args[0], {}, None
    for a in args[1:]:
        if a.startswith("--"):
            key = a[2:]
            opt[key] = []
        else:
            opt[key].append(float(a))
    script.FPS = 30
    seconds, update, anchors = CLIPS[name]()
    s, fps = bpy.context.scene, script.FPS
    if "scale" in opt:
        s.render.resolution_percentage = int(opt["scale"][0])
    todo = [round(t * fps) for t in opt["at"]] if "at" in opt else range(round(seconds * fps))
    folder = BUILD / ("stills" if "at" in opt else f"frames/{name}")
    folder.mkdir(parents=True, exist_ok=True)
    where = {}
    for f in todo:
        path = folder / (f"{name}_{f / fps:05.1f}.png" if "at" in opt else f"{f:04d}.png")
        if path.exists() and "at" not in opt and "track" not in opt:
            continue
        s.frame_set(f)
        update(f / fps)
        bpy.context.view_layer.update()
        where[f] = {k: [round(c, 4) for c in world_to_camera_view(s, s.camera, Vector(p))] for k, p in anchors(f / fps).items()}
        if "track" in opt:
            continue
        for p in Points.all:
            if p.flat:
                p.face(s.camera)
        part = folder / f"part-{name}.png"
        s.render.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        os.replace(part, path)
    if "track" in opt:
        (BUILD / f"{name}.json").write_text(json.dumps(dict(fps=fps, at=[where[f] for f in todo])))


main()

"""Things one could put on a table: the scales, the apple, the billiards."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kit import *  # noqa: F403,E402


def wood(name, dark, pale, scale=1.0, rough=0.38):
    def build(n):
        p = n("VectorMath", n("NewGeometry", out="Position"), (1.2 * scale, 14 * scale, 14 * scale), operation="MULTIPLY")
        warp = n("TexNoise", p, Scale=0.6, Detail=5, out="Color")
        q = n("VectorMath", p, n("VectorMath", warp, (1.6, 1.6, 1.6), operation="MULTIPLY"), operation="ADD")
        grain = n("TexNoise", q, Scale=1.6, Detail=12, Roughness=0.62)
        col = n.ramp(grain, (0.32, dark), (0.68, pale))
        bump = n("Bump", 0.12, 0.01, None, grain)
        return n("BsdfPrincipled", Base_Color=col, Roughness=n("MapRange", grain, 0.3, 0.7, rough + 0.12, rough - 0.06), Normal=bump, Coat_Weight=0.15, Coat_Roughness=0.2)
    return material(name, build)


def studio(low, high, strength=1.0):
    world(lambda n: n("Background", n.ramp(n.math("MULTIPLY_ADD", n("SeparateXYZ", n("NewGeometry", out="Incoming"), out="Z"), -0.5, 0.5),
                                           (0.35, low), (0.95, high)), strength))


# ---------------------------------------------------------------- scales
def scales():
    """One pan holds all we know. The empty pan sinks."""
    new_scene("CYCLES", samples=40, bloom=(1.3, 0.35, 0.5))
    c = cues("scales")
    studio((0.004, 0.005, 0.008), (0.030, 0.036, 0.050))
    brass = material("Brass", lambda n: n("BsdfPrincipled", Base_Color=n.ramp(
        n("TexNoise", n("TexCoord", out="Object"), Scale=7.0, Detail=8), (0.35, (0.55, 0.33, 0.11)), (0.7, (0.83, 0.56, 0.22))),
        Metallic=1.0, Roughness=n("MapRange", n("TexNoise", n("TexCoord", out="Object"), Scale=5.0, Detail=9), 0.3, 0.7, 0.16, 0.34)))
    table = lathe("Table", [(0, 0), (3.4, 0), (3.5, -0.03), (3.52, -0.10), (3.4, -0.16), (0, -0.16)], wood("Walnut", (0.020, 0.010, 0.006), (0.110, 0.055, 0.026)), 160)
    table.scale = (1.7, 1.1, 1)
    # column
    lathe("Column", [(0, 0), (0.62, 0), (0.62, 0.05), (0.55, 0.09), (0.36, 0.13), (0.20, 0.19), (0.10, 0.30), (0.075, 0.45), (0.11, 0.52),
                     (0.075, 0.60), (0.055, 0.95), (0.050, 2.0), (0.075, 2.10), (0.05, 2.18), (0.045, 2.52), (0.0, 2.52)], brass)
    PIVOT = np.array([0, 0, 2.50])
    beam = link("Beam", None)
    beam.location = PIVOT
    x = np.linspace(-1.5, 1.5, 61)
    arm = tube("Arm", np.stack([x, 0 * x, 0.10 * np.cos(np.pi * x / 3) ** 2 - 0.05 * np.abs(x / 1.5) ** 2], -1), 0.020 + 0.028 * (1 - np.abs(x / 1.5)) ** 0.8, brass, 20)
    tip = lathe("Tip", [(0, 0.0), (0.055, 0.02), (0.07, 0.07), (0.05, 0.12), (0.025, 0.16), (0.02, 0.24), (0, 0.30)], brass)
    tip.location = (0, 0, 0.08)
    needle = tube("Needle", [(0, -0.075, 0.0), (0, -0.075, -0.62)], [0.012, 0.003], brass)
    for ob in (arm, tip, needle):
        ob.parent = beam
    pans = []
    bowl = [(0, 0.0), (0.25, 0.006), (0.45, 0.035), (0.58, 0.085), (0.63, 0.14), (0.645, 0.142), (0.60, 0.075), (0.46, 0.018), (0.25, -0.014), (0, -0.02)]
    drop = 1.32
    for side in (-1, 1):
        hang = link("Hang", None)
        pan = lathe("Pan", bowl, brass, 128)
        pan.location = (0, 0, -drop)
        pan.parent = hang
        for q in range(3):
            a = q * TAU / 3 + 0.5
            chain = tube("Chain", [(0, 0, -0.02), (0.632 * math.cos(a), 0.632 * math.sin(a), -drop + 0.14)], 0.0065, brass, 10)
            chain.parent = hang
        knob = sphere("Knob", 0.035, brass, (0, 0, -0.01), 32)
        knob.parent = hang
        pans.append(hang)
    # everything we know, in five toys
    toys = link("Toys", None)
    toys.parent = pans[0]
    toys.location = (0, 0, -drop)
    star = sphere("Star", 0.17, material("StarM", lambda n: n("Emission", n.ramp(n("TexNoise", n("TexCoord", out="Object"), Scale=9.0, Detail=8),
                  (0.35, (1.0, 0.30, 0.05)), (0.65, (1.0, 0.72, 0.32))), 1.7)))
    ring_m = material("RingM", lambda n: n("BsdfPrincipled", Base_Color=n.ramp(n("VectorMath", n("TexCoord", out="Object"), operation="LENGTH", out="Value"),
                      (0.16, (0.55, 0.40, 0.25)), (0.21, (0.85, 0.72, 0.52)), (0.25, (0.45, 0.33, 0.22))), Roughness=0.6))
    planet = sphere("Planet", 0.115, material("PlanetM", lambda n: n("BsdfPrincipled", Roughness=0.45, Coat_Weight=0.3, Base_Color=n.ramp(
        n("TexNoise", n("VectorMath", n("TexCoord", out="Object"), (0.5, 0.5, 14.0), operation="MULTIPLY"), Scale=1.8, Detail=4),
        (0.35, (0.50, 0.27, 0.13)), (0.5, (0.85, 0.62, 0.38)), (0.68, (0.95, 0.85, 0.66))))))
    ring = lathe("Ring", [(0.155, -0.002), (0.255, -0.002), (0.255, 0.002), (0.155, 0.002), (0.155, -0.002)], ring_m)
    ring.parent = planet
    sea = sphere("Sea", 0.10, material("SeaM", lambda n: n("BsdfPrincipled", Base_Color=(0.55, 0.85, 0.95), Roughness=0.02, IOR=1.33, Transmission_Weight=1.0)))
    core = sphere("SeaCore", 0.075, material("SeaC", lambda n: n("BsdfPrincipled", Base_Color=n.ramp(n("TexNoise", n("TexCoord", out="Object"), Scale=14.0, Detail=7),
                  (0.42, (0.02, 0.20, 0.50)), (0.60, (0.08, 0.55, 0.75)), (0.70, (0.9, 0.95, 1.0))), Roughness=0.3, Emission_Color=(0.05, 0.45, 0.8), Emission_Strength=0.18)))
    core.parent = sea
    pawn = [(0, 0), (0.072, 0), (0.074, 0.018), (0.060, 0.032), (0.050, 0.042), (0.034, 0.075), (0.024, 0.125), (0.026, 0.145), (0.040, 0.152),
            (0.040, 0.160), (0.022, 0.166), (0.034, 0.182), (0.041, 0.205), (0.038, 0.228), (0.024, 0.244), (0, 0.250)]
    you = lathe("You", pawn, principled("Ivory", (0.80, 0.70, 0.55), 0.35, Coat_Weight=0.3))
    me = lathe("Me", pawn, principled("Ebony", (0.45, 0.10, 0.045), 0.35, Coat_Weight=0.3))
    a0, a1 = c[1]
    items = [(star, (-0.20, 0.10, 0.19), a0 - 0.15, 0.10), (planet, (0.17, 0.20, 0.155), a0 + 0.28 * (a1 - a0), 0.06),
             (sea, (0.28, -0.13, 0.135), a0 + 0.53 * (a1 - a0), 0.05), (you, (-0.02, -0.26, 0.012), a0 + 0.70 * (a1 - a0), 0.02),
             (me, (-0.20, -0.24, 0.018), a0 + 0.84 * (a1 - a0), 0.02)]
    planet.rotation_euler = (0.42, 0.18, 0)
    for ob, *_ in items:
        ob.parent = toys
    glow_ = light("POINT", (0, 0, 0), 9.0, (1.0, 0.58, 0.24), 0.17)
    glow_.parent = star
    star.visible_shadow = False
    light("AREA", (-3.2, -2.6, 5.2), 240, (1.0, 0.80, 0.58), 1.6, target=(0, 0, 1.2))
    light("AREA", (3.8, 2.6, 3.6), 26, (0.45, 0.62, 1.0), 1.4, target=(0, 0, 1.4))
    light("AREA", (4.2, -4.0, 2.2), 28, (0.8, 0.88, 1.0), 2.5, target=(0.9, 0, 1.2))
    motes = Points("Motes", 260, emitter("Mote", 0.5))
    rng = np.random.default_rng(4)
    mp, mv = rng.uniform((-3, -1.5, 0.2), (3, 2.5, 3.6), (260, 3)), rng.normal(scale=0.03, size=(260, 3))

    dark = script.event("scales", "dark")  # the invisible lands on the right-hand pan

    def tilt(t):
        """Angle of the beam, positive when the left pan sinks."""
        ang = 0.0
        for _, _, t0, w in items:
            s = max(0.0, t - t0 - 0.42)
            ang += w * 0.62 * (1 - math.exp(-1.9 * s) * (math.cos(4.2 * s) + 0.45 * math.sin(4.2 * s)))
        s = max(0.0, t - dark)
        ang -= 0.475 * (1 - math.exp(-1.35 * s) * (math.cos(3.3 * s) + 0.4 * math.sin(3.3 * s)))
        return ang

    def update(t):
        ang = tilt(t)
        beam.rotation_euler = (0, -ang, 0)
        jolt = (tilt(t + 0.04) - tilt(t - 0.04)) / 0.08
        for side, hang in zip((-1, 1), pans):
            hang.location = PIVOT + [side * 1.5 * math.cos(ang), 0, side * 1.5 * math.sin(ang) - 0.05]
            hang.rotation_euler = (0.010 * math.sin(2.1 * t + side), 0.05 * jolt * side + 0.012 * math.sin(1.7 * t), 0)
        for ob, rest, t0, _ in items:
            s = np.clip((t - t0) / 0.42, 0, 1)
            fall = 1.5 * (1 - s ** 2)
            b = max(0.0, t - t0 - 0.42)
            bounce = 0.05 * abs(math.sin(9 * b)) * math.exp(-5 * b)
            ob.location = np.array(rest) + [0, 0, fall + bounce]
            for part in (ob, *ob.children):
                part.hide_render = t < t0
        glow_.hide_render = star.hide_render
        planet.rotation_euler[2] = 0.3 * t
        motes.set(mp + mv * t + 0.05 * np.sin(0.4 * t + mp[:, ::-1] * 3), 0.0035, (1.0, 0.8, 0.6, 0.30))
        k, k2 = ease(t, -1.5, c[1][1] + 0.4), ease(t, c[1][1], dark + 1.6)
        eye = mix(mix((-1.3, -5.2, 2.35), (-1.0, -3.7, 1.95), k), (0.7, -5.6, 1.95), k2)
        aim = mix(mix((-0.3, 0, 1.65), (-1.0, 0, 1.45), k), (0.12, 0, 1.55), k2)
        look(eye, aim, lens=40, focus=mix(mix((0, 0, 1.6), (-1.45, -0.1, 1.2), k), (0.8, -0.1, 1.3), k2), fstop=1.0)
    return update


# ---------------------------------------------------------------- apple
def apple():
    """Streams of particles cross an apple, and the apple turns to glass."""
    new_scene("CYCLES", samples=40, bloom=(1.3, 0.35, 0.5))
    bpy.context.scene.cycles.transmission_bounces = 10
    bpy.context.scene.cycles.max_bounces = 12
    c = cues("apple")
    studio((0.010, 0.012, 0.016), (0.030, 0.040, 0.058))
    turn0, turn1 = c[2][1] - 1.6, c[3][1] + 0.6
    front = {}

    def shape(a, r, z):
        lobes = 1 + 0.022 * np.cos(5 * a + 0.4) * np.clip(0.55 - z / 0.8, 0, 1) + 0.012 * np.cos(2 * a + 1)
        return r * lobes, z + 0.012 * np.cos(a - 0.6) * (r / 0.4)
    s = np.linspace(0, 1, 90)
    th = np.pi * (1 - s)                                          # from the bottom to the top
    rr = 0.415 * np.sin(th) ** 0.86 * (1 + 0.13 * np.cos(th))
    zz = 0.37 + 0.36 * np.cos(th) - 0.17 * np.exp(-(rr / 0.105) ** 2) * (s > 0.5) + 0.075 * np.exp(-(rr / 0.10) ** 2) * (s < 0.5)
    zz -= zz.min()

    def sweep(n):
        """0 = apple, 1 = glass; the change crosses the fruit with the wind."""
        p = n("NewGeometry", out="Position")
        x_ = n("SeparateXYZ", p, out="X")
        w = n("Value")
        w.node.name = "Front"
        edge = n.math("ADD", n.math("SUBTRACT", x_, w), n.math("MULTIPLY", n.math("SUBTRACT", n("TexNoise", p, Scale=3.0, Detail=4), 0.5), 0.22))
        return n("MapRange", edge, -0.03, 0.03, 0.0, 1.0)

    def skin(n):
        o = n("TexCoord", out="Object")
        sep = n("SeparateXYZ", o)
        zed = sep.node.outputs["Z"]
        ang = n.math("ARCTAN2", sep.node.outputs["Y"], sep)
        streak = n("TexNoise", n("CombineXYZ", n.math("MULTIPLY", ang, 5.5), n.math("MULTIPLY", zed, 1.4), 0.0), Scale=3.2, Detail=9, Roughness=0.65)
        blush = n("TexNoise", o, Scale=2.1, Detail=3)
        tone = n.math("ADD", n.math("MULTIPLY", streak, 0.65), n.math("MULTIPLY", blush, 0.5))
        col = n.ramp(tone, (0.34, (0.62, 0.40, 0.06)), (0.45, (0.62, 0.13, 0.025)), (0.58, (0.42, 0.020, 0.014)), (0.8, (0.23, 0.006, 0.010)))
        pit = n("MapRange", n("VectorMath", n("VectorMath", o, (0, 0, 0.62), operation="SUBTRACT"), operation="LENGTH", out="Value"), 0.06, 0.24, 1.0, 0.0)
        col = n.blend(pit, col, (0.36, 0.27, 0.05))
        spots = n("TexVoronoi", o, Scale=26.0, out="Distance")
        col = n.blend(n("MapRange", spots, 0.05, 0.10, 0.65, 0.0), col, (0.72, 0.48, 0.20))
        fruit = n("BsdfPrincipled", Base_Color=col, Roughness=0.26, Subsurface_Weight=0.08, Subsurface_Radius=(0.05, 0.02, 0.01), Coat_Weight=0.35, Coat_Roughness=0.12,
                  Normal=n("Bump", 0.05, 0.01, None, streak))
        glass = n("BsdfPrincipled", Base_Color=(0.93, 0.975, 1.0), Roughness=0.0, IOR=1.46, Transmission_Weight=1.0)
        w = sweep(n)
        rim = n.math("MULTIPLY", n.math("MULTIPLY", w, n.math("SUBTRACT", 1.0, w)), 1.2)
        return n("AddShader", n("MixShader", w, fruit, glass), n("Emission", DARK, rim))
    skin_m = material("Skin", skin)
    front["skin"] = skin_m.node_tree.nodes["Front"].outputs[0]
    fruit = lathe("Apple", np.stack([np.maximum(rr, 1e-4), zz], -1), skin_m, 160, shape)

    def twig(base):
        def build(n):
            w = sweep(n)
            return n("MixShader", w, n("BsdfPrincipled", Base_Color=base, Roughness=0.5), n("BsdfPrincipled", Base_Color=(0.93, 0.975, 1.0), Roughness=0.0, Transmission_Weight=1.0))
        return build
    stem_m, leaf_m = material("StemM", twig((0.10, 0.055, 0.025))), material("LeafM", twig((0.10, 0.22, 0.035)))
    top = zz[-1]
    q = np.linspace(0, 1, 16)
    stem = tube("Stem", np.stack([0.05 * q ** 2, 0.015 * q, top - 0.02 + 0.235 * q], -1), 0.0115 + 0.007 * np.abs(q - 0.35), stem_m, 14)
    g, w_ = np.meshgrid(np.linspace(0, 1, 26), np.linspace(-1, 1, 13), indexing="ij")
    half = 0.085 * np.sin(np.pi * g ** 0.8) ** 0.9
    lv = np.stack([0.05 + 0.30 * g, 0.02 + half * w_, top + 0.185 + 0.05 * np.sin(2.6 * g) - 0.10 * g ** 2 + 0.035 * w_ ** 2 + 0.004 * np.sin(9 * g - 4 * np.abs(w_))], -1)
    leaf = mesh("Leaf", lv.reshape(-1, 3), [(i * 13 + j, (i + 1) * 13 + j, (i + 1) * 13 + j + 1, i * 13 + j + 1) for i in range(25) for j in range(12)], leaf_m)
    leaf.modifiers.new("Solid", "SOLIDIFY").thickness = 0.004
    front["stem"], front["leaf"] = (m.node_tree.nodes["Front"].outputs[0] for m in (stem_m, leaf_m))

    box("Table", (9, 5, 0.12), (0, 0.8, -0.06), wood("Oak", (0.055, 0.026, 0.012), (0.24, 0.125, 0.058), 0.55, 0.32), 0.01)
    # a window out of frame on the left, blinds in the light, a dim room behind
    light("AREA", (-3.4, 1.7, 2.7), 210, (1.0, 0.80, 0.56), 0.9, target=(0, 0, 0.2))
    light("AREA", (3.2, 2.8, 2.2), 60, (0.40, 0.58, 1.0), 1.5, target=(0, 0, 0.4))
    light("AREA", (1.0, -4.0, 2.4), 16, (0.9, 0.9, 1.0), 2.5, target=(0, 0, 0.3))
    wall = box("Wall", (16, 0.1, 8), (0, 6.0, 3), principled("Plaster", (0.10, 0.085, 0.075), 0.9))
    for x_, w__, h__, e_ in ((-2.9, 0.85, 1.6, 1.4), (-1.9, 0.85, 1.6, 1.1), (3.4, 0.35, 0.35, 3.0)):
        plane("Pane", (w__, h__), material(f"Pane{x_}", lambda n, e_=e_, x_=x_: n("Emission", (0.42, 0.58, 0.95) if x_ < 0 else (1.0, 0.55, 0.22), e_)), (x_, 5.9, 2.0 if x_ < 0 else 1.0), (math.pi / 2, 0, 0))
    motes = Points("Motes", 320, emitter("Mote", 0.55))
    rng = np.random.default_rng(4)
    mp, mv = rng.uniform((-2.4, -1.2, 0.05), (2.4, 2.0, 2.0), (320, 3)), rng.normal(scale=0.015, size=(320, 3))
    n_ = 210
    wind = Lines("Wind", n_, 12, additive("Wind", 3.2))
    p = np.stack([rng.uniform(0, 7, n_), rng.uniform(-1.3, 1.6, n_), rng.uniform(0.02, 1.75, n_)], -1)
    sp, ln, al = rng.uniform(4.5, 7.5, n_), rng.uniform(0.5, 1.3, n_), rng.uniform(0.25, 1.0, n_)
    u = np.linspace(0, 1, 12)

    def update(t):
        x0 = 3.5 - (p[:, 0] + sp * t) % 7.0                          # from the right, like the Swan's wind
        slope = 0.16
        px = x0[:, None] + ln[:, None] * u
        pos = np.stack([px, np.repeat(p[:, 1:2], 12, 1), p[:, 2:3] + slope * px], -1)
        level = ease(t, c[1][0] + 2.4, c[1][1] - 0.6)
        col = np.empty((n_, 12, 4))
        col[..., :3] = DARK
        col[..., 3] = np.sin(np.pi * u ** 0.6) ** 1.5 * (al * np.clip((3.5 - np.abs(x0)) / 0.8, 0, 1))[:, None] * level
        wind.set(pos, 0.0016 * np.sin(np.pi * np.clip(u, 0.05, 0.95)), col)
        for f in front.values():
            f.default_value = float(mix(0.95, -0.95, ease(t, turn0, turn1)))
        motes.set(mp + mv * t + 0.03 * np.sin(0.4 * t + mp[:, ::-1] * 3), 0.0016, (1.0, 0.8, 0.6, 0.35))
        k = ease(t, -3, script.clock("apple")[1] + 1)
        az = mix(-0.42, 0.12, k)
        d = mix(3.0, 2.15, k)
        look((d * math.sin(az), -d * math.cos(az), mix(0.95, 0.72, k)), (0.02, 0, mix(0.46, 0.41, k)), lens=48, focus=(0, -0.3, 0.42), fstop=1.6)
    return update


# ---------------------------------------------------------------- billiards
BALL = 0.0286


def ball_texture(number, color, stripe):
    """Paint a ball in linear RGB; Blender brings no font rasteriser, so the digit is read off a text object's outline."""
    w, h = 1024, 512
    ivory = np.array([236, 226, 200]) / 255
    im = np.empty((h, w, 3))
    im[:] = ivory if stripe else np.array(color) / 255
    yy, xx = np.mgrid[0:h, 0:w] + 0.5
    if stripe:
        im[np.abs(yy - h / 2) < h * 0.23] = np.array(color) / 255
    curve = bpy.data.curves.new("Digit", "FONT")
    curve.body, curve.align_x, curve.align_y = str(number), "CENTER", "CENTER"
    georgia = Path("C:/Windows/Fonts/georgiab.ttf")
    if georgia.exists():                # else Blender's own font
        curve.font = bpy.data.fonts.load(str(georgia), check_existing=True)
    ob = bpy.data.objects.new("Digit", curve)
    me = ob.to_mesh()
    me.calc_loop_triangles()
    v = np.array([p.co[:2] for p in me.vertices])
    v = (v - (v.min(0) + v.max(0)) / 2) * 118
    tris = v[np.array([t.vertices[:] for t in me.loop_triangles])]
    ob.to_mesh_clear()
    for cx in (w * 0.25, w * 0.75):
        p = np.stack([xx - cx, yy - h / 2], -1)
        disc = np.clip(66.5 - np.linalg.norm(p, axis=-1), 0, 1)[..., None]
        ink = np.zeros((h, w), bool)
        for a, b, c in tris:
            side = [(q[0] - o[0]) * (p[..., 1] - o[1]) - (q[1] - o[1]) * (p[..., 0] - o[0]) for o, q in ((a, b), (b, c), (c, a))]
            ink |= np.all(np.array(side) >= 0, 0) | np.all(np.array(side) <= 0, 0)
        im = im * (1 - disc) + disc * np.where(ink[..., None], 0.07, ivory)
    return im ** 2.2


def billiards():
    """A ball is struck by something nobody sees; its path gives the blow away. In the dark only the click is left,
    and in a crystal the ball has nowhere to go; then the crystal opens into a gas."""
    new_scene("CYCLES", samples=40, bloom=(1.2, 0.45, 0.55))
    c = cues("billiards")
    studio((0.002, 0.002, 0.003), (0.006, 0.007, 0.010))

    def felt(n):
        p = n("NewGeometry", out="Position")
        nap = n("TexNoise", p, Scale=420.0, Detail=4)
        broad = n("TexNoise", p, Scale=5.0, Detail=5)
        col = n.blend(n("MapRange", broad, 0.3, 0.7, 0.0, 1.0), (0.004, 0.052, 0.038), (0.007, 0.078, 0.054))
        return n("BsdfPrincipled", Base_Color=n.blend(0.5, col, n.ramp(nap, (0.3, 0.45), (0.7, 1.0)), "MULTIPLY"), Roughness=1.0,
                 Sheen_Weight=0.12, Sheen_Roughness=0.4, Sheen_Tint=(0.2, 0.8, 0.6, 1), Normal=n("Bump", 0.35, 0.0006, None, nap))
    cloth = material("Felt", felt)
    L, W = 2.54, 1.27
    box("Bed", (L + 0.1, W + 0.1, 0.05), (0, 0, -0.025), cloth)
    rail = wood("Rail", (0.030, 0.010, 0.005), (0.13, 0.048, 0.020), 1.4, 0.22)
    for x_, y_, sx, sy in ((0, W / 2 + 0.11, L + 0.44, 0.14), (0, -W / 2 - 0.11, L + 0.44, 0.14), (L / 2 + 0.11, 0, 0.14, W + 0.10), (-L / 2 - 0.11, 0, 0.14, W + 0.10)):
        box("Rail", (sx, sy, 0.075), (x_, y_, 0.018), rail, 0.012)
        cush = box("Cushion", (sx - 0.34 if sx > sy else 0.05, 0.05 if sx > sy else sy - 0.16, 0.036), (x_ - np.sign(x_) * 0.085, y_ - np.sign(y_) * 0.085, 0.022), cloth, 0.008)
    # the struck ball starts at the origin; the blow comes from the right
    came = unit(np.array([-1.0, 0.30, 0]))                 # direction the unseen ball travels
    went = unit(np.array([-0.93, 0.62, 0]))                # line of centres: where the struck ball goes
    ghost = -went * 2 * BALL
    colors = {1: (226, 160, 22), 2: (20, 52, 140), 3: (188, 26, 20), 8: (14, 13, 14), 9: (226, 160, 22), 5: (222, 92, 18), 6: (16, 96, 56), 11: (188, 26, 20)}
    spots = {3: (0, 0), 1: (-0.27, -0.21), 2: (0.16, 0.30), 8: (-0.62, -0.05), 9: (0.26, -0.33), 5: (-0.16, 0.44), 6: (-0.92, 0.38), 11: (-0.80, -0.36)}
    rng = np.random.default_rng(3)
    dim = {}
    balls = {}
    for num, (x_, y_) in spots.items():
        tex = image(f"Ball{num}", ball_texture(num, colors[num], num > 8))

        def coat(n, tex=tex):
            lit = n("Value")
            lit.node.name = "Glow"
            t_ = n("TexImage", n("TexCoord", out="UV"), image=tex)
            return n("AddShader", n("BsdfPrincipled", Base_Color=t_, Roughness=0.06, Coat_Weight=1.0, Coat_Roughness=0.02),
                     n("Emission", n.ramp(n("LayerWeight", 0.5, out="Facing"), (0.0, (1.0, 0.93, 0.74)), (0.45, (1.0, 0.66, 0.26)), (1.0, (0.55, 0.16, 0.02))), lit))
        m = material(f"Ball{num}", coat)
        dim[num] = m.node_tree.nodes["Glow"].outputs[0]
        b = sphere(f"Ball{num}", BALL, m, (x_, y_, BALL), 96)
        nv = len(b.data.vertices)
        co = np.empty(nv * 3, np.float32)
        b.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) / BALL
        loops = np.empty(len(b.data.loops), np.int32)
        b.data.loops.foreach_get("vertex_index", loops)
        lon = np.arctan2(co[:, 1], co[:, 0])[loops] / TAU % 1
        first = np.repeat(lon.reshape(-1, 4)[:, :1], 4, 1).ravel()
        lon = np.where(lon - first > 0.5, lon - 1, np.where(first - lon > 0.5, lon + 1, lon))
        uv = b.data.uv_layers.new(name="UV")
        uv.data.foreach_set("uv", np.stack([lon, np.arcsin(np.clip(co[loops, 2], -1, 1)) / np.pi + 0.5], -1).astype(np.float32).ravel())
        b.rotation_mode = "QUATERNION"
        balls[num] = (b, Matrix.Rotation(rng.uniform(-1.9, -1.2), 3, "Z") @ Matrix.Rotation(rng.uniform(-0.6, 0.6), 3, "X"))

    # the ghost: only a rim, drawn after the event
    def rim(n):
        lit = n("Value")
        lit.node.name = "Glow"
        f = n.math("POWER", n("LayerWeight", 0.5, out="Facing"), 2.2)
        return n("AddShader", n("BsdfTransparent"), n("Emission", DARK, n.math("MULTIPLY", f, lit)))
    ghost_m = material("Ghost", rim)
    spook = sphere("Ghost", BALL, ghost_m, (0, 0, 0), 96)
    spook.visible_shadow = False
    spook_level = ghost_m.node_tree.nodes["Glow"].outputs[0]
    trail = Lines("Went", 1, 60, additive("Went", 2.6))
    came_l = Lines("Came", 1, 60, additive("Came", 3.2))
    rings = Lines("Rings", 3, 181, additive("Rings", 1.6))
    round_ = np.linspace(0, TAU, 181)
    round_ = np.stack([np.cos(round_), np.sin(round_), 0 * round_], -1)
    lamps = [light("AREA", (x_, 0, 1.15), 0, (1.0, 0.82, 0.58), 0.36, target=(x_, 0, 0)) for x_ in (-0.75, 0.0, 0.75)]
    for l in lamps:
        l.data.spread = math.radians(130)
    back = light("AREA", (-1.6, 2.6, 1.0), 9, (0.35, 0.55, 1.0), 1.0, target=(0, 0, 0))

    n_gas = 180
    gas = Points("Gas", n_gas, atom("Gas", 1.5))
    heart = np.array([-0.02, -0.22, 0.30])                 # of the crystal, touching balls in rows
    rows = np.stack(np.meshgrid(*(np.arange(k) - (k - 1) / 2 for k in (6, 5, 6)), indexing="ij"), -1).reshape(-1, 3) * 2 * BALL
    turn = np.array(Matrix.Rotation(0.60, 3, "Z") @ Matrix.Rotation(0.16, 3, "X"))
    struck = np.argmin(np.linalg.norm(rows - np.array([0.5, -2, 1.5]) * 2 * BALL, axis=1))
    far_off = np.linalg.norm(rows - rows[struck], axis=1)
    rows = rows @ turn.T
    glow_ = 0.11 * np.exp(5.5 * rows @ unit(np.array([0.30, -0.93, 0.20])))      # brighter towards the lens
    rows = rows + heart
    gp = rng.uniform((-2.6, -0.45, 0.02), (1.9, 3.2, 1.5), (n_gas, 3))
    gb = rng.uniform(0, 1, n_gas)

    hit = script.event("billiards", "hit")
    v0, mu = 0.98, 0.62
    stop = v0 / mu
    dark, click, stop_ = c[2][1] + 0.1, script.event("billiards", "click"), script.event("billiards", "stop")
    rise = c[6][0] + 0.2

    def travel(t):
        s = np.clip(t - hit, 0, stop)
        return v0 * s - 0.5 * mu * s ** 2

    def update(t):
        dist = float(travel(t))
        night = ease(t, rise, rise + 3.0)
        out, deep = ease(t, dark, dark + 1.6), ease(t, c[4][1] - 0.6, c[5][0] + 0.8)     # the lamp, then the last light in the room
        for l in lamps:
            l.data.energy = mix(15.5, 0.75, out) * (1 - deep)
        back.data.energy = mix(9, 5, out) * (1 - deep)
        for i, (num, (b, r0)) in enumerate(balls.items()):
            x_, y_ = spots[num]
            p = np.array([x_, y_, BALL])
            if num == 3:
                p = p + went * dist
                axis = Vector((-went[1], went[0], 0))
                b.rotation_quaternion = (Matrix.Rotation(dist / BALL, 3, axis) @ r0).to_quaternion()
            else:
                b.rotation_quaternion = r0.to_quaternion()
            up = ease(t, rise + 0.12 * i, rise + 3.4 + 0.12 * i)
            b.location = p + up * np.array([0.02 * math.sin(i), 0.03 * math.cos(2 * i), 0.10 + 0.07 * math.sin(1.7 * i) + 0.006 * math.sin(1.1 * t + i)])
            dim[num].default_value = 1.35 * float(night)
        # a liquid, then a crystal: one ball is hit and stops where it is; then all of them have room
        loose = 0.55 * BALL * (1 - ease(t, c[5][0] + 0.8, c[5][0] + 1.6))
        packed = rows + loose * np.sin(2.1 * t + gp * 40)
        shock = pulse(t, stop_, 0.10) * np.exp(-far_off / 0.07)
        packed = packed + came * (0.7 * BALL * shock)[:, None]
        free = ease(t, rise + 0.9 * gb, rise + 3.8 + 0.9 * gb)[:, None]
        shown = ease(t, c[5][0] - 0.9 + 0.5 * gb, c[5][0] + 0.1 + 0.5 * gb)
        lit = mix(glow_[:, None], 1.0, free) + (3.0 * pulse(t, stop_, 0.45) * np.exp(-far_off / 0.035))[:, None]
        gas.set(mix(packed, gp + 0.02 * np.sin(0.7 * t + gp[:, ::-1] * 5), free), BALL * shown + 1e-6, lit * np.ones((1, 4)))
        # the click: light goes out from the ball in every direction, and says nothing about the blow
        dim[1].default_value += 1.5 * pulse(t, click, 0.5)
        s = np.clip(t - click - 0.28 * np.arange(3), 0, None)[:, None]
        col = np.empty((3, 181, 4))
        col[..., :3], col[..., 3] = GOLD, np.clip(s * 8, 0, 1) * np.exp(-s / 1.1) * np.array([[1.0], [0.6], [0.35]])
        rings.set(np.array([*spots[1], 0.004]) + round_ * (BALL + 0.30 * s)[..., None], 0.0022, col)
        # reconstruct: first the path, then backwards to the blow
        a, b_ = c[2][0] + 1.6, c[2][0] + 3.0
        far = float(travel(hit + stop + 1))
        fade = 1 - ease(t, dark - 0.2, dark + 1.4)
        q = np.linspace(0, 1, 60)
        col = np.empty((1, 60, 4))
        col[..., :3], col[..., 3] = GOLD, np.clip((ease(t, a, b_) * 1.1 - q) * 12, 0, 1) * 0.85 * fade
        trail.set((np.array([0, 0, 0.004]) + went * (q * far)[:, None])[None], 0.0032, col)
        b0, b1 = c[2][0] + 3.6, c[2][1] + 0.2
        col = np.empty((1, 60, 4))
        col[..., :3], col[..., 3] = DARK, np.clip((ease(t, b0, b1) * 1.1 - q) * 12, 0, 1) * (1 - 0.8 * q) * 0.95 * fade
        came_l.set((ghost + np.array([0, 0, 0.004]) - came * (q * 0.95)[:, None])[None], 0.0032, col)
        spook.location = ghost + np.array([0, 0, BALL])
        spook_level.default_value = 3.0 * float(ease(t, b0 - 0.4, b0 + 0.6) * fade)
        k, k2 = ease(t, -2, hit + 0.3), ease(t, hit + 0.4, c[2][1])
        k3 = ease(t, dark, rise + 6)
        near = ease(t, c[4][1] - 0.5, c[5][0] + 0.6) * (1 - ease(t, rise + 0.5, rise + 4))
        eye = mix(mix(mix((0.62, -0.98, 0.36), (0.44, -0.74, 0.25), k), (0.42, -1.06, 0.66), k2), (0.30, -1.25, 0.42), k3)
        aim = mix(mix(mix((-0.05, 0.02, 0.02), (-0.03, 0.0, 0.03), k), (-0.14, 0.12, 0.0), k2), (-0.22, 0.20, 0.30), k3)
        focus = mix(mix(mix((0, 0, BALL), (-0.2, 0.1, 0.0), k2), (-0.15, 0.0, 0.14), k3), heart, near)
        look(eye, mix(aim, heart, 0.5 * near), lens=38, focus=focus, fstop=mix(mix(1.6, 4.0, k2), 3.2, k3))
    return update


SHOTS = dict(scales=scales, apple=apple, billiards=billiards)
if __name__ == "__main__":
    run(SHOTS)

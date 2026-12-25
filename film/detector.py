"""Under the mountain: the box, the struck atom, the avalanche, the picture."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kit import *  # noqa: F403,E402

COPPER = (0.93, 0.47, 0.28)


def copper(name="Copper", rough=0.26, scale=1.0, grain=0.03):
    def build(n):
        o = n("TexCoord", out="Object")
        brush = n("TexNoise", n("VectorMath", o, (2 * scale, 60 * scale, 60 * scale), operation="MULTIPLY"), Scale=3.0, Detail=5)
        cloud = n("TexNoise", o, Scale=2.2 * scale, Detail=6)
        return n("BsdfPrincipled", Base_Color=n.ramp(cloud, (0.3, (0.80, 0.34, 0.18)), (0.7, COPPER)), Metallic=1.0,
                 Roughness=n("MapRange", brush, 0.3, 0.7, rough - grain, rough + grain))
    return material(name, build)


# ---------------------------------------------------------------- the box
def the_box():
    """Water parts, copper opens, and inside there is almost nothing."""
    new_scene("CYCLES", samples=28, bloom=(1.3, 0.35, 0.5))
    c = cues("box")
    world(lambda n: n("Background", (0.012, 0.017, 0.028), 0.5))
    rng = np.random.default_rng(2)
    MID = 1.72
    # ---- the hall
    a, y = np.meshgrid(np.linspace(-0.12, math.pi + 0.12, 90), np.linspace(-14, 30, 220), indexing="ij")
    rough = fbm((90, 220), 6, 3, base=6)
    r = 5.4 + 0.42 * (rough - 0.5)
    v = np.stack([r * np.cos(a), y, 1.1 + r * np.sin(a)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(89), np.arange(219), indexing="ij")
    f = np.stack([i * 220 + j, (i + 1) * 220 + j, (i + 1) * 220 + j + 1, i * 220 + j + 1], -1).reshape(-1, 4)
    mesh("Vault", v, f, material("Shotcrete", lambda n: n("BsdfPrincipled", Roughness=0.85, Base_Color=n.ramp(
        n("TexNoise", n("NewGeometry", out="Position"), Scale=1.3, Detail=9), (0.3, (0.09, 0.085, 0.08)), (0.7, (0.24, 0.22, 0.20))),
        Normal=n("Bump", 0.5, 0.05, None, n("TexNoise", n("NewGeometry", out="Position"), Scale=6.0, Detail=9)))))
    q = np.linspace(-0.1, math.pi + 0.1, 60)
    steel = principled("Steel", (0.20, 0.21, 0.23), 0.4, 1.0)
    for y_ in range(-10, 30, 4):
        tube("Rib", np.stack([5.12 * np.cos(q), np.full(60, y_), 1.1 + 5.12 * np.sin(q)], -1), 0.07, steel, 8)
    plane("Floor", (12, 46), material("Floor", lambda n: n("BsdfPrincipled", Base_Color=n.ramp(
        n("TexNoise", n("NewGeometry", out="Position"), Scale=0.9, Detail=9), (0.3, (0.035, 0.036, 0.040)), (0.7, (0.095, 0.095, 0.10))),
        Roughness=n("MapRange", n("TexNoise", n("NewGeometry", out="Position"), Scale=0.6, Detail=7), 0.42, 0.60, 0.07, 0.42))), (0, 8, 0))
    lamp_m = material("Lamp", lambda n: n("Emission", (1.0, 0.72, 0.42), 9.0))
    for y_ in (-4, 4, 12, 20):
        for s in (-1, 1):
            box("Lamp", (0.09, 1.3, 0.05), (3.55 * s, y_, 4.75), lamp_m)
            light("AREA", (3.5 * s, y_, 4.65), 70, (1.0, 0.72, 0.44), 0.8, target=(0.6 * s, y_, 0))
    back = light("AREA", (0, 7.5, 3.4), 160, (0.35, 0.58, 1.0), 2.0, target=(0, 0, 2.0))
    front = light("AREA", (-1.6, -6.5, 3.9), 170, (1.0, 0.88, 0.74), 2.0, target=(0, 0, 2.0))
    back.visible_glossy = back.visible_transmission = False

    # ---- the wall of water
    phase = []

    def aqua(n):
        p = n("NewGeometry", out="Position")
        w = n("Value")
        w.node.name = "Phase"
        warp = n("VectorMath", p, n("VectorMath", n("TexNoise", p, Scale=1.4, out="Color"), (0.5, 0.5, 0.5), operation="MULTIPLY"), operation="ADD")
        web = n("TexVoronoi", warp, w, 1.7, voronoi_dimensions="4D", feature="DISTANCE_TO_EDGE")
        web = n.math("POWER", n("MapRange", web, 0.0, 0.42, 1.0, 0.0), 3.5)
        rim = n.math("POWER", n("LayerWeight", 0.5, out="Facing"), 3.0)
        lit = n.math("ADD", n.math("MULTIPLY_ADD", web, 0.40, 0.022), n.math("MULTIPLY", rim, 0.25))
        # shortcut: tinted panes instead of refracting water (three times faster); use glass for close-ups
        pane = n("MixShader", n.math("MULTIPLY", n("Fresnel", 1.33), 0.8), n("BsdfTransparent", (0.62, 0.84, 0.96)), n("BsdfGlossy", (1, 1, 1), 0.04))
        return n("AddShader", pane, n("Emission", (0.035, 0.30, 0.78), lit))
    aqua_m = material("Water", aqua)
    phase.append(aqua_m.node_tree.nodes["Phase"].outputs[0])
    frame = principled("Frame", (0.045, 0.05, 0.06), 0.35, 1.0)

    def tanks(x0, x1, y0, y1, z0, z1, nx, nz, parent=None):
        w, h = (x1 - x0) / nx, (z1 - z0) / nz
        for i in range(nx):
            for j in range(nz):
                at = (x0 + (i + 0.5) * w, (y0 + y1) / 2, z0 + (j + 0.5) * h)
                ob = box("Tank", (w - 0.045, y1 - y0, h - 0.045), at, aqua_m, 0.02)
                ob.parent = parent
        for i in range(nx + 1):
            ob = box("Post", (0.04, y1 - y0 + 0.05, z1 - z0 + 0.04), (x0 + i * w, (y0 + y1) / 2, (z0 + z1) / 2), frame)
            ob.parent = parent
        for j in range(nz + 1):
            ob = box("Beam", (x1 - x0 + 0.04, y1 - y0 + 0.05, 0.04), ((x0 + x1) / 2, (y0 + y1) / 2, z0 + j * h), frame)
            ob.parent = parent
    Z0, Z1 = MID - 1.62, MID + 1.62
    gates = [link("Gate", None) for _ in range(2)]
    tanks(-2.52, 0, -1.62, -0.92, Z0, Z1, 3, 3, gates[0])
    tanks(0, 2.52, -1.62, -0.92, Z0, Z1, 3, 3, gates[1])
    tanks(-2.52, -1.30, -0.90, 1.6, Z0, Z1, 1, 3)
    tanks(1.30, 2.52, -0.90, 1.6, Z0, Z1, 1, 3)
    tanks(-1.28, 1.28, -0.90, 1.6, MID + 0.82, Z1, 3, 1)
    box("Base", (2.56, 2.5, 0.78), (0, 0.35, MID - 1.22), principled("Polyethylene", (0.55, 0.57, 0.60), 0.5))
    box("Plinth", (5.4, 3.6, 0.10), (0, 0, 0.05), principled("Plinth", (0.05, 0.05, 0.055), 0.4))

    # ---- the shell of copper, 2.22 x 1.40 x 1.40 m
    cu = copper()
    X, H, th = 1.11, 0.70, 0.06
    for size, at in (((2 * X, th, 2 * H), (0, H, MID)), ((th, 2 * H, 2 * H), (-X, 0, MID)), ((th, 2 * H, 2 * H), (X, 0, MID)),
                     ((2 * X, 2 * H, th), (0, 0, MID + H)), ((2 * X, 2 * H, th), (0, 0, MID - H))):
        box("Shell", size, at, cu, 0.008)
    doors = []
    for s in (-1, 1):
        hinge = link("Hinge", None)
        hinge.location = (s * (X + 0.02), -H - 0.02, MID)
        d = box("Door", (X, th, 2 * H + 0.04), (-s * X / 2, 0, 0), cu, 0.008)
        d.parent = hinge
        for z_ in np.linspace(-0.6, 0.6, 7):
            for x_ in (0.06, X - 0.07):
                bolt = lathe("Bolt", [(0, 0.03), (0.018, 0.03), (0.022, 0.02), (0.022, 0)], cu, 12)
                bolt.rotation_euler, bolt.location, bolt.parent = (math.pi / 2, 0, 0), (-s * x_, -th / 2, z_), hinge
        doors.append((s, hinge))

    # ---- the almost empty box: 1 m of gas, 50 x 80 cm windows, two halves
    def pane(n):
        fres = n("Fresnel", 1.35)
        return n("MixShader", n.math("MULTIPLY", fres, 0.8), n("BsdfTransparent", (0.97, 0.99, 1.0)), n("BsdfGlossy", (1, 1, 1), 0.02))
    acrylic = material("Acrylic", pane)
    for size, at in (((1.12, 0.012, 0.62), (0, -0.46, MID)), ((1.12, 0.012, 0.62), (0, 0.46, MID)), ((1.12, 0.93, 0.012), (0, 0, MID + 0.31)), ((1.12, 0.93, 0.012), (0, 0, MID - 0.31))):
        box("Acrylic", size, at, acrylic)
    sq = np.linspace(0, TAU, 65)
    loop = np.stack([0.42 * np.sign(np.cos(sq)) * np.abs(np.cos(sq)) ** 0.22, 0.27 * np.sign(np.sin(sq)) * np.abs(np.sin(sq)) ** 0.22], -1)
    ring = tube("Ring", np.stack([np.zeros(65), loop[:, 0], loop[:, 1]], -1), 0.0045, copper("RingCu", 0.2), 10)
    xs = [s * (0.035 + 0.0325 * k) for s in (-1, 1) for k in range(14)]
    scatter("Rings", ring, [(x_, 0, MID) for x_ in xs])
    film = material("Film", lambda n: n("MixShader", 0.45, n("BsdfTransparent"), n("BsdfPrincipled", Base_Color=(0.45, 0.48, 0.52), Metallic=1.0, Roughness=0.35)))
    box("Cathode", (0.003, 0.82, 0.52), (0, 0, MID), film)
    gem = copper("Gem", 0.35, 4)
    lens_m, black = principled("Lens", (0.02, 0.015, 0.05), 0.03, 0.0, Coat_Weight=1.0), principled("Body", (0.02, 0.02, 0.022), 0.45)
    for s in (-1, 1):
        box("GEM", (0.006, 0.82, 0.52), (s * 0.505, 0, MID), gem)
        for y_ in (-0.27, 0, 0.27):
            cam = box("Camera", (0.16, 0.10, 0.10), (s * 0.99, y_, MID), black, 0.008)
            barrel = lathe("Barrel", [(0, 0), (0.044, 0), (0.044, 0.10), (0.036, 0.10), (0.034, 0.085), (0, 0.08)], black, 32)
            glass = sphere("Glass", 0.036, lens_m, (0, 0, 0.066), 32)
            glass.parent = barrel
            barrel.rotation_euler, barrel.location = (0, -s * math.pi / 2, 0), (s * 0.91, y_, MID)
    inner = [light("AREA", (s * 0.62, -0.30, MID + 0.60), 0, (1.0, 0.80, 0.58), 0.5, target=(s * 0.1, 0.1, MID)) for s in (-1, 1)]
    for ob in bpy.data.objects:
        if ob.name.split(".")[0] in ("Tank", "Acrylic", "Cathode"):
            ob.visible_shadow = False                         # clear things: lets the lamps through at no cost
    # these lamps gild the copper only: no white discs in the water and the glass
    warm = bpy.data.collections.new("Copper")
    for ob in list(bpy.context.scene.collection.objects):
        if ob.type == "MESH" and any(m and m.name.split(".")[0] in ("Copper", "RingCu", "Gem", "Film", "Polyethylene", "Body", "Lens") for m in ob.data.materials):
            warm.objects.link(ob)
    for l in (front, *inner):
        l.light_linking.receiver_collection = warm
    gas = Points("Gas", 700, emitter("Gas", 1.6))
    gp = rng.uniform((-0.47, -0.38, MID - 0.24), (0.47, 0.38, MID + 0.24), (700, 3))
    gv = rng.normal(scale=0.008, size=(700, 3))
    gb = rng.uniform(0, 1, 700)

    w0, w1 = script.event("box", "water"), script.event("box", "copper")
    end = script.clock("box")[1]

    def update(t):
        phase[0].default_value = 0.35 * t
        g = 2.05 * float(ease(t, w0, w0 + 2.6))
        gates[0].location, gates[1].location = (-g, -0.03 * min(g, 1), 0), (g, -0.03 * min(g, 1), 0)
        k = float(ease(t, w1, w1 + 2.6))
        for s, hinge in doors:
            hinge.rotation_euler = (0, 0, s * 1.92 * k)
        for l in inner:                                       # the copper steps back when the gas appears
            l.data.energy = 7.5 * float(ease(t, w1 - 0.2, w1 + 2.4) * (1 - 0.86 * ease(t, c[1][1] + 0.4, c[2][0] + 2.2)))
        on = ease(t, c[2][0] + 0.7 + 1.2 * gb, c[2][0] + 1.7 + 1.2 * gb)
        col = np.ones((700, 4), np.float32)
        col[:, :3] = GOLD
        gas.set(gp + gv * t + 0.012 * np.sin(0.5 * t + gp[:, ::-1] * 9), 0.0034 * on + 1e-6, col)
        a, b, d = ease(t, -4, w1 + 1.6), ease(t, w1 + 0.2, c[1][1] + 0.8), ease(t, c[1][1] - 0.4, end + 2)
        eye = mix(mix(mix((-2.9, -9.6, 1.55), (-0.5, -5.9, 1.75), a), (0.22, -2.15, MID + 0.12), b), (0.24, -0.33, MID - 0.03), d)
        aim = mix(mix(mix((0.2, 0, 2.05), (0, 0, 1.75), a), (0, 0, MID), b), (0.12, 0.40, MID + 0.02), d)
        near = mix(mix(6.0, 2.0, b), 0.36, d)
        look(eye, aim, lens=mix(30, 34, b), focus=float(near), fstop=mix(4.0, 1.6, d))
    return update


# ---------------------------------------------------------------- the foil
def foil(cols, rows, seg=48, cut=True):
    """A GEM: copper on both faces, plastic between, holes in a honeycomb.

    Unit = distance between holes (0.14 mm). With cut, the first row is sliced
    through the middle of its holes so that we can look inside.
    """
    prof = [(0.250, 0.200), (0.250, 0.170), (0.235, 0.165), (0.190, 0.06), (0.185, 0.0), (0.190, -0.06), (0.235, -0.165), (0.250, -0.170), (0.250, -0.200)]
    verts, faces, slot = [], [], []
    m = len(prof) + 2
    base = 0
    for j in range(rows):
        half = cut and j == 0
        ang = np.linspace(0, np.pi, seg // 2 + 1) if half else np.arange(seg) * TAU / seg
        R = 0.5 / np.cos((ang + np.pi / 6) % (np.pi / 3) - np.pi / 6)
        pr = np.array([(None, prof[0][1]), *prof, (None, prof[-1][1])], object)
        rad = np.stack([R if p[0] is None else np.full(len(ang), p[0]) for p in pr], 1)
        z = np.tile(np.float64(pr[:, 1]), (len(ang), 1))
        cell = np.stack([rad * np.cos(ang)[:, None], rad * np.sin(ang)[:, None], z], -1).reshape(-1, 3)
        na = len(ang)
        fs, sl = [], []
        for a in range(na - 1 if half else na):
            b = (a + 1) % na
            for k in range(m - 1):
                fs.append((a * m + k, a * m + k + 1, b * m + k + 1, b * m + k))
                sl.append(0 if k in (0, 1, m - 3, m - 2) else 1)
        if half:
            for a in (0, na - 1):
                extra = len(cell)
                cell = np.concatenate([cell, [(0.5 * np.cos(ang[a]), 0, h) for _, h in prof]])
                for k in range(len(prof) - 1):
                    fs.append((a * m + k + 1, a * m + k + 2, extra + k + 1, extra + k))
                    sl.append(0 if k in (0, len(prof) - 2) else 1)
        fs, n = np.array(fs), len(cell)
        for i in range(cols):
            verts.append(cell + [i - (cols - 1) / 2 + 0.5 * (j % 2), j * math.sqrt(3) / 2, 0])
            faces.append(fs + base)
            slot.append(sl)
            base += n
    ob = mesh("Foil", np.concatenate(verts), np.concatenate(faces), smooth=False)
    ob.data.materials.append(copper("FoilCu", 0.30, 3))
    ob.data.materials.append(material("Kapton", lambda n: n("BsdfPrincipled", Base_Color=(0.75, 0.24, 0.035), Roughness=0.3, Subsurface_Weight=0.5,
                                                            Subsurface_Radius=(0.3, 0.1, 0.02), Subsurface_Scale=0.4, Transmission_Weight=0.25)))
    ob.data.polygons.foreach_set("material_index", np.concatenate(slot).astype(np.int32))
    ob.data.update()
    return ob


# ---------------------------------------------------------------- the struck atom
def recoil():
    """A blow from the right, a leap to the left, and a trail that falls intact."""
    new_scene(samples=40, bloom=(0.9, 0.7, 0.62))
    c = cues("recoil")
    world(lambda n: n("Background", n.ramp(n.math("MULTIPLY_ADD", n("SeparateXYZ", n("NewGeometry", out="Incoming"), out="Z"), -0.5, 0.5),
                                           (0.2, (0.010, 0.011, 0.016)), (0.9, (0.004, 0.006, 0.014))), 1.0))
    rng = np.random.default_rng(12)
    hit = script.event("recoil", "hit")
    P0 = np.array([1.35, 0.0, 0.10])
    # the path: straight at first, more and more deflected as it slows down
    K, L = 500, 3.5
    s = np.linspace(0, 1, K)
    bend = np.cumsum(rng.normal(size=(K, 2)) * (0.012 + 0.055 * s[:, None] ** 2), 0)
    d = unit(np.stack([-np.ones(K), 0.10 + bend[:, 0], 0.10 + bend[:, 1]], -1))
    path = P0 + np.cumsum(d, 0) * L / K

    def along(u):
        x = np.clip(u, 0, 1) * (K - 1)
        i = np.minimum(x.astype(int), K - 2)
        return path[i] + (path[i + 1] - path[i]) * (x - i)[:, None]

    def progress(t):
        """Fast leap, then slow motion, at rest when her sentence ends."""
        a = np.clip((t - hit) / (c[1][1] - 0.4 - hit), 0, 1)
        return 1 - (1 - a) ** 2.6
    n_gas = 420
    gas = Points("Gas", n_gas, atom("Gas", 2.6))
    gp = rng.uniform((-6.5, -3.2, -2.2), (5.5, 9, 4.2), (n_gas, 3))
    far = np.min(np.linalg.norm(gp[:, None] - path[None, ::20], axis=-1), 1)
    gp = np.where((far < 0.5)[:, None], gp + [0, 2.6, 0], gp)
    gv = rng.normal(scale=0.035, size=(n_gas, 3))
    hero = Points("Hero", 1, atom("Hero", 4.0))
    N = 1100
    trail = Points("Trail", N, emitter("Trail", 3.2))
    u = np.sort(rng.random(N) ** 1.18)                      # more electrons where the blow landed
    foot = along(u)
    off = rng.normal(scale=0.030, size=(N, 3))
    spread = rng.normal(scale=1.0, size=(N, 3))
    size = rng.uniform(0.0060, 0.0115, N)
    blow = Lines("Blow", 1, 40, additive("Blow", 6.0))
    came = unit(np.array([-1.0, 0.42, -0.10]))
    left = unit(np.array([-0.75, 0.9, -0.62]))
    m = 150
    wind = Lines("Wind", m, 10, additive("Wind", 1.5))
    wp = np.stack([rng.uniform(0, 16, m), rng.uniform(-2, 8, m), rng.uniform(-3, 4, m)], -1)
    ws, wl = rng.uniform(6, 9, m), rng.uniform(0.6, 1.5, m)
    f_ = 130
    field = Lines("Field", f_, 40, additive("Field", 0.9))
    fp = np.stack([rng.uniform(-6, 6, f_), rng.uniform(-1.5, 7, f_)], -1)
    fz = np.linspace(4.5, -2.75, 40)
    fph = rng.uniform(0, 1, f_)
    ground = foil(90, 60, 24, cut=False)
    ground.scale = (0.17,) * 3
    ground.location = (0, -4.0, -2.85)
    warm = light("AREA", (1.5, 6.0, 3.0), 0, (1.0, 0.72, 0.45), 5.0, target=(-0.5, 0.5, -2.85))
    cool = light("AREA", (-5, 4.0, 1.5), 0, (0.4, 0.65, 1.0), 3.0, target=(-0.5, 0, -2.85))
    flash = light("POINT", P0, 0, (0.6, 0.75, 1.0), 0.2)
    q = np.linspace(0, 1, 40)
    drift0 = c[3][0] - 0.1

    def update(t):
        p = progress(t)
        at = along(np.array([p]))[0]
        if t < hit:
            at = P0 + 0.03 * np.array([math.sin(0.9 * t), 0, math.cos(1.1 * t)]) * float(1 - ease(t, hit - 0.8, hit))
        gone = float(ease(t, c[1][1] - 0.2, c[2][0] + 0.8))
        hero.set(at[None], 0.078 * (1 - 0.45 * gone) * (1 + 0.8 * pulse(t, hit, 0.10)), (*GOLD, 1))
        flash.location, flash.data.energy = P0, 120 * pulse(t, hit, 0.12)
        fall = float(max(0, t - drift0) - 0.8 * (1 - math.exp(-max(0, t - drift0) / 0.8))) * 0.72
        near = np.exp(-((gp - at) ** 2).sum(1) / 0.25) * (1 - gone) * (t > hit)
        lum = (0.42 + 1.8 * near) * float(1 - 0.75 * ease(t, drift0, drift0 + 2.0))
        gas.set(gp + gv * t, 0.050, np.concatenate([np.array(GOLD) * lum[:, None], np.ones((n_gas, 1))], 1))
        # electrons
        age = np.clip((p - u) * 9, 0, 1) if t > hit else np.zeros(N)
        pop = 1 - (1 - age) ** 3
        pos = foot + off * pop[:, None] + 0.004 * np.sin(2.3 * t + spread * 4)
        pos = pos + spread * 0.020 * math.sqrt(max(fall, 0) / 2.2)
        pos[:, 2] -= fall
        fresh = np.exp(-(p - u) * 16) * (age > 0) * (1 - gone)
        col = np.concatenate([np.array(ELECTRON) * (0.85 + 2.4 * fresh)[:, None], np.ones((N, 1))], 1)
        trail.set(pos, size * pop + 1e-6, col)
        # the unseen visitor
        col = np.empty((1, 40, 4))
        col[..., :3] = DARK
        if t < hit:
            head, tail_, dirn = P0 - came * 15 * (hit - t), 1.8, came
            col[..., 3] = q ** 1.5 * float(ease(t, hit - 0.75, hit - 0.3))
        else:
            head, tail_, dirn = P0 + left * 8 * (t - hit), min(1.6, 8 * (t - hit)), left
            col[..., 3] = q ** 1.5 * float(1 - ease(t, hit + 0.1, hit + 0.9))
        blow.set((head - dirn * (tail_ * (1 - q))[:, None])[None], 0.010 * np.sin(np.pi * np.clip(q, 0.05, 0.97)) + 0.002, col)
        x0 = 6 - (wp[:, 0] + ws * t) % 16
        g = np.linspace(0, 1, 10)
        pw = np.stack([x0[:, None] + wl[:, None] * g, np.repeat(wp[:, 1:2], 10, 1), wp[:, 2:3] + 0.1 * g], -1)
        col = np.empty((m, 10, 4))
        col[..., :3], col[..., 3] = DARK, np.sin(np.pi * g ** 0.6) * 0.42 * float(1 - ease(t, hit + 0.3, hit + 2.0))
        wind.set(pw, 0.004, col)
        # the field that draws the trail down
        lev = float(ease(t, c[2][1] + 0.1, drift0 + 0.9))
        wave = np.exp(-(((fz[None] / 7.3 + 0.35 * t + fph[:, None]) % 1.0 - 0.5) / 0.16) ** 2)
        col = np.empty((f_, 40, 4))
        col[..., :3], col[..., 3] = (0.35, 0.62, 0.95), (0.05 + 0.32 * wave) * lev * np.sin(np.pi * np.linspace(0, 1, 40)) ** 0.5
        field.set(np.stack([np.repeat(fp[:, :1], 40, 1), np.repeat(fp[:, 1:], 40, 1), np.repeat(fz[None], f_, 0)], -1), 0.0045, col)
        warm.data.energy, cool.data.energy = 420 * lev, 170 * lev
        ground.hide_render = lev == 0
        # camera
        k1, k2, k3 = ease(t, hit - 0.3, hit + 2.6), ease(t, c[1][1] - 1.4, c[2][1]), ease(t, c[2][1] - 0.2, c[3][1] - 0.6)
        k0 = ease(t, -3, hit)
        eye = mix(mix(mix(mix((2.7, -3.6, 0.75), (2.2, -2.5, 0.42), k0), (-0.25, -4.1, 0.85), k1), (0.75, -1.05, 0.62), k2), (1.0, -5.2, 0.55), k3)
        aim = mix(mix(mix((1.1, 0, 0.12), (-0.35, 0, 0.30), k1), (-0.35, 0.05, 0.22), k2), (-0.35, 0.2, -1.05), k3)
        foc = mix(mix(P0, (-0.3, 0, 0.3), k1), mix((0.2, 0.0, 0.2), (-0.3, 0, -0.8), k3), k2)
        look(eye, aim, lens=36, focus=foc, fstop=0.9 if t < hit else float(mix(0.9, 1.6, k1)))
    return update


# ---------------------------------------------------------------- the avalanche
def avalanche():
    """One electron goes in, hundreds come out, and they shine."""
    new_scene("CYCLES", samples=40, bloom=(1.0, 0.6, 0.6))
    c = cues("avalanche")
    world(lambda n: n("Background", n.ramp(n.math("MULTIPLY_ADD", n("SeparateXYZ", n("NewGeometry", out="Incoming"), out="Z"), -0.5, 0.5),
                                           (0.3, (0.003, 0.003, 0.005)), (1.0, (0.05, 0.075, 0.12))), 0.8))
    foil(31, 26)
    rng = np.random.default_rng(8)
    light("AREA", (-7, 5, 7), 520, (1.0, 0.82, 0.62), 3.0, target=(0, 1, 0))
    light("AREA", (7, 9, 4), 380, (0.45, 0.65, 1.0), 3.0, target=(0, 2, 0))
    front = light("AREA", (1, -6, 3.0), 40, (0.9, 0.95, 1.0), 3.0, target=(0, 0, 0))
    # who falls where: a trail of electrons crossing the holes
    holes = [(i, 0) for i in (-3, -2, -1, 0, 1, 2, 3)] + [(i + 0.5 * (j % 2), j) for j in range(1, 7) for i in (-4, -3, -2, -1, 0, 1, 2, 3) if rng.random() < 0.42]
    holes = np.array([(x, j * math.sqrt(3) / 2) for x, j in holes])
    H = len(holes)
    big = c[0][0] + 2.9                                     # "sets off an avalanche"
    enter = np.where(np.arange(H) == 3, c[0][0] + 1.75, big - 0.15 + 0.17 * np.abs(holes[:, 0]) + 0.10 * holes[:, 1] + rng.uniform(0, 0.25, H))
    start = np.stack([holes[:, 0] + rng.uniform(-0.4, 0.4, H), holes[:, 1] + rng.uniform(-0.25, 0.25, H) * (holes[:, 1] > 0)], -1)
    G = 420
    born = 0.10 + 0.34 * np.clip(np.log(np.arange(1, G + 1)) / np.log(G), 0, 1)     # depth at which electron i is set free
    z_born = 0.20 - born
    lag = rng.random((H, G)) ** 1.6 * 0.75                   # late electrons trail behind: a drop, not a ball
    kick = rng.normal(size=(H, G, 3)) * [1, 1, 0.8]
    kick /= np.maximum(1, np.linalg.norm(kick, axis=-1, keepdims=True) / 1.7)
    kick[holes[:, 1] == 0, :, 1] = np.abs(kick[holes[:, 1] == 0, :, 1]) * 0.8 - 0.25   # the cut row stays in its half holes
    pts = Points("Electrons", H * G, emitter("Electrons", 4.0))
    lamps = [light("POINT", (x, max(y, 0.02), -0.02), 0, (1.0, 0.50, 0.16), 0.12) for x, y in holes]
    shine = script.event("avalanche", "shine")

    def height(s):
        """Height of an electron s seconds after it enters the hole (negative: before)."""
        return np.where(s < 0, 0.20 - 0.95 * s, np.where(s < 0.9, 0.20 - 0.45 * s, -0.205 - 0.45 * (1 - np.exp(0.9 - np.maximum(s, 0.9))) - 0.07 * (s - 0.9)))

    def update(t):
        s = t - enter
        z = height(s)[:, None]                                        # H,1
        pull = ease(1.15 - np.clip(z, 0.2, 1.4), 0.0, 0.9)
        axis = np.concatenate([start, np.zeros((H, 1))], 1)[:, None] * (1 - pull)[..., None] + np.concatenate([holes, np.zeros((H, 1))], 1)[:, None] * pull[..., None]
        free = np.clip((z_born[None] - z) / 0.10, 0, 1)               # H,G
        below = np.clip(-0.2 - z, 0, None)
        spread = 0.065 * free + 0.13 * np.sqrt(below) * (free > 0)
        pos = np.repeat(axis, G, 1) + kick * spread[..., None]
        pos[..., 2] += z + lag * below
        pos += 0.006 * np.sin(9 * t + kick * 7)
        alive = np.concatenate([np.ones((H, 1)), free[:, 1:]], 1)
        fade = 1
        rad = (0.0105 + 0.0125 * (np.arange(G) == 0) * (z > 0.05)) * alive * fade * (np.clip(3.2 - z, 0, 1) > 0)
        col = np.ones((H, G, 4), np.float32)
        lit = float(ease(t, shine - 0.5, shine + 0.5))
        col[..., :3] = mix(ELECTRON, (0.95, 0.37, 0.085), lit)
        pts.set(pos.reshape(-1, 3), rad.ravel() + 1e-6, col.reshape(-1, 4))
        glow_ = np.exp(-((s - 0.75) / 0.55) ** 2) * 0.35 + ease(s, 0.3, 1.0) * lit * (0.85 + 0.15 * np.sin(7 * t + np.arange(H)))
        for l, e in zip(lamps, glow_):
            l.data.energy = 3.0 * float(e)
        k, k2 = ease(t, -1, enter[3] + 1.0), ease(t, enter[3] + 0.4, script.clock("avalanche")[1] + 1)
        eye = mix(mix((1.6, -3.1, 1.75), (0.5, -2.7, 0.42), k), (-0.45, -4.3, 0.15), k2)
        aim = mix(mix((0.1, 0.4, 0.75), (0.0, 0.1, 0.02), k), (0, 0.3, -0.30), k2)
        look(eye, aim, lens=40, focus=(0, -0.02, 0) if t > 0.2 else (0, -0.02, 0.1), fstop=0.5)
        front.data.energy = 40 * (1 - 0.6 * lit)
    return update


# ---------------------------------------------------------------- the picture
def sensor(seed=5):
    """A simulated camera frame, 320 x 180 pixels: noise, and one short trail."""
    rng = np.random.default_rng(seed)
    h, w = 180, 320
    yy, xx = np.mgrid[0:h, 0:w]
    signal = np.zeros((h, w))
    head, n = np.array([174.0, 86.0]), 26
    for k in range(n):
        s = k / (n - 1)
        x, y = head + np.array([-34 * s, 8 * s + 5 * s ** 2.2])
        signal += (1.25 - 0.75 * s) * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * 4.1 ** 2))
    signal /= signal.max()
    signal = rng.poisson(signal * 70) / 70 + 0.04 * signal * rng.normal(size=(h, w))
    noise = 0.085 + 0.030 * rng.normal(size=(h, w)) + 0.10 * (rng.random((h, w)) > 0.9985)
    return np.clip(signal, 0, None), np.clip(noise, 0, None)


def photo():
    """A lens in the dark, then the picture, then a grain of sand beside it."""
    new_scene("CYCLES", samples=40, bloom=(1.1, 0.4, 0.55))
    c = cues("photo")
    world(lambda n: n("Background", (0.004, 0.005, 0.008), 1.0))
    click = script.event("photo", "click")
    # ---- the lens, looking at us
    black = principled("Black", (0.012, 0.012, 0.014), 0.38)
    satin = principled("Satin", (0.035, 0.035, 0.04), 0.22, 1.0)

    def lens(x, y):
        root = link("Lens", None)
        root.location, root.rotation_euler = (x, y, 0), (math.pi / 2, 0, 0)
        ridge = [(1.30 + 0.018 * (k % 2), -0.55 - 0.035 * k) for k in range(24)]
        parts = [lathe("Barrel", [(1.02, -0.25), (1.06, 0.05), (1.12, 0.12), (1.22, 0.12), (1.26, 0.06), (1.27, -0.5), *ridge, (1.30, -1.5), (1.5, -1.52), (1.5, -2.6), (0, -2.6)], black, 160)]
        parts += [lathe("Trim", [(1.225, 0.121), (1.245, 0.118), (1.255, 0.10)], satin, 160)]
        for k, (rr, z) in enumerate(((1.0, -0.30), (0.86, -0.62), (0.70, -0.92), (0.52, -1.2), (0.30, -1.42))):
            parts.append(lathe("Step", [(rr + 0.16, z + 0.12), (rr, z), (rr, z - 0.22)], black, 128))
        parts.append(lathe("Pupil", [(0.0, -1.75), (0.32, -1.75)], material("Void", lambda n: n("Emission", (0, 0, 0), 0.0)), 64))
        for rr, z, sag, tint in ((1.02, -0.02, 0.24, (0.62, 0.40, 1.0)), (0.88, -0.45, -0.16, (0.95, 0.72, 0.40)), (0.72, -0.78, 0.20, (1.0, 0.45, 0.25)), (0.50, -1.10, -0.10, (0.35, 0.55, 1.0))):
            q = np.linspace(0, 1, 30)
            coat = material("Coat", lambda n, tint=tint: n("MixShader", n.math("MULTIPLY_ADD", n("Fresnel", 1.5), 0.9, 0.025), n("BsdfTransparent", (0.97, 0.98, 1.0)), n("BsdfGlossy", tint, 0.012)))
            parts.append(lathe("Element", np.stack([rr * q, z + sag * (1 - q ** 2)], -1), coat, 128))
        for p in parts:
            p.parent = root
        return root
    lens(0, 0)
    lens(3.5, 1.2)
    lens(-3.5, 1.2)
    rim = light("AREA", (3.4, -0.6, 3.6), 520, (0.35, 0.55, 1.0), 1.6, target=(0, 0, 0))
    key = light("AREA", (-4.5, -5.0, 2.8), 0, (1.0, 0.86, 0.70), 1.8, target=(0, 0, 0))
    # the avalanche's light, mirrored in the glass
    spark_m = material("Spark", lambda n: n("Emission", (1.0, 0.42, 0.10), n("Value")))
    spark_level = next(x for x in spark_m.node_tree.nodes if x.type == "VALUE").outputs[0]
    tube("Spark", [(-0.9, -7.0, 1.3), (-0.2, -7.0, 1.5), (0.4, -7.0, 1.45)], [0.16, 0.22, 0.09], spark_m)

    # ---- the picture, on a light table far below
    D = -60.0
    signal, noise = sensor()
    tex_s, tex_n = image("Signal", np.repeat(signal[..., None], 3, 2)), image("Noise", np.repeat(noise[..., None], 3, 2))
    ctl = {}

    def screen(n):
        uv = n("TexCoord", out="UV")
        shift = n("CombineXYZ")
        ctl["shift"] = shift.node
        a = n("SeparateColor", n("TexImage", uv, image=tex_s, interpolation="Closest"))
        b = n("SeparateColor", n("TexImage", n("VectorMath", uv, shift, operation="ADD"), image=tex_n, interpolation="Closest"))
        gain, floor = n("Value"), n("Value")
        ctl["gain"], ctl["floor"] = gain, floor
        val = n.math("ADD", n.math("MULTIPLY", a, gain), n.math("MULTIPLY", b, floor))
        col = n.ramp(val, (0.0, (0.0, 0.0, 0.0)), (0.30, (0.085, 0.09, 0.105)), (1.0, (1.0, 0.95, 0.86)), interpolation="LINEAR")
        contact = n("MapRange", n("AmbientOcclusion", Distance=0.22, out="AO"), 0.25, 1.0, 0.10, 1.0)    # the grain's weight on the picture
        return n("AddShader", n("BsdfDiffuse", (0.05, 0.05, 0.055)), n("Emission", col, n.math("MULTIPLY", contact, 1.25)))
    plane("Picture", (3.2, 1.8), material("Picture", screen), (0, 0, D))
    box("Bench", (30, 30, 0.1), (0, 0, D - 0.056), principled("Bench", (0.012, 0.013, 0.016), 0.35))
    # a grain of sand
    v = sphere_dirs(1, np.random.default_rng(1))
    grain = sphere("Sand", 0.20, material("Quartz", lambda n: n("BsdfPrincipled", Base_Color=n.ramp(
        n("TexNoise", n("TexCoord", out="Object"), Scale=9.0, Detail=5), (0.35, (0.92, 0.60, 0.28)), (0.65, (1.0, 0.86, 0.62))), Roughness=n("MapRange", n("TexNoise", n("TexCoord", out="Object"), Scale=16.0, Detail=6), 0.35, 0.65, 0.30, 0.60),
        IOR=1.54, Subsurface_Weight=1.0, Subsurface_Radius=(0.12, 0.07, 0.035),
        Normal=n("Bump", 0.35, 0.01, None, n("TexNoise", n("TexCoord", out="Object"), Scale=22.0, Detail=8)))), seg=128)
    co = np.empty(len(grain.data.vertices) * 3, np.float32)
    grain.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    dirs = unit(co)
    rng = np.random.default_rng(21)
    r = np.full(len(co), 1.0)
    for f in sphere_dirs(16, rng):                       # knocked flat on many sides, like real sand
        cutd = rng.uniform(0.74, 0.95)
        r = np.minimum(r, cutd / np.maximum(dirs @ f, 1e-3))
    r += 0.02 * np.sin(dirs @ np.array([7, 3, 5])) + 0.012 * np.sin(dirs @ np.array([-11, 14, 8]))
    co = dirs * (0.20 * r)[:, None] * [1.12, 0.86, 0.80]
    grain.data.vertices.foreach_set("co", np.float32(co).ravel())
    grain.data.update()
    low = float(co[:, 2].min())
    spot = light("AREA", (-1.6, 1.4, D + 2.0), 0, (1.0, 0.86, 0.66), 0.5, target=(0.1, -0.2, D))
    side = light("AREA", (-0.4, -2.2, D + 1.1), 0, (0.75, 0.84, 1.0), 1.0, target=(0.5, 0, D))
    land = script.event("photo", "land")
    rest = np.array([0.50, -0.10, D - low - 0.004])
    rng2 = np.random.default_rng(6)
    end = script.clock("photo")[1]

    def update(t):
        grain.hide_render = t < click + 1
        if t < click:
            k = ease(t, -1.5, click + 0.6)
            key.data.energy = 170 * float(ease(t, 0.2, 2.2))
            key.location = mix((-6.5, -5.0, 2.0), (-2.6, -5.6, 3.6), ease(t, 0, click))
            spark_level.default_value = 14 * float(ease(t, click - 1.0, click - 0.25))
            look(mix((2.0, -5.6, 0.75), (0.12, -2.5, 0.08), k ** 1.3), (0, 0, 0), lens=mix(42, 38, k), focus=float(mix(5.6, 2.45, k)), fstop=0.35)
            return
        s = t - click
        key.data.energy = rim.data.energy = 0
        px, py = rng2.integers(0, 320), rng2.integers(0, 180)
        ctl["shift"].inputs[0].default_value, ctl["shift"].inputs[1].default_value = px / 320, py / 180
        ctl["gain"].default_value = 0.95 * float(ease(s, 0.15, 2.4))
        ctl["floor"].default_value = float(ease(s, 0.0, 0.5))
        k, k2 = ease(s, 0, 4.2), ease(t, c[2][0] - 0.5, land + 0.2)
        table = float(ease(t, c[2][0] - 0.3, land - 0.3))
        spot.data.energy, side.data.energy = 120 * table, 40 * table
        fall = land - t
        z = 4.9 * max(fall, 0) ** 2 * 0.9 + 0.05 * abs(math.sin(11 * max(-fall, 0))) * math.exp(-7 * max(-fall, 0))
        grain.location = rest + [0, 0, z]
        spin = float(ease(-fall, -0.8, 0.35))
        grain.rotation_euler = (2.6 * (1 - spin), 1.9 * (1 - spin), 0.6 - 1.1 * (1 - spin))
        eye = mix(mix((0.0, -0.01, 3.0), (0.0, -0.01, 1.9), k), (0.12, -1.30, 1.02), k2) + [0, 0, D]
        aim = mix((0, 0, 0), (0.12, -0.03, 0.03), k2) + [0, 0, D]
        drift = 0.05 * float(ease(t, land, end + 2))
        look(eye + np.array([0, drift, -drift]), aim, lens=38, focus=(0.0, 0.0, D), fstop=mix(8.0, 3.2, k2))
    return update


SHOTS = dict(box=the_box, recoil=recoil, avalanche=avalanche, photo=photo)
if __name__ == "__main__":
    run(SHOTS)

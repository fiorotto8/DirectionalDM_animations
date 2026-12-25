"""Outdoor shots: the tree that opens and closes the film, the bicycle ride,
the Swan crossing the sky and the way down into the mountain."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kit import *  # noqa: F403,E402

FPS = script.FPS  # noqa: F405

LATITUDE = math.radians(42.4)  # Gran Sasso

# Right ascension (hours) and declination (degrees), magnitude: J2000
CYGNUS = dict(deneb=(20.690, 45.28, 1.25), sadr=(20.370, 40.26, 2.2), gienah=(20.770, 33.97, 2.5),
              delta=(19.750, 45.13, 2.9), albireo=(19.512, 27.96, 3.1), eta=(19.938, 35.08, 3.9),
              zeta=(21.216, 30.23, 3.2), iota=(19.495, 51.73, 3.8), kappa=(19.285, 53.37, 3.8))
SWAN = [("deneb", "sadr"), ("sadr", "eta"), ("eta", "albireo"), ("sadr", "delta"), ("delta", "iota"),
        ("iota", "kappa"), ("sadr", "gienah"), ("gienah", "zeta")]
NEIGHBOURS = [(18.616, 38.78, 0.03), (19.846, 8.87, 0.77), (17.582, 12.56, 2.1), (18.982, 32.69, 3.2),
              (18.835, 33.36, 3.5), (21.309, 62.59, 2.4), (17.943, 51.49, 2.2), (22.717, 30.22, 2.9),
              (23.063, 15.21, 2.5), (0.140, 29.09, 2.1), (23.063, 28.08, 2.4), (0.675, 56.54, 2.2),
              (0.153, 59.15, 2.3), (0.945, 60.72, 2.5), (19.771, 10.61, 2.7), (15.578, 26.71, 2.2)]
APEX = (21.20, 48.3)  # where the Sun is heading: galactic longitude 90, latitude 0


def radec(ra, dec):
    a, d = np.radians(np.asarray(ra) * 15), np.radians(dec)
    return np.stack([np.cos(d) * np.cos(a), np.cos(d) * np.sin(a), np.sin(d)], -1)


def sky_matrix(sidereal, azimuth):
    """Equatorial frame to a scene where +y is the compass azimuth and z is up."""
    th, ph, az = math.radians(sidereal * 15), LATITUDE, math.radians(azimuth)
    c, s = math.cos, math.sin
    enu = np.array([[-s(th), c(th), 0], [-s(ph) * c(th), -s(ph) * s(th), c(ph)],
                    [c(ph) * c(th), c(ph) * s(th), s(ph)]])
    return np.array([[c(az), -s(az), 0], [s(az), c(az), 0], [0, 0, 1]]) @ enu


GAL = np.array([[-0.0548755604, -0.8734370902, -0.4838350155],
                [0.4941094279, -0.4448296300, 0.7469822445],
                [-0.8676661490, -0.1980763734, 0.4559837762]])


def milky_way(w=4096):
    h = w // 2
    lon = (np.arange(w) + 0.5) / w * TAU
    lat = ((np.arange(h) + 0.5) / h - 0.5) * np.pi
    e = np.stack([np.cos(lat)[:, None] * np.cos(lon), np.cos(lat)[:, None] * np.sin(lon),
                  np.repeat(np.sin(lat)[:, None], w, 1)], -1)
    g = e @ GAL.T
    b = np.degrees(np.arcsin(np.clip(g[..., 2], -1, 1)))
    toward = np.clip(g[..., 0], -1, 1)  # 1 at the galactic centre
    n1, n2 = fbm((h, w), 8, 3, tile=True, gain=0.55, base=4), fbm((h, w), 9, 5, tile=True, gain=0.66, base=8)
    n3 = fbm((h, w), 7, 9, tile=True, gain=0.7, base=24)
    width = 5.5 + 5 * np.clip(toward, 0, 1)
    band = np.exp(-(np.abs(b + (n1 - 0.5) * 12) / width) ** 1.15) * (0.6 + 0.8 * (toward + 1) / 2)
    band *= np.clip(0.15 + 3.2 * (n2 - 0.33), 0.1, 2.2) * (0.55 + 0.9 * n3)
    rift = np.exp(-((b - 1.0 + (n1 - 0.5) * 18) / 3.2) ** 2) * np.clip((toward + 0.45) * 1.5, 0, 1)
    band *= 1 - 0.92 * rift * np.clip((n3 + n2 - 0.80) * 4, 0, 1)
    warm = np.clip(np.exp(-(b / 7) ** 2) * (toward + 0.4), 0, 1)[..., None]
    color = np.array([0.55, 0.68, 1.0]) * (1 - warm) + np.array([1.0, 0.80, 0.62]) * warm
    return np.clip(band, 0, None)[..., None] * color


class Sky:
    """Star dome in equatorial coordinates, with the real Cygnus on it."""
    R = 3000.0

    def __init__(self, stars=9000, band=0.10, brightness=1.0, trails=False):
        rng = np.random.default_rng(7)
        d = sphere_dirs(stars * 4, rng)
        keep = rng.random(len(d)) < 0.22 + 0.78 * np.exp(-(np.degrees(np.arcsin(d @ GAL[2])) / 16) ** 2)
        d = d[keep][:stars]
        mag = 6.3 - rng.exponential(0.85, len(d))
        named = np.array([*CYGNUS.values(), *NEIGHBOURS])
        real = radec(named[:, 0], named[:, 1])
        far = (d @ real.T).max(1) < math.cos(math.radians(1.2))
        self.dirs = np.concatenate([real, d[far]])
        self.mag = np.concatenate([named[:, 2], np.maximum(mag[far], 3.3)])
        flux = 10 ** (-0.4 * (self.mag - 3.0))
        tint = rng.random(len(self.mag))[:, None]
        color = np.where(tint < 0.3, [1, 0.82, 0.62], np.where(tint < 0.55, [1, 0.96, 0.9], [0.72, 0.83, 1]))
        self.size = self.R * np.radians(0.030 + 0.030 * np.clip(flux, 0, 6) ** 0.5)
        self.color = color * (brightness * (0.35 + 5.0 * np.clip(flux, 0, 5) ** 0.6))[:, None]
        self.stars = Points("Stars", len(self.dirs), emitter("Star", 1.0))
        self.stars.set(self.dirs * self.R, self.size, self.color)
        tex = image("MilkyWay", cached("milky_way", lambda: [milky_way()])[0])
        lon, lat = np.linspace(0, TAU, 129), np.linspace(-np.pi / 2, np.pi / 2, 65)
        v = np.stack([np.cos(lat)[:, None] * np.cos(lon), np.cos(lat)[:, None] * np.sin(lon),
                      np.repeat(np.sin(lat)[:, None], 129, 1)], -1).reshape(-1, 3) * self.R * 1.05
        i, j = np.meshgrid(np.arange(64), np.arange(128), indexing="ij")
        f = np.stack([i * 129 + j, i * 129 + j + 1, (i + 1) * 129 + j + 1, (i + 1) * 129 + j], -1).reshape(-1, 4)

        def surface(n):
            t = n("TexImage", n("TexCoord", out="UV"), image=tex)
            z = n("SeparateXYZ", n("VectorMath", n("NewGeometry", out="Position"), operation="NORMALIZE"), out="Z")
            self.band = n("Value")
            self.band.default_value = band
            haze = n("MapRange", z, 0.02, 0.36, 0.0, self.band, interpolation_type="SMOOTHSTEP")
            return n("AddShader", n("BsdfTransparent"), n("Emission", t, haze))
        self.dome = mesh("Dome", v, f, material("Dome", surface, surface_render_method="BLENDED"))
        self.dome.visible_shadow = False
        uv = self.dome.data.uv_layers.new(name="UV")
        loops = np.empty(len(self.dome.data.loops), np.int32)
        self.dome.data.loops.foreach_get("vertex_index", loops)
        uv.data.foreach_set("uv", np.stack([(loops % 129) / 128, (loops // 129) / 64], -1).astype(np.float32).ravel())
        self.trails = Lines("Trails", len(self.dirs), 12, additive("Trail", 1.0)) if trails else None
        self.m, self.fade = np.eye(3), 1.0

    def turn(self, sidereal, azimuth, trail=0.0):
        """trail: hours of motion drawn behind every star."""
        self.m = sky_matrix(sidereal, azimuth)
        m4 = Matrix(np.pad(self.m, (0, 1)).tolist())
        m4[3][3] = 1
        self.stars.ob.matrix_world = self.dome.matrix_world = m4
        up = (self.dirs @ self.m.T)[:, 2]
        self.stars.set(col=np.column_stack([self.color, np.clip(up / 0.30, 0.05, 1) * self.fade]))
        if self.trails:
            k = np.linspace(0, 1, 12)
            pos = np.stack([(self.dirs @ sky_matrix(sidereal - trail * x, azimuth).T) for x in k], 1) * self.R
            col = np.empty((*pos.shape[:2], 4))
            col[..., :3] = self.color[:, None]
            col[..., 3] = (1 - k) ** 1.5 * min(1, trail * 4) * 0.075
            self.trails.set(pos, self.size[:, None] * 0.55, col)

    def at(self, ra, dec):
        return radec(ra, dec) @ self.m.T


def horizon(*stops, strength=1.0):
    """World gradient: (sine of the altitude, colour) stops."""
    def build(n):
        z = n("SeparateXYZ", n("NewGeometry", out="Incoming"), out="Z")
        return n("Background", n.ramp(n.math("ABSOLUTE", z), *stops, interpolation="B_SPLINE"), strength)
    return world(build)


# ---------------------------------------------------------------- the tree
def grow(seed=4, base=4.7, reach=2.2, step=0.16):
    """Space colonisation: branches grow towards free points in the crown."""
    rng = np.random.default_rng(seed)
    lobes = np.array([(0, 0, 0.5, 1.9), (-1.7, 0.3, -0.3, 1.5), (1.9, -0.2, -0.1, 1.55), (0.6, 0.9, 1.7, 1.35),
                      (-0.9, -0.8, 1.2, 1.3), (2.6, 0.6, -0.9, 0.9), (-2.6, -0.3, -1.0, 0.9), (0.2, -1.5, -0.4, 1.2)])
    pick = rng.integers(0, len(lobes), 2600)
    p = lobes[pick, :3] + sphere_dirs(2600, rng) * (rng.random((2600, 1)) ** 0.4) * lobes[pick, 3:] * [1, 1, 0.8]
    p += [0.15, 0, base]
    nodes = [np.array([0.0, 0, 0])]
    parent = [-1]
    while nodes[-1][2] < 1.9:
        z = nodes[-1][2]
        parent.append(len(nodes) - 1)
        nodes.append(nodes[-1] + unit([0.10 * math.sin(z * 2.2), 0.06 * math.cos(z * 3), 1.0]) * step)
    for _ in range(140):
        x = np.array(nodes)
        d2 = ((p[:, None] - x[None]) ** 2).sum(-1)
        near = d2.argmin(1)
        dist = np.sqrt(d2[np.arange(len(p)), near])
        p, near, dist = p[dist > 0.28], near[dist > 0.28], dist[dist > 0.28]
        ok = dist < (reach if len(nodes) > 60 else 9)
        if not ok.any():
            break
        for i in np.unique(near[ok]):
            pull = unit(p[ok & (near == i)] - x[i]).sum(0)
            q = x[i] + unit(pull + rng.normal(scale=0.35, size=3) + [0, 0, 0.1]) * step
            if ((x - q) ** 2).sum(1).min() > (0.5 * step) ** 2:
                nodes.append(q)
                parent.append(i)
    return np.array(nodes), np.array(parent)


class Tree:
    WIND = np.array([-1.0, 0.12, 0.05])  # it blows from the right, where the Swan is

    def __init__(self, leaves=26000, bark=None, leaf=None, size=0.15):
        x, parent = cached("tree", grow)
        n = len(x)
        weight = np.ones(n)
        for i in range(n - 1, 0, -1):
            weight[parent[i]] += weight[i]
        kids = np.bincount(parent[1:], minlength=n)
        r = 0.0058 * weight ** 0.49
        r[:5] *= [1.7, 1.45, 1.25, 1.12, 1.05]
        self.x, self.parent = x, parent
        self.sides = 7
        self.r = np.stack([r[parent[1:]].clip(max=r[1:] * 1.35), r[1:]], 1)
        s, m = self.sides, n - 1
        j = np.arange(s)
        quad = np.stack([j, (j + 1) % s, (j + 1) % s + s, j + s], -1)
        self.bark = mesh("Branches", np.zeros((m * 2 * s, 3)), (np.arange(m)[:, None, None] * 2 * s + quad).reshape(-1, 4), bark)
        rng = np.random.default_rng(11)
        outer = np.flatnonzero((weight < 14) & (x[:, 2] > 2.2))
        pick = rng.choice(outer, leaves)
        self.p = x[pick] + rng.normal(scale=0.13, size=(leaves, 3))
        out = unit(self.p - [0.25, 0, 4.2])
        self.a = unit(out * 0.7 + rng.normal(scale=0.7, size=(leaves, 3)) + [0, 0, -0.55])
        self.nrm = rng.normal(size=(leaves, 3))
        self.size = size * rng.uniform(0.6, 1.25, leaves)
        self.phase = rng.uniform(0, TAU, (leaves, 2))
        self.rate = rng.uniform(5, 11, leaves)
        self.n = leaves
        rib = [(0, 0, 0), (0.14, 0, -0.01), (0.34, 0, 0), (0.56, 0, 0), (0.80, 0, -0.03), (1.08, 0, -0.12)]
        edge = [(0.14, 0.13, 0.03), (0.34, 0.245, 0.06), (0.56, 0.26, 0.06), (0.80, 0.155, 0.01)]
        self.outline = np.array(rib + edge + [(x_, -y_, z_) for x_, y_, z_ in edge])
        self.m = len(self.outline)
        half = [(0, 1, 6), (1, 2, 7, 6), (2, 3, 8, 7), (3, 4, 9, 8), (4, 5, 9)]
        other = [tuple(q + 4 if q > 5 else q for q in p_)[::-1] for p_ in half]
        f = [tuple(q + i * self.m for q in p_) for i in range(leaves) for p_ in half + other]
        self.ob = mesh("Leaves", np.zeros((leaves * self.m, 3)), f, leaf)
        self.ob.data.attributes.new("col", "FLOAT_COLOR", "POINT")
        shade = rng.uniform(0.55, 1.2, (leaves, 1)) * np.array([1, 1, 1]) * np.array([1, 1, 1])
        shade[:, 0] *= rng.uniform(0.8, 1.35, leaves)
        self.shade = shade
        self.color(np.concatenate([shade, np.zeros((leaves, 1))], 1))

    def color(self, rgba):
        self.ob.data.attributes["col"].data.foreach_set("color", np.repeat(np.float32(rgba), self.m, 0).ravel())

    @staticmethod
    def gust(t, p, strength):
        s = t * 1.1 + p[:, 0] * 0.22 + p[:, 1] * 0.1
        return strength * (0.62 + 0.25 * np.sin(s) + 0.17 * np.sin(2.3 * s + 1.3) + 0.10 * np.sin(5.1 * s + p[:, 2]))

    def sway(self, p, t, strength):
        g = self.gust(t, p, strength)
        h = np.clip(p[:, 2] / 7, 0, 1.2) ** 2
        return p + (g * h * 0.42)[:, None] * self.WIND + (0.04 * strength * h * np.sin(3.1 * t + p[:, 2] * 2))[:, None] * [0, 1, 0]

    def update(self, t, strength=0.5, lean=None, size=1.0, free=None):
        """lean: per-leaf 0..1 turn into the wind. free: positions of leaves blown away."""
        x = self.sway(self.x, t, strength)
        a, b = x[self.parent[1:]], x[1:]
        d = unit(b - a)
        u = unit(np.cross(d, [0.0, 1.0, 0.0]) + 1e-9)
        w = np.cross(d, u)
        th = np.arange(self.sides) * TAU / self.sides
        ring = np.cos(th)[None, :, None] * u[:, None] + np.sin(th)[None, :, None] * w[:, None]
        v = np.stack([a[:, None] + ring * self.r[:, :1, None], b[:, None] + ring * self.r[:, 1:, None]], 1)
        self.bark.data.vertices.foreach_set("co", np.float32(v).ravel())
        self.bark.data.update()
        p = self.sway(self.p, t, strength)
        g = self.gust(t, p, strength)
        flutter = np.sin(self.rate * t + self.phase[:, 0]) * (0.10 + 0.55 * g)
        w = np.clip(0.95 * g if lean is None else lean, 0, 1)[:, None]
        axis = unit(self.a * (1 - w) + self.WIND * w * 1.25 + (flutter * 0.45)[:, None] * [0.2, 0.6, 1.0])
        nrm = self.nrm + (np.cos(self.rate * 0.83 * t + self.phase[:, 1]) * (0.2 + g))[:, None] * [0.5, 1, 0.4]
        if free is not None:
            idx, pos, tumble = free
            p[idx], axis[idx], nrm[idx] = pos, unit(tumble[0]), tumble[1]
        side = unit(np.cross(axis, nrm))
        up = np.cross(side, axis)
        o = self.outline[None] * (self.size * size)[:, None, None]
        v = p[:, None] + o[..., :1] * axis[:, None] + o[..., 1:2] * side[:, None] + o[..., 2:] * up[:, None]
        self.ob.data.vertices.foreach_set("co", np.float32(v).ravel())
        self.ob.data.update()


class Loose:
    """Leaves torn off the crown, carried across the frame."""

    def __init__(self, tree, n, t0, t1, seed=1, speed=4.2):
        rng = np.random.default_rng(seed)
        self.tree, self.idx = tree, rng.choice(tree.n, n, replace=False)
        self.t0 = np.sort(rng.uniform(t0, t1, n))
        self.v = tree.WIND * speed * rng.uniform(0.7, 1.35, (n, 1)) + rng.normal(scale=0.35, size=(n, 3))
        self.ph, self.w = rng.uniform(0, TAU, (n, 3)), rng.uniform(2, 6, (n, 1))

    def at(self, t, strength):
        s = np.clip(t - self.t0, 0, None)[:, None]
        go = s[:, 0] > 0
        idx, s, v, ph, w = self.idx[go], s[go], self.v[go], self.ph[go], self.w[go]
        p0 = self.tree.sway(self.tree.p[idx], t, strength)
        pos = p0 + v * (s + 0.25 * (np.exp(-3 * s) - 1)) + 0.28 * np.sin(1.7 * s * [1, 1.3, 1.9] + ph) - [0, 0, 0.16] * s ** 1.4
        pos[:, 2] = np.maximum(pos[:, 2], 0.15 + 0.1 * np.sin(ph[:, 0]))
        return idx, pos, (np.sin(w * s + ph), np.cos(w * 0.8 * s + ph + 1))


def hill(x, y):
    return -0.0105 * (x ** 2 + (0.8 * y) ** 2) + 0.10 * np.sin(x * 0.5 + 1) * np.sin(y * 0.37) + 0.05 * np.sin(1.3 * x + y)


def ground(mat, extent=90, n=240):
    s = np.linspace(-1, 1, n)
    s = np.sign(s) * np.abs(s) ** 1.8 * extent
    x, y = np.meshgrid(s, s, indexing="ij")
    v = np.stack([x, y, hill(x, y)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij")
    return mesh("Ground", v, np.stack([i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1], -1).reshape(-1, 4), mat)


class Grass:
    def __init__(self, n, where, mat, height=0.38, seed=2, width=0.006, tint=((0.10, 0.17, 0.05), (0.30, 0.36, 0.12))):
        """where(rng, n) gives the x, y of the roots."""
        rng = np.random.default_rng(seed)
        self.x, self.y = where(rng, n)
        self.root = np.stack([self.x, self.y, hill(self.x, self.y) - 0.02], -1)
        self.h = height * rng.uniform(0.45, 1.25, n) * (0.75 + 0.5 * np.sin(self.x * 0.9) * np.sin(self.y * 0.7 + 1))
        self.bend = rng.normal(scale=0.35, size=(n, 2))
        self.ph = rng.uniform(0, TAU, n)
        self.lines = Lines("Grass", n, 4, mat)
        k = np.linspace(0, 1, 4)
        mixc = np.clip(k[None] * rng.uniform(0.5, 1.4, (n, 1)), 0, 1)[..., None]
        col = np.array(tint[0]) * (1 - mixc) + np.array(tint[1]) * mixc
        self.lines.set(radius=width * (1 - 0.85 * k), col=np.concatenate([col, np.ones((n, 4, 1))], -1))

    def update(self, t, strength):
        k = np.linspace(0, 1, 4)[None, :]
        g = strength * (0.5 + 0.5 * np.sin(1.6 * t + self.x * 0.35 + 0.2 * self.y)) + 0.12 * strength * np.sin(5 * t + self.ph)
        dx = (self.bend[:, 0] - 1.1 * g)[:, None] * k ** 2 * self.h[:, None]
        dy = self.bend[:, 1][:, None] * k ** 2 * self.h[:, None]
        dz = k * self.h[:, None] * (1 - 0.25 * np.abs(g)[:, None] * k)
        self.lines.set(self.root[:, None] + np.stack([dx, dy, dz], -1))


def foliage(name, color, light=1.0, glow=0.0):
    """Leaf shader: 'col' rgb tints it, alpha is how much it shines."""
    def build(n):
        col = n("Attribute", attribute_name="col", out="Color")
        a = n("Attribute", attribute_name="col", out="Alpha")
        base = n.blend(1.0, col, color, "MULTIPLY")
        surf = n("MixShader", 0.45, n("BsdfPrincipled", Base_Color=base, Roughness=0.45),
                 n("BsdfTranslucent", n.blend(1.0, base, (1.3 * light, 1.5 * light, 0.6 * light), "MULTIPLY")))
        return n("AddShader", surf, n("Emission", GOLD, n.math("MULTIPLY", a, glow)))
    return material(name, build)


NIGHT = [(0.0, (0.30, 0.13, 0.05)), (0.05, (0.13, 0.085, 0.075)), (0.13, (0.030, 0.062, 0.10)),
         (0.32, (0.008, 0.022, 0.050)), (0.8, (0.002, 0.006, 0.018))]


def night_set(sidereal=2.8, azimuth=287, band=0.22):
    horizon(*NIGHT)
    sky = Sky(band=band, stars=13000)
    sky.turn(sidereal, azimuth)
    bark = principled("Bark", (0.05, 0.036, 0.028), 0.9)
    tree = Tree(bark=bark, leaf=foliage("Leaf", (0.12, 0.20, 0.07), glow=9.0))
    ground(principled("Soil", (0.012, 0.018, 0.010), 1.0))

    def roots(rng, n):
        y = -17 + 24 * rng.random(n) ** 1.5
        return rng.uniform(-1, 1, n) * (4 + 0.62 * (y + 21)), y
    grass = Grass(90000, roots, principled("Grass", (0.05, 0.08, 0.03), 0.6))
    # moon behind the tree on the right, a soft breath of blue from the front
    light("SUN", (0, 0, 10), 2.2, (0.62, 0.78, 1.0), math.radians(1.0), target=(-5, -8, 6.0))
    light("AREA", (6, -26, 9), 260, (0.35, 0.55, 1.0), 14, target=(0, 0, 3), use_shadow=False)
    return sky, tree, grass


def tree():
    new_scene(samples=40, bloom=(0.9, 0.35, 0.5))
    c = cues("tree")
    sky, tr, grass = night_set()
    loose = Loose(tr, 70, 1.0, 22)

    def update(t):
        k = ease(t, -2, 27)
        wind = 0.42 + 0.16 * math.sin(0.55 * t) + 0.25 * pulse(t, c[1][0], 2.5) * ease(t, c[1][0], c[1][0] + 0.8)
        tr.update(t, wind, free=loose.at(t, wind))
        grass.update(t, wind)
        sky.turn(2.8 + 0.010 * t, 287)
        look((mix(1.0, 2.6, k), mix(-15.0, -20.0, k), mix(0.15, 0.35, k)),
             (mix(1.8, 4.6, k), 0, mix(3.6, 5.6, ease(t, c[2][0] - 2, 27))), lens=mix(38, 30, k))
    return update


def leaves():
    """Every shining leaf is one recoil: the lean only shows when there are many."""
    new_scene(samples=40, bloom=(0.9, 0.55, 0.55))
    c = cues("leaves")
    sky, tr, grass = night_set()
    rng = np.random.default_rng(5)
    front = np.flatnonzero((tr.p[:, 1] < 0.4) & (np.linalg.norm(tr.a[:, [0, 2]], axis=1) > 0.6))
    lit = rng.choice(front, 130, replace=False)
    hero = lit[np.argmin(np.linalg.norm(tr.p[lit] - [2.0, -1.6, 4.0], axis=1))]
    lit = np.concatenate([[hero], lit[lit != hero]])
    on = np.concatenate([[-9.0], np.sort(c[0][1] - 0.6 + (c[1][1] - c[0][1] + 0.9) * rng.random(len(lit) - 1) ** 0.62)])
    turn = rng.uniform(0, 0.9, len(lit))
    size = np.ones(tr.n)
    loose = Loose(tr, 260, c[2][0] - 0.2, c[2][1] + 2.6, seed=3, speed=5.0)
    wander = rng.uniform(0, TAU, (len(lit), 3))
    tr.a[hero], tr.nrm[hero] = unit([-0.75, 0.05, 0.35]), np.array([0.3, -3.0, 1.0])
    rest = tr.a[lit].copy()
    lamp = light("POINT", tr.p[hero] + [-0.05, -0.16, 0.03], 0.0, GOLD, 0.06)
    gust0, gust1 = c[2][0] - 0.3, c[3][0] - 0.6

    def update(t):
        blow = ease(t, c[1][0], gust0) * 0.30 + ease(t, gust0, gust0 + 1.2) * 0.75
        calm = ease(t, gust1, gust1 + 3.5)
        wind = mix(0.10 + blow, 0.16, calm)
        glow = ease(t, on, on + 0.5) * (1 - ease(t, c[3][0] - 0.8, c[3][1] + 1.0))
        rgba = np.concatenate([tr.shade, np.zeros((tr.n, 1))], 1)
        rgba[lit, 3] = glow * (0.8 + 0.2 * np.sin(3 * t + wander[:, 0])) * mix(0.16, 1.0, ease(t, c[0][1] - 1.2, c[1][1]))
        tr.color(rgba)
        jitter = np.sin(np.array([1.1, 1.7, 1.3]) * t + wander) * 0.9
        tr.a[lit] = unit(rest + jitter * (1 - ease(t, c[1][0], gust0)))
        size[lit] = 1 + 1.0 * glow * ease(t, c[0][1] - 0.6, c[1][1])
        lean = np.clip(tr.gust(t, tr.p, wind) * 0.95, 0, 1)
        lean[lit] = np.clip(ease(t, c[1][0] + 0.6 + turn, c[1][1] + 0.4 + turn) * 0.93, 0, 1) * (1 - calm) + 0.1 * calm
        tr.update(t, wind, lean=lean, size=size, free=loose.at(t, wind))
        grass.update(t, wind)
        sky.turn(2.9 + 0.012 * t, 287)
        p = tr.p[hero]
        lamp.data.energy = 1.6 * (1 - ease(t, c[0][1] - 1.0, c[0][1] + 1.5))
        k, k2 = ease(t, c[0][1] - 1.2, c[1][1] + 0.3), ease(t, c[2][1], c[4][1])
        eye = mix(p + [0.25, -1.9, -0.25], mix([2.4, -17.5, 0.3], [2.6, -20.0, 0.35], k2), k)
        aim = mix(p + [0.12, 0, 0.02], mix([3.3, 0, 4.4], [4.6, 0, 5.5], k2), k)
        look(eye, aim, lens=mix(50, mix(33, 30, k2), k), focus=p if k < 0.5 else None, fstop=mix(1.4, 12, ease(k, 0, 0.5)))
    return update


DAWN = [(0.0, (1.05, 0.50, 0.20)), (0.06, (0.62, 0.32, 0.22)), (0.17, (0.17, 0.19, 0.28)),
        (0.40, (0.045, 0.085, 0.17)), (0.9, (0.015, 0.035, 0.09))]


def dawn():
    """The night of the leaves turns into morning; the sun comes from the side of the wind."""
    new_scene(samples=40, bloom=(0.9, 0.3, 0.5))
    sun = unit([6.0, 9.0, 1.4])

    def air(n):
        air.day = n("Value")
        into = n("NewGeometry", out="Incoming")
        z = n.math("ABSOLUTE", n("SeparateXYZ", into, out="Z"))
        color = n.blend(air.day, n.ramp(z, *NIGHT, interpolation="B_SPLINE"), n.ramp(z, *DAWN, interpolation="B_SPLINE"))
        near = n.math("MAXIMUM", n("VectorMath", into, tuple(-sun), operation="DOT_PRODUCT", out="Value"), 0.0)
        glow = n.math("MULTIPLY", n.math("POWER", near, 170.0), n.math("POWER", air.day, 2.0))
        return n("Background", n.blend(glow, color, (1.0, 0.46, 0.13), "ADD"), 1.0)
    world(air)
    sky = Sky(band=0.22, stars=13000)
    tr = Tree(bark=principled("Bark", (0.07, 0.05, 0.036), 0.9), leaf=foliage("Leaf", (0.16, 0.24, 0.07), light=1.6))
    ground(principled("Soil", (0.03, 0.03, 0.015), 1.0))

    def roots(rng, n):
        y = -20 + 27 * rng.random(n) ** 1.5
        return rng.uniform(-1, 1, n) * (4 + 0.62 * (y + 24)), y
    grass = Grass(90000, roots, principled("Grass", (0.10, 0.12, 0.04), 0.5))
    moon = light("SUN", (0, 0, 10), 0, (0.62, 0.78, 1.0), math.radians(1.0), target=(-5, -8, 6.0))
    low = light("SUN", (0, 0, 10), 0, (1.0, 0.62, 0.34), math.radians(1.5), target=Vector((0, 0, 10)) - Vector(10 * sun))
    moon.data.shadow_maximum_resolution = low.data.shadow_maximum_resolution = 0.012      # two suns must share the shadow memory
    fill = light("AREA", (6, -26, 9), 0, (0.45, 0.6, 1.0), 14, target=(0, 0, 3), use_shadow=False)
    loose = Loose(tr, 26, 0.5, 12, seed=8, speed=3.0)

    def update(t):
        day = float(ease(t, 0.3, 15))
        air.day.default_value = day
        moon.data.energy, low.data.energy, fill.data.energy = 2.2 * (1 - day) ** 2, 5.0 * day ** 1.5, mix(200, 420, day)
        sky.fade, sky.band.default_value = 1 - 0.92 * day, mix(0.22, 0.03, day)
        wind = mix(0.16, 0.36, ease(t, 0, 4)) + 0.10 * math.sin(0.6 * t) * float(ease(t, 1, 5))
        tr.update(t, wind, free=loose.at(t, wind))
        grass.update(t, wind)
        sky.turn(3.24 + 0.012 * t + 0.25 * float(ease(t, 1, 19)), 287)
        k = ease(t, 0, 21)
        look((mix(2.6, 3.0, k), mix(-20.0, -22.0, k), 0.35), (mix(4.6, 5.0, k), 0, mix(5.5, 6.6, k)), lens=30)
    return update


# ---------------------------------------------------------------- bicycle
def bicycle():
    """Seen from the saddle: a paper windmill is still until we move."""
    s = new_scene(samples=40, bloom=(1.4, 0.35, 0.5), exposure=-0.35)
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 0.5
    c = cues("bicycle")
    sun = unit(np.array([0.62, 1.0, 0.34]))

    def air(n):
        d = n("VectorMath", n("NewGeometry", out="Incoming"), (-1, -1, -1), operation="MULTIPLY")
        z = n("SeparateXYZ", d, out="Z")
        base = n.ramp(z, (0.0, (1.0, 0.62, 0.30)), (0.10, (0.72, 0.56, 0.42)), (0.28, (0.22, 0.38, 0.55)), (0.8, (0.06, 0.17, 0.40)))
        near = n.math("MAXIMUM", n("VectorMath", d, tuple(sun), operation="DOT_PRODUCT", out="Value"), 0.0)
        halo = n.math("ADD", n.math("MULTIPLY", n.math("POWER", near, 10.0), 0.40), n.math("MULTIPLY", n.math("POWER", near, 5000.0), 40.0))
        cloud = n("TexNoise", n("VectorMath", d, (2.2, 2.2, 9.0), operation="MULTIPLY"), Scale=1.6, Detail=9, Roughness=0.6)
        veil = n("MapRange", cloud, 0.50, 0.75, 0.0, 0.75)
        sky = n.blend(veil, base, (1.0, 0.86, 0.72))
        return n("Background", n.blend(1.0, sky, n.blend(halo, (0, 0, 0), (1.0, 0.72, 0.42)), "ADD"), 1.0)
    world(air)
    light("SUN", (0, 0, 10), 5.5, (1.0, 0.74, 0.46), math.radians(1.2), target=tuple(np.array([0, 0, 10]) - 20 * sun))

    # meadow: the path runs along +y towards the tree on its hill
    length, far = 62.0, np.array([5.0, 92.0, 0.0])

    def height(x, y):
        rise = 3.4 * np.exp(-(((x - far[0]) / 26) ** 2 + ((y - far[1]) / 26) ** 2))
        return rise + 0.18 * np.sin(x * 0.21 + 1) * np.sin(y * 0.13) - 0.05 * np.exp(-(x / 0.55) ** 2)
    gx, gy = np.meshgrid(np.sign(u := np.linspace(-1, 1, 260)) * np.abs(u) ** 2.2 * 140, np.linspace(-8, 230, 260), indexing="ij")
    i, j = np.meshgrid(np.arange(259), np.arange(259), indexing="ij")

    def soil(n):
        p = n("NewGeometry", out="Position")
        x = n.math("ABSOLUTE", n("SeparateXYZ", p, out="X"))
        edge = n.math("ADD", x, n.math("MULTIPLY", n("TexNoise", p, Scale=3.0, Detail=6), 0.5))
        track = n("MapRange", edge, 0.62, 0.95, 0.0, 1.0)
        dirt = n.ramp(n("TexNoise", p, Scale=14.0, Detail=10), (0.3, (0.15, 0.10, 0.06)), (0.7, (0.40, 0.29, 0.18)))
        green = n.ramp(n("TexNoise", p, Scale=0.35, Detail=8), (0.35, (0.10, 0.13, 0.03)), (0.65, (0.26, 0.25, 0.07)))
        bump = n("Bump", 0.5, 0.05, None, n("TexNoise", p, Scale=22.0, Detail=8))
        return n("BsdfPrincipled", Base_Color=n.blend(track, dirt, green), Roughness=1.0, Normal=bump)
    mesh("Meadow", np.stack([gx, gy, height(gx, gy)], -1).reshape(-1, 3),
         np.stack([i * 260 + j, (i + 1) * 260 + j, (i + 1) * 260 + j + 1, i * 260 + j + 1], -1).reshape(-1, 4), material("Soil", soil))
    rng = np.random.default_rng(3)
    blade = foliage("Blade", (1, 1, 1), light=1.3)
    for name, n, reach, tall, wide in (("Near", 170000, 5.0, 0.30, 0.0045), ("Far", 90000, 26.0, 0.42, 0.014)):
        x = rng.uniform(0.62, 1, n) + (reach * rng.random(n) ** 1.7)
        x *= rng.choice([-1, 1], n)
        y = rng.uniform(-1, length + (30 if name == "Near" else 45), n)
        h = tall * rng.uniform(0.4, 1.3, n) * np.clip((np.abs(x) - 0.5) / 0.7, 0.25, 1)
        bend = rng.normal(scale=0.35, size=(n, 2))
        k = np.linspace(0, 1, 4)[None]
        pos = np.stack([x[:, None] + bend[:, :1] * h[:, None] * k ** 2, y[:, None] + bend[:, 1:] * h[:, None] * k ** 2,
                        height(x, y)[:, None] - 0.02 + h[:, None] * k], -1)
        shade = rng.uniform(0.6, 1.25, (n, 1, 1)) * mix((0.10, 0.17, 0.035), (0.44, 0.42, 0.13), np.clip(k[..., None] * rng.uniform(0.4, 1.3, (n, 1, 1)), 0, 1))
        Lines(name, n, 4, blade).set(pos, wide * (1 - 0.85 * k), np.concatenate([shade, np.zeros((n, 4, 1))], -1))
    # wild flowers
    n = 5200
    x = (0.75 + 9 * rng.random(n) ** 1.6) * rng.choice([-1, 1], n)
    y = rng.uniform(0, length + 25, n)
    colors = np.array([(0.95, 0.9, 0.82), (0.95, 0.62, 0.08), (0.75, 0.10, 0.06), (0.45, 0.30, 0.75)])[rng.choice(4, n, p=[0.45, 0.25, 0.2, 0.1])]
    petal = material("Petal", lambda n: n("MixShader", n("MapRange", n.disc(), 0.9, 1.0, 1.0, 0.0), n("BsdfTransparent"),
                                          n("BsdfDiffuse", n("Attribute", attribute_name="col", out="Color"))), surface_render_method="DITHERED")
    Points("Flowers", n, petal).set(
        np.stack([x, y, height(x, y) + rng.uniform(0.18, 0.42, n)], -1), rng.uniform(0.010, 0.022, n), colors)
    tr = Tree(bark=principled("Bark", (0.10, 0.07, 0.05), 0.9), leaf=foliage("Leaf", (0.24, 0.34, 0.09), light=1.4), size=0.2)
    for ob in (tr.ob, tr.bark):
        ob.location = (*far[:2], height(*far[:2]) - 0.05)
        ob.scale = (1.5,) * 3
    tr.update(0, 0.0, lean=np.zeros(tr.n))
    # seeds hanging in the still air
    n = 1500
    seeds = np.stack([rng.uniform(-7, 7, n), rng.uniform(0.4, length + 20, n), rng.uniform(0.35, 1.9, n)], -1)
    Points("Seeds", n, emitter("Seed", 1.3)).set(seeds, rng.uniform(0.004, 0.009, n), (1.0, 0.9, 0.75))

    # handlebar, stem, bell and windmill, all hanging from one empty
    rig = link("Bike", None)
    steel = principled("Steel", (0.75, 0.74, 0.72), 0.22, 1.0)
    a = np.linspace(-1, 1, 41)
    bar = np.stack([a * 0.62, -0.10 * np.abs(a) ** 2.2, 0.030 * np.exp(-(np.abs(a) - 0.35) ** 2 / 0.05)], -1)
    parts = [tube("Bar", bar, 0.0115, steel), tube("Stem", [(0, 0, 0.02), (0, 0.004, -0.05), (0, 0.02, -0.35)], [0.017, 0.016, 0.018], steel)]
    grip = principled("Grip", (0.13, 0.055, 0.025), 0.55)
    for side in (-1, 1):
        pick = (a * side > 0.62)
        parts.append(tube("Grip", bar[pick][:: 1 if side > 0 else -1], 0.0175, grip))
    dome = np.linspace(0, np.pi / 2, 14)
    bell = lathe("Bell", np.stack([0.030 * np.cos(dome) + 1e-4, 0.020 * np.sin(dome)], -1), principled("Brass", (0.86, 0.60, 0.25), 0.18, 1.0))
    bell.location = (-0.105, 0.0, 0.036)
    stick = tube("Stick", [(0.165, 0.0, 0.02), (0.170, 0.0, 0.225)], 0.0030, principled("Wood", (0.55, 0.36, 0.2), 0.5))
    parts += [bell, stick]
    hub = link("Hub", None)
    hub.location = (0.170, -0.016, 0.222)
    papers = [principled(f"Paper{q}", col, 0.55, Subsurface_Weight=0.0) for q, col in enumerate([(0.80, 0.10, 0.05), (0.95, 0.80, 0.62)])]
    for q in range(6):  # each blade is a sheet curling from its flat edge over the hub
        g, w = np.meshgrid(np.linspace(0, 1, 14), np.linspace(0, 1, 9), indexing="ij")
        ang = 0.86 * w * (1 - 0.35 * g)
        rad = 0.088 * g * (1 - 0.30 * w ** 2)
        lift = 0.034 * np.sin(np.pi * w * 0.62) * g * (1.15 - 0.55 * g)
        v = np.stack([rad * np.cos(ang), rad * np.sin(ang), 0.003 + lift], -1).reshape(-1, 3)
        petal = mesh("Petal", v, [(m * 9 + o, m * 9 + o + 9, m * 9 + o + 10, m * 9 + o + 1) for m in range(13) for o in range(8)], papers[q % 2])
        petal.rotation_euler = (0, 0, q * TAU / 6)
        petal.parent = hub
    pin = sphere("Pin", 0.007, bpy.data.materials["Brass"], (0, 0, 0.006), 24)
    pin.parent = hub
    parts.append(hub)
    for ob in parts:
        ob.parent = rig

    go = c[3][1] - 0.4
    top, ramp_ = 6.2, 4.5

    def way(t):  # distance along the path: accelerate smoothly, then cruise
        u = np.clip((t - go) / ramp_, 0, 1)
        return top * ramp_ * (u ** 3 - 0.5 * u ** 4) + top * max(0.0, t - go - ramp_)

    def update(t):
        y = way(t)
        v = (way(t + 0.02) - way(t - 0.02)) / 0.04
        sway = 0.035 * math.sin(0.62 * y) * min(1, v / 2) + 0.004 * math.sin(0.8 * t)
        bob = 0.006 * math.sin(3.1 * y) * min(1, v / 3)
        rig.location = (sway * 1.6, y + 0.78, 1.10 + bob + 0.05 * math.sin(y * 0.09))
        rig.rotation_euler = (0, sway * 0.7, sway * 0.9)
        spin = 1.9 * (y - 0.35 * ramp_ * (1 - math.exp(-y / 1.5)))
        hub.rotation_euler = (math.pi / 2, 0.25 - max(0, spin) * 1.0, 0)
        for ob in (rig, hub):
            ob.keyframe_insert("location", frame=round(t * FPS))
            ob.keyframe_insert("rotation_euler", frame=round(t * FPS))
        up = ease(t, c[2][0] - 1, c[2][1] + 1)
        eye = (sway * 0.8, y - 0.02, 1.38 + bob * 0.5 + 0.05 * math.sin(y * 0.09))
        look(eye, (mix(0.55, 0.45, up), y + 6, mix(1.45, 1.16, up)), lens=28, roll=-sway * 0.4, focus=mix(9, 1.0, 0.65 if t > 0 else 0), fstop=5.6)
    return update


# ---------------------------------------------------------------- mountain
def massif(n=900):
    """The Gran Sasso, stylised. One unit is 100 metres; z = 0 is the laboratory."""
    x, y = np.linspace(-150, 150, n), np.linspace(-70, 180, n)
    big = fbm((n, n), 3, 21, base=3)
    ridge = np.zeros((n, n))
    amp, total, w = 1.0, 0.0, 1.0
    for o in range(8):
        r = 1 - np.abs(2 * fbm((n, n), 1, 40 + o, base=4 * 2 ** o) - 1)
        r = r ** 2 * w
        w = np.clip(r * 1.7, 0, 1)
        ridge += amp * r
        total += amp
        amp *= 0.52
    ridge /= total
    X, Y = np.meshgrid(x, y)
    dome = 24 * np.exp(-((X + 4) / 38) ** 2 - ((Y - 6) / 34) ** 2) + 13 * np.exp(-((X - 52) / 40) ** 2 - ((Y - 30) / 45) ** 2) \
        + 14 * np.exp(-((X + 62) / 38) ** 2 - ((Y - 24) / 40) ** 2) + 9 * np.exp(-((Y - 90) / 60) ** 2)
    peak = 7.5 * np.exp(-np.abs(X + 6) / 7.5 - np.abs(Y - 3) / 10)
    z = dome * (0.30 + 1.05 * ridge) + peak + 2.5 * big * ridge - 1.5
    return x, y, z  # z[y, x]


def rock(name, snow_line=8.0, cut=False):
    def build(n):
        p = n("NewGeometry", out="Position")
        sep = n("SeparateXYZ", p)
        px, pz = sep, sep.node.outputs["Z"]
        fine = n("TexNoise", p, Scale=0.55, Detail=12, Roughness=0.65)
        if cut:
            fold = n("TexNoise", p, Scale=0.045, Detail=4)
            h = n.math("ADD", n.math("MULTIPLY", pz, 0.55), n.math("ADD", n.math("MULTIPLY", fold, 13.0), n.math("MULTIPLY", px, 0.09)))
            strata = n("TexNoise", n("CombineXYZ", h, n.math("MULTIPLY", px, 0.02), 0.0), Scale=0.9, Detail=11, Roughness=0.78)
            col = n.ramp(n.math("ADD", n.math("MULTIPLY", strata, 0.75), n.math("MULTIPLY", fine, 0.25)),
                         (0.32, (0.020, 0.020, 0.026)), (0.48, (0.060, 0.052, 0.050)), (0.60, (0.125, 0.100, 0.082)), (0.75, (0.05, 0.047, 0.05)))
            bump = n("Bump", 0.55, 0.35, None, n("TexNoise", p, Scale=1.6, Detail=10))
            return n("BsdfPrincipled", Base_Color=col, Roughness=0.95, Normal=bump)
        up = n("SeparateXYZ", n("NewGeometry", out="Normal"), out="Z")
        amount = n.math("ADD", n.math("MULTIPLY", up, 1.3), n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", pz, snow_line), 0.045), n.math("MULTIPLY", fine, 0.55)))
        snow = n("MapRange", amount, 1.12, 1.30, 0.0, 1.0)
        stone = n.ramp(fine, (0.35, (0.030, 0.030, 0.036)), (0.65, (0.13, 0.115, 0.105)))
        bump = n("Bump", 0.6, 0.25, None, n("TexNoise", p, Scale=2.2, Detail=10))
        return n("BsdfPrincipled", Base_Color=n.blend(snow, stone, (0.80, 0.86, 0.95)), Roughness=0.8, Normal=bump)
    return material(name, build)


def terrain(name, mat, keep=None):
    x, y, z = cached("massif", massif)
    if keep is not None:
        y, z = y[y >= keep], z[y >= keep]
    X, Y = np.meshgrid(x, y)
    h, w = z.shape
    i, j = np.meshgrid(np.arange(h - 1), np.arange(w - 1), indexing="ij")
    mesh(name, np.stack([X, Y, z], -1).reshape(-1, 3),
         np.stack([i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j], -1).reshape(-1, 4), mat)
    return x, z[0]


def spline(p, per=14):
    """Closed Catmull-Rom curve through the points."""
    p = np.asarray(p, float)
    a, b, c, d = np.roll(p, 1, 0), p, np.roll(p, -1, 0), np.roll(p, -2, 0)
    t = np.linspace(0, 1, per, endpoint=False)[None, :, None]
    q = 0.5 * (2 * b[:, None] + (c - a)[:, None] * t + (2 * a - 5 * b + 4 * c - d)[:, None] * t ** 2
               + (3 * b - a - 3 * c + d)[:, None] * t ** 3)
    return q.reshape(-1, p.shape[1])


# half a swan in degrees around Sadr: forward along the neck, sideways along the wing
HALF = [(17.7, 0.26), (16.8, 0.62), (15.7, 0.52), (14.2, 0.36), (10.5, 0.38), (7.0, 0.52), (4.8, 0.95), (3.5, 1.9),
        (3.2, 3.8), (3.5, 6.2), (3.0, 8.6), (1.6, 11.4), (-0.4, 14.2), (-3.2, 16.9), (-3.9, 16.4), (-3.1, 15.1), (-4.1, 14.5),
        (-3.3, 13.2), (-4.3, 12.5), (-3.4, 11.2), (-4.3, 10.3), (-3.6, 9.0), (-4.0, 7.8), (-3.6, 6.2), (-3.3, 4.4),
        (-3.6, 2.6), (-4.6, 1.5), (-6.4, 1.2), (-8.0, 1.5)]


def swan_curve():
    o, f = radec(*CYGNUS["sadr"][:2]), radec(*CYGNUS["albireo"][:2])
    u = unit(f - o * (f @ o))
    v = np.cross(o, u)
    right = np.array(HALF)
    left = right[::-1] * [1, -1.09] - np.stack([0.004 * right[::-1, 1] ** 2, 0 * right[:, 0]], -1)
    p = np.radians(spline([(18.9, 0), *right, (-8.4, 0), *left]))
    return unit(o + np.tan(p[:, :1]) * u + np.tan(p[:, 1:]) * v)


class Wind:
    """Dark matter: fine parallel streaks from one direction, through everything."""

    def __init__(self, n, box, width, length, speed, seed=9, k=8, strength=1.0):
        rng = np.random.default_rng(seed)
        self.box, self.k = np.asarray(box, float), k
        self.p = rng.random((n, 3)) * self.box
        self.len = length * rng.uniform(0.5, 1.4, n)
        self.speed = speed * rng.uniform(0.75, 1.25, n)
        self.alpha = rng.uniform(0.25, 1.0, n)
        self.spread = rng.normal(size=(n, 3))
        self.lines = Lines("Wind", n, k, additive("Wind", strength))
        self.width = width * rng.uniform(0.6, 1.3, n)

    def set(self, t, direction, center, level, spread=0.0, travel=None, clear=0.0):
        """clear: no streak closer to the camera than this."""
        d = unit(np.asarray(direction, float) + self.spread * spread)
        s = self.speed * t if travel is None else self.speed / self.speed.mean() * travel
        half = self.box / 2
        q = (self.p + d * s[:, None]) % self.box - half
        edge = np.prod(np.clip((half - np.abs(q)) / (0.18 * self.box), 0, 1), axis=1)
        u = np.linspace(0, 1, self.k)
        pos = np.asarray(center) + q[:, None] - d[:, None] * (self.len[:, None] * u)[..., None]
        if clear:
            away = np.linalg.norm(pos[:, self.k // 2] - np.array(bpy.context.scene.camera.matrix_world.translation), axis=1)
            edge = edge * ease(away, clear, 2 * clear)
        col = np.empty((len(q), self.k, 4))
        col[..., :3] = DARK
        col[..., 3] = (np.sin(np.pi * u ** 0.6) ** 1.5) * (self.alpha * edge * level)[:, None]
        self.lines.set(pos, self.width[:, None] * np.sin(np.pi * np.clip(u, 0.05, 0.95)), col)


def swan():
    new_scene(samples=40, bloom=(0.8, 0.5, 0.55))
    c = cues("swan")
    horizon((0.0, (0.055, 0.085, 0.13)), (0.10, (0.024, 0.048, 0.085)), (0.35, (0.006, 0.016, 0.040)), (0.9, (0.002, 0.006, 0.018)))
    sky = Sky(band=0.20, stars=13000, trails=True)
    terrain("Massif", rock("Rock", 4.0))
    light("SUN", (0, 0, 10), 1.5, (0.62, 0.78, 1.0), math.radians(0.6), target=(9, 6, 4.5))
    ends = np.array([[radec(*CYGNUS[a][:2]), radec(*CYGNUS[b][:2])] for a, b in SWAN])
    links = Lines("Figure", len(SWAN), 24, additive("Figure", 1.6))
    outline = swan_curve()
    m = len(outline)
    bird = Lines("Swan", 1, m + 1, additive("Swan", 1.8))
    fill = mesh("Fill", outline * 1.0, [tuple(range(m))], material("Fill", lambda n: n("AddShader", n("BsdfTransparent"), n(
        "Emission", (0.45, 0.62, 1.0), n("Value"))), surface_render_method="BLENDED"), smooth=False)
    fill_level = next(x for x in bpy.data.materials["Fill"].node_tree.nodes if x.type == "VALUE").outputs[0]
    wind = Wind(620, (900, 900, 700), 0.42, 110, 95, strength=1.6)
    u = np.linspace(0.05, 0.95, 24)
    order = np.arange(len(SWAN)) * 0.22
    draw0 = c[0][0] + 2.0

    def update(t):
        run_ = ease(t, c[2][0] - 0.8, c[2][1] + 1.6)
        hours = 1.25 + 0.012 * t + 1.85 * run_
        speed = max(0.0, (ease(t + 0.05, c[2][0] - 0.8, c[2][1] + 1.6) - ease(t - 0.05, c[2][0] - 0.8, c[2][1] + 1.6)) * 10)
        sky.turn(hours, 299, trail=0.5 * speed)
        line = (ends[:, :1] * (1 - u[None, :, None]) + ends[:, 1:] * u[None, :, None]) @ sky.m.T
        shown = np.clip((t - draw0 - order)[:, None] / 0.6 - u[None], 0, 1)
        fade = 1 - 0.55 * ease(t, c[1][0], c[1][0] + 2)
        col = np.empty((len(SWAN), 24, 4))
        col[..., :3], col[..., 3] = (0.75, 0.86, 1.0), np.clip(shown * 4, 0, 1) * 0.42 * fade
        links.set(unit(line) * sky.R * 0.97, 2.6, col)
        q = np.arange(m + 1) / m
        a = np.clip((ease(t, c[0][0] + 3.0, c[1][0] + 2.2) * 1.15 - q) * 9, 0, 1) * (0.55 - 0.25 * ease(t, c[2][0], c[2][1]))
        col = np.empty((1, m + 1, 4))
        col[..., :3], col[..., 3] = (0.62, 0.78, 1.0), a
        turn4 = Matrix.Scale(sky.R * 0.97, 4) @ Matrix(sky.m.tolist()).to_4x4()
        fill.matrix_world = turn4
        fill_level.default_value = 0.035 * float(ease(t, c[1][0], c[1][0] + 2.5)) * (1 - 0.5 * float(ease(t, c[2][0], c[2][1])))
        bird.set((np.concatenate([outline, outline[:1]]) @ sky.m.T * sky.R * 0.96)[None], 2.8, col)
        k = ease(t, c[2][0], c[2][1] + 1.6)
        eye = np.array([0, -165.0, 14])
        wind.set(t, -sky.at(*APEX), eye + [0, 330, 120], ease(t, c[2][0] - 0.6, c[2][0] + 2.0), clear=170)
        pitch = math.radians(mix(28, 17.5, k))
        look(eye, eye + np.array([0.02, math.cos(pitch), math.sin(pitch)]), lens=mix(24, 25.5, ease(t, 0, 28)))
    return update


def mountain():
    new_scene(samples=40, bloom=(0.8, 0.5, 0.5))
    c = cues("mountain")
    horizon((0.0, (0.055, 0.085, 0.13)), (0.10, (0.024, 0.048, 0.085)), (0.35, (0.006, 0.016, 0.040)), (0.9, (0.002, 0.006, 0.018)))
    sky = Sky(band=0.20, stars=13000)
    sky.turn(3.1, 299)
    x, top = terrain("Massif", rock("Rock", 4.0), keep=0.0)
    light("SUN", (0, 0, 10), 1.5, (0.62, 0.78, 1.0), math.radians(0.6), target=(9, 6, 4.5))
    # the cut face, with the hall carved out of it
    hw, hh, floor = 2.2, 1.9, 0.0
    ang = np.linspace(0, np.pi, 40)
    arch = np.stack([-hw * np.cos(ang), floor + 0.55 + (hh - 0.55) * np.sin(ang)], -1)
    inside = np.abs(x) < hw
    xs = np.unique(np.concatenate([x[~inside], arch[:, 0]]))
    ys = np.interp(xs, x, top)
    roof = np.interp(xs, arch[:, 0], arch[:, 1])
    void = np.abs(xs) <= hw
    v, f = [], []
    rows = np.linspace(0, 1, 60)
    for lo, hi in ((np.where(void, roof, -60.0), ys), (np.full(len(xs), -60.0), np.where(void, floor, -60.0 + 1e-3))):
        o = sum(map(len, v))
        v.append(np.stack([np.repeat(xs[:, None], 60, 1), np.zeros((len(xs), 60)), lo[:, None] + (hi - lo)[:, None] * rows], -1).reshape(-1, 3))
        i, j = np.meshgrid(np.arange(len(xs) - 1), np.arange(59), indexing="ij")
        f.append(o + np.stack([i * 60 + j, (i + 1) * 60 + j, (i + 1) * 60 + j + 1, i * 60 + j + 1], -1).reshape(-1, 4))
    mesh("Section", np.concatenate(v), np.concatenate(f), rock("Cut", cut=True), smooth=False)
    # hall lining
    loop = np.concatenate([[[-hw, floor]], arch, [[hw, floor]]])
    k = len(loop)
    depth = 7.0
    hv = np.concatenate([np.stack([loop[:, 0], np.full(k, yy), loop[:, 1]], -1) for yy in (0.0, depth)])
    lining = principled("Lining", (0.30, 0.32, 0.36), 0.7)
    mesh("Hall", hv, [(i, i + 1, i + 1 + k, i + k) for i in range(k - 1)] + [(k - 1, 0, k, 2 * k - 1), tuple(range(k, 2 * k))], lining, smooth=False)
    tank = material("Tank", lambda n: n("BsdfPrincipled", Base_Color=(0.05, 0.20, 0.42), Roughness=0.25, Emission_Color=(0.10, 0.45, 1.0), Emission_Strength=0.35))
    box("Water", (1.5, 1.6, 0.95), (0, 2.0, 0.48), tank, 0.03)
    dark = principled("Frame", (0.03, 0.035, 0.045), 0.5)                 # the same wall of water that the next shot opens
    for i in range(7):
        box("Post", (0.016, 0.03, 0.95), (-0.75 + 0.25 * i, 1.19, 0.48), dark)
    for j in range(4):
        box("Beam", (1.5, 0.03, 0.016), (0, 1.19, 0.005 + 0.317 * j), dark)
    lamps = [light("AREA", (s * 1.0, 1.6 + 2.0 * q, 1.62), 0, (1.0, 0.78, 0.55), 0.7, target=(s * 0.6, 1.6 + 2 * q, 0)) for s in (-1, 1) for q in range(3)]
    face = light("AREA", (0, -30, 30), 30000, (0.55, 0.7, 1.0), 30, target=(0, 0, 14), use_shadow=False)
    low = light("AREA", (3, -14, 3), 900, (1.0, 0.72, 0.5), 8, target=(0, 0, 0), use_shadow=False)

    # the rain: each particle stops somewhere in the rock
    rng = np.random.default_rng(6)
    n = 520
    rx = rng.uniform(-60, 60, n)
    slope = rng.normal(scale=0.16, size=n)
    ry = np.where(rng.random(n) < 0.6, -0.25, rng.uniform(-22, 30, n))
    stop = np.interp(rx, x, top) - rng.exponential(2.6, n) * (ry < 0)
    stop[ry > 0] += 6
    period, phase = rng.uniform(1.0, 2.2, n), rng.random(n)
    first = c[1][0] - 0.2 + 1.2 * rng.random(n)
    rain = Lines("Rain", n, 6, additive("Rain", 2.4))
    hit = Points("Hits", n, emitter("Hit", 6.0))
    wind = Wind(520, (60, 24, 40), 0.011, 6.0, 14, strength=1.8)
    u = np.linspace(0, 1, 6)
    speed = 55.0

    def update(t):
        cyc = t / period + phase
        s = (cyc % 1) * period * speed          # distance fallen in this cycle
        born = (np.floor(cyc) - phase) * period
        alive = (born > first) & (t < c[3][1] + 9)
        height0 = 46.0
        end = (height0 - stop)
        head = np.minimum(s, end)
        tail = np.clip(s[:, None] - 7.0 * u, 0, end[:, None])
        z = height0 - tail
        gone = np.clip((s - end - 7.0) / 3, 0, 1)
        col = np.empty((n, 6, 4))
        col[..., :3] = (1.0, 0.80, 0.58)
        col[..., 3] = ((1 - u) ** 1.4)[None] * (alive * (1 - gone))[:, None] * 0.8
        pos = np.stack([rx[:, None] + slope[:, None] * (z - stop[:, None]), np.repeat(ry[:, None], 6, 1), z], -1)
        rain.set(pos, 0.026, col)
        flash = alive * np.exp(-np.clip((s - end) / speed, 0, 9) / 0.10) * (s >= end)
        hit.set(np.stack([rx, ry - 0.02, stop], -1), 0.10 * np.sqrt(flash) + 1e-5, np.concatenate([np.tile((1.0, 0.75, 0.5), (n, 1)), flash[:, None]], 1))
        k = ease(t, c[2][0] - 0.8, c[3][0] + 0.3)
        k2 = ease(t, c[3][0] - 0.3, c[3][1] + 2.4)
        z = mix(24.0, 1.1, k)
        y = mix(-62, -15.0, k ** 1.6) + 8.4 * k2
        look((0, y, z + 0.2), (0, 0, mix(23.0, 1.0, k)), lens=30)
        for l in lamps:
            l.data.energy = 42 * ease(t, c[2][0], c[2][1] - 1)
        face.data.energy = 16000 * (1 - 0.85 * k)
        low.data.energy = 700 * k
        wind.set(t, -sky.at(*APEX) * [1, 0.15, 1], (0, -1.5, 4), 0.55 * ease(t, c[3][0], c[3][1]), clear=5.0)
    return update


SHOTS = dict(tree=tree, leaves=leaves, dawn=dawn, bicycle=bicycle, swan=swan, mountain=mountain)
if __name__ == "__main__":
    run(SHOTS)

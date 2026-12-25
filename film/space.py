"""The galaxy that should fly apart, and the Sun on its way to the Swan."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kit import *  # noqa: F403,E402
from nature import APEX, Wind, milky_way, radec  # noqa: E402

PITCH = math.tan(math.radians(17))


def arm_density(r, a):
    """Two strong and two weak logarithmic arms; r in units of the disc radius."""
    ph = np.log(np.maximum(r, 1e-3) / 0.16) / PITCH
    main = np.cos(2 * (a - ph)) * 0.5 + 0.5
    weak = np.cos(2 * (a - ph) + np.pi) * 0.5 + 0.5
    return main ** 5 + 0.45 * weak ** 7


def galaxy_maps(n=2048, reach=1.25):
    s = (np.arange(n) + 0.5) / n * 2 - 1
    x, y = np.meshgrid(s * reach, s * reach)
    w1, w2 = fbm((n, n), 7, 1, base=5) - 0.5, fbm((n, n), 7, 2, base=5) - 0.5
    xw, yw = x + 0.13 * w1, y + 0.13 * w2
    r, a = np.hypot(xw, yw), np.arctan2(yw, xw)
    n1, n2, n3 = fbm((n, n), 8, 3, base=8, gain=0.62), fbm((n, n), 8, 4, base=12, gain=0.65), fbm((n, n), 6, 5, base=30, gain=0.7)
    disc = np.exp(-r / 0.30) * np.clip((1.18 - np.hypot(x, y)) / 0.35, 0, 1) ** 1.2
    arms = arm_density(r, a) * np.clip((r - 0.10) / 0.16, 0, 1)
    dust = np.clip(arm_density(r, a + 0.32) * 1.35 * np.clip((r - 0.06) / 0.1, 0, 1) * (0.25 + 1.6 * n1) - 0.18, 0, 1)
    dust = np.clip(dust + 0.9 * np.clip(n2 - 0.52, 0, 1) * (r < 0.95), 0, 0.93)
    clumps = np.clip((n3 * n2 - 0.27) * 9, 0, 3)
    blue = (0.16 + 1.9 * arms * (0.35 + 1.3 * n1)) * np.exp(-r / 0.52) * np.clip((1.15 - np.hypot(x, y)) / 0.3, 0, 1)
    old = disc * 0.75
    core = np.exp(-(r / 0.07) ** 1.1) * 3.6
    pink = arms * clumps * np.exp(-r / 0.6) * np.clip((1.1 - r) / 0.3, 0, 1)
    light_ = (blue[..., None] * np.array([0.40, 0.58, 1.0]) * 0.55 + old[..., None] * np.array([1.0, 0.72, 0.46]) * 0.55
              + core[..., None] * np.array([1.0, 0.74, 0.44]) + pink[..., None] * np.array([1.0, 0.36, 0.46]) * 0.22)
    light_ *= (1 - 0.88 * dust)[..., None] ** np.array([0.85, 1.0, 1.2])
    return np.float32(light_), np.float32(dust * np.clip((1.05 - r) / 0.3, 0, 1))


def galaxy():
    new_scene(samples=40, bloom=(1.2, 0.45, 0.55))
    c = cues("galaxy")
    world(lambda n: n("Background", (0.0009, 0.0014, 0.0035), 1.0))
    rng = np.random.default_rng(12)
    d = sphere_dirs(5000, rng)
    mag = rng.exponential(1.0, 5000)
    Points("Far", 5000, emitter("FarStar", 1.0)).set(d * 900, 0.35 + 0.35 * np.clip(mag - 1.5, 0, 3) ** 0.6,
                                                    (0.10 + 0.5 * np.clip(mag - 1, 0, 4) ** 1.3)[:, None] * np.where(rng.random((5000, 1)) < 0.4, [1, 0.8, 0.6], [0.7, 0.82, 1]))
    R = 10.0
    lum, dust = cached("galaxy", galaxy_maps)
    tex, dtex = image("Light", lum), image("Dust", np.repeat(dust[..., None], 3, 2))
    # the disc is a stack of glowing sheets with dust in the middle ones
    layers, reach = 13, 1.25
    hold = bpy.data.node_groups.new("Hold", "ShaderNodeTree")  # shared, animated edge of the disc
    hold.interface.new_socket("Edge", in_out="OUTPUT", socket_type="NodeSocketFloat")
    edge, out = hold.nodes.new("ShaderNodeValue"), hold.nodes.new("NodeGroupOutput")
    hold.links.new(edge.outputs[0], out.inputs[0])
    disc = link("Disc", None)
    for q in range(layers):
        z = (q - layers // 2) / (layers // 2)
        glow_, veil = math.exp(-abs(z) * 2.4) * 0.30, math.exp(-(z / 0.28) ** 2) * 0.62

        def surface(n, glow_=glow_, veil=veil, z=z):
            uv = n("TexCoord", out="UV")
            tint = n("TexImage", uv, image=tex, extension="CLIP")
            shade = n("TexImage", uv, image=dtex, extension="CLIP")
            r = n("VectorMath", n("VectorMath", uv, (0.5, 0.5, 0), operation="SUBTRACT"), operation="LENGTH", out="Value")
            r = n.math("MULTIPLY", r, 2 * reach)
            g = n("Group", node_tree=hold)
            keep = n("MapRange", n.math("SUBTRACT", r, g), -0.30, 0.0, 1.0, 0.0, interpolation_type="SMOOTHSTEP")
            thin = n("MapRange", r, 0.0, 0.32, 1.0, 1.0 if abs(z) < 0.5 else 0.15)
            e = n("Emission", tint, n.math("MULTIPLY", n.math("MULTIPLY", keep, thin), glow_))
            a = n.math("MULTIPLY", n.math("MULTIPLY", shade, keep), veil)
            return n("AddShader", n("BsdfTransparent", n.blend(a, (1, 1, 1), (0.05, 0.03, 0.03))), e)
        p = plane("Sheet", (2 * reach * R,) * 2, material(f"Sheet{q}", surface, surface_render_method="BLENDED"), (0, 0, z * 0.34))
        p.parent = disc
    # stars
    n = 260000
    r = rng.gamma(2.0, 0.21, n * 3)
    a = rng.uniform(0, TAU, n * 3)
    keep = (r < 1.12) & (rng.random(n * 3) < 0.10 + 0.95 * arm_density(r, a) * np.clip(r / 0.25, 0, 1) + 0.25 * np.exp(-r / 0.10))
    r, a = r[keep][:n], a[keep][:n]
    n = len(r)
    thick = 0.10 + 0.75 * np.exp(-(r / 0.13) ** 2)
    pos0 = np.stack([r * np.cos(a) * R, r * np.sin(a) * R, rng.normal(size=n) * thick * 0.55], -1)
    hot = arm_density(r, a) * np.clip(r / 0.3, 0, 1) > 0.35
    col = np.where((hot & (rng.random(n) < 0.8))[:, None], [0.55, 0.72, 1.0], [1.0, 0.74, 0.48])
    bright = rng.exponential(0.5, n) ** 1.7
    size = 0.0030 + 0.0050 * np.clip(bright, 0, 2.5)
    stars = Points("Stars", n, emitter("Sun", 1.0)).set(pos0, size, col * (0.16 + 1.5 * np.clip(bright, 0, 4))[:, None])
    stars.ob.parent = disc
    outer = r > 0.52 + 0.30 * rng.random(n)
    v = np.stack([-np.sin(a), np.cos(a), np.zeros(n)], -1) * R * 0.30 + np.stack([np.cos(a), np.sin(a), 0 * a], -1) * R * 0.02
    late = (1.12 - r) * 1.4 + 0.25 * rng.random(n)   # the rim leaves first
    # halo: a soft glow plus wandering motes, much larger than the disc
    m = 9000
    hr = 0.35 + 3.4 * rng.random(m) ** 0.75
    hpos = sphere_dirs(m, rng) * (hr * R)[:, None]
    halo = Points("Halo", m, emitter("Mote", 1.0))
    hsize = 0.012 + 0.030 * rng.random(m) ** 3
    puff = sphere("Puff", 1.0, None, seg=48)

    def cloud(n_):
        p = n_("NewGeometry", out="Position")
        rr = n_("VectorMath", p, operation="LENGTH", out="Value")
        dens = n_.math("DIVIDE", 1.0, n_.math("ADD", n_.math("POWER", n_.math("MULTIPLY", rr, 0.13), 2.0), 0.35))
        fade = n_("MapRange", rr, 0.0, 36.0, 1.0, 0.0, interpolation_type="SMOOTHSTEP")
        tex_ = n_("TexNoise", p, Scale=0.10, Detail=6, Roughness=0.6)
        lum_ = n_.math("MULTIPLY", n_.math("MULTIPLY", dens, fade), n_("MapRange", tex_, 0.30, 0.72, 0.15, 1.6))
        level = n_("Value")
        level.node.name = level.node.label = "Level"
        return n_("Emission", DARK, n_.math("MULTIPLY", lum_, level))
    vm = bpy.data.materials.new("Halo")
    vm.node_tree.nodes.clear()
    vn = Nodes(vm.node_tree)
    vout = vm.node_tree.nodes.new("ShaderNodeOutputMaterial")
    vm.node_tree.links.new(cloud(vn), vout.inputs["Volume"])
    puff.data.materials.append(vm)
    puff.scale = (36,) * 3
    level = vm.node_tree.nodes["Level"].outputs[0]
    sc = bpy.context.scene.eevee
    sc.volumetric_tile_size, sc.volumetric_samples = "4", 96
    sc.use_volume_custom_range, sc.volumetric_start, sc.volumetric_end = True, 1.0, 110

    out0, out1 = c[1][0] + 2.2, c[2][0] - 0.1     # stars leave
    back = c[2][1] + 0.9                          # and are called back

    def update(t):
        fly = np.clip(t - out0, 0, None) if t < out1 else (out1 - out0) * (1 - ease(t, out1, back))
        run_ = np.clip(fly - late, 0, None) * outer
        pos = pos0 + v * (run_ ** 1.25)[:, None]
        loose = np.clip(run_ / 0.6, 0, 1)
        stars.set(pos, size * (1 + 1.1 * loose))
        edge.outputs[0].default_value = 1.35 - 0.62 * float(ease(fly, 0.1, 1.9))
        k = ease(t, c[4][0] - 0.2, c[4][1] + 1.2)
        level.default_value = 0.0095 * float(k)
        spin = 0.012 * t
        rot = np.array([[math.cos(spin), -math.sin(spin), 0], [math.sin(spin), math.cos(spin), 0], [0, 0, 1]])
        halo.set(hpos @ rot, hsize, np.concatenate([np.tile(np.array(DARK) * 0.9, (m, 1)), (np.clip(k * 1.6 - hr / 4, 0, 1) * 0.8)[:, None]], 1))
        disc.rotation_euler = (0, 0, 0.035 * t)
        k0, k1 = ease(t, -3, c[1][1]), ease(t, c[2][1], c[4][1] + 2.4)
        az = mix(-1.25, -0.72, k0) + 0.22 * k1
        dist = mix(mix(8.5, 19.0, k0), 47.0, k1)
        el = mix(mix(0.13, 0.62, k0), 0.42, k1)
        eye = dist * np.array([math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)])
        look(eye, mix((-1.5, 0, 0), (0, 0, 0), k0), lens=mix(30, 36, k0))
    return update


def sun():
    new_scene(samples=40, bloom=(1.0, 0.55, 0.65))
    c = cues("sun")
    world(lambda n: n("Background", (0.0010, 0.0016, 0.0040), 1.0))
    tex = image("MilkyWay", cached("milky_way", lambda: [milky_way()])[0])
    # we look towards the Swan: turn the sky so that the apex is at +y
    apex = radec(*APEX)
    side = unit(np.cross(apex, [0, 0, 1.0]))
    m = np.stack([side, apex, np.cross(side, apex)])      # rows: scene axes in the sky frame
    lon, lat = np.linspace(0, TAU, 129), np.linspace(-np.pi / 2, np.pi / 2, 65)
    v = np.stack([np.cos(lat)[:, None] * np.cos(lon), np.cos(lat)[:, None] * np.sin(lon), np.repeat(np.sin(lat)[:, None], 129, 1)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(64), np.arange(128), indexing="ij")
    dome = mesh("Dome", v @ m.T * 3000, np.stack([i * 129 + j, i * 129 + j + 1, (i + 1) * 129 + j + 1, (i + 1) * 129 + j], -1).reshape(-1, 4),
                material("Dome", lambda n: n("Emission", n("TexImage", n("TexCoord", out="UV"), image=tex), 0.085)))
    loops = np.empty(len(dome.data.loops), np.int32)
    dome.data.loops.foreach_get("vertex_index", loops)
    dome.data.uv_layers.new(name="UV").data.foreach_set("uv", np.stack([(loops % 129) / 128, (loops // 129) / 64], -1).astype(np.float32).ravel())
    rng = np.random.default_rng(2)
    n = 7000
    mag = rng.exponential(1.0, n)
    Points("Far", n, emitter("FarStar", 1.0)).set(sphere_dirs(n, rng) * 2500, 0.8 + 0.9 * np.clip(mag - 1.5, 0, 3) ** 0.6,
                                                  (0.12 + 0.5 * np.clip(mag - 1, 0, 4) ** 1.2)[:, None] * np.where(rng.random((n, 1)) < 0.4, [1, 0.8, 0.6], [0.7, 0.82, 1]))

    def fire(n_):
        p = n_("TexCoord", out="Object")
        w = n_("Value")
        w.node.name = "Time"
        warp = n_("TexNoise", p, w, Scale=1.6, Detail=4, noise_dimensions="4D", out="Color")
        q = n_("VectorMath", p, n_("VectorMath", warp, (0.55, 0.55, 0.55), operation="MULTIPLY"), operation="ADD")
        grain = n_("TexNoise", q, w, Scale=7.0, Detail=9, Roughness=0.62, noise_dimensions="4D")
        rim = n_("LayerWeight", 0.35, out="Facing")
        heat = n_.math("SUBTRACT", grain, n_.math("MULTIPLY", n_.math("POWER", rim, 2.0), 0.22))
        col = n_.ramp(heat, (0.30, (0.75, 0.10, 0.01)), (0.47, (1.0, 0.33, 0.05)), (0.60, (1.0, 0.62, 0.22)), (0.74, (1.0, 0.88, 0.62)))
        return n_("Emission", col, 1.55)
    fm = material("Fire", fire)
    star = sphere("Sun", 1.0, fm, seg=128)

    def corona(n_):
        rr = n_("VectorMath", n_("TexCoord", out="Object"), operation="LENGTH", out="Value")
        fall = n_.math("POWER", n_("MapRange", rr, 0.95, 4.6, 1.0, 0.0), 6.0)
        return n_("AddShader", n_("BsdfTransparent"), n_("Emission", (1.0, 0.50, 0.18), n_.math("MULTIPLY", fall, 0.60)))
    crown = plane("Corona", (10, 10), material("Corona", corona, surface_render_method="BLENDED"))
    # Earth: orbit tilted 60 degrees to the way we travel
    tilt = math.radians(60)
    ex, ey = np.array([math.sin(0.4), 0, math.cos(0.4)]), np.array([math.cos(0.4) * math.cos(tilt), math.sin(tilt), -math.sin(0.4) * math.cos(tilt)])

    def sea(n_):
        land = n_("TexNoise", n_("TexCoord", out="Object"), Scale=11.0, Detail=9, Roughness=0.55)
        cloud = n_("TexNoise", n_("TexCoord", out="Object"), Scale=16.0, Detail=9, Roughness=0.65, Distortion=0.6)
        base = n_.ramp(land, (0.52, (0.015, 0.07, 0.20)), (0.55, (0.09, 0.13, 0.05)), (0.68, (0.26, 0.20, 0.11)))
        col = n_.blend(n_("MapRange", cloud, 0.52, 0.66, 0.0, 0.9), base, (0.85, 0.88, 0.92))
        rim = n_.math("POWER", n_("LayerWeight", 0.4, out="Facing"), 2.5)
        return n_("AddShader", n_("BsdfPrincipled", Base_Color=col, Roughness=0.55), n_("Emission", (0.20, 0.50, 1.0), n_.math("MULTIPLY", rim, 0.7)))
    earth = sphere("Earth", 0.17, material("Earth", sea), seg=64)
    star.visible_shadow = False
    lamp = light("POINT", (0, 0, 0), 1500, (1.0, 0.86, 0.68), 1.0)
    fill = light("AREA", (14, -6, 6), 260, (0.5, 0.65, 1.0), 8, target=(0, 0, 0), use_shadow=False)
    path = Lines("Path", 1, 220, additive("Path", 1.4))
    wind = Wind(1500, (46, 60, 34), 0.0075, 4.5, 9.0, strength=2.6)
    star_time = fm.node_tree.nodes["Time"].outputs[0]

    def place(t, drift):
        a = 0.50 * t + 2.2
        return 3.6 * (np.cos(a)[..., None] * ex + np.sin(a)[..., None] * ey) - np.stack([0 * drift, drift, 0 * drift], -1)

    def update(t):
        star_time.default_value = 0.10 * t
        star.rotation_euler = (0.2, 0, 0.05 * t)
        s = np.linspace(0, 1, 220) * 9.0
        now = place(np.array(t), np.array(0.0))
        earth.location = now
        earth.rotation_euler = (0.4, 0, 0.9 * t)
        lamp.location = (0, 0, 0)
        col = np.empty((1, 220, 4))
        col[..., :3], col[..., 3] = (0.45, 0.70, 1.0), 0.75 * (1 - s / 9.0) ** 1.4
        path.set(place(t - s, 1.15 * s)[None], 0.010, col)
        k, k2 = ease(t, -2, c[1][1] + 0.6), ease(t, c[1][1], c[2][1] + 1.2)
        # from beside the Sun to behind it, facing where it goes
        az = mix(1.45, 0.98, k)
        dist = mix(mix(9.0, 11.5, k), 14.0, k2)
        eye = np.array([dist * math.sin(az), -dist * math.cos(az), mix(1.2, 2.6, k)])
        look(eye, (0, mix(0.4, 3.2, k2), 0.2 * k2), lens=32)
        crown.matrix_world = Matrix.Translation((0, 0, 0)) @ bpy.context.scene.camera.matrix_world.to_3x3().to_4x4()
        wind.set(t, (0, -1, 0), (0, 4, 0), 0.10 + 0.90 * ease(t, c[0][0] + 1.0, c[2][1]), spread=0.10, clear=4.0)
    return update


SHOTS = dict(galaxy=galaxy, sun=sun)
if __name__ == "__main__":
    run(SHOTS)

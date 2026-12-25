"""Small Blender kit for the film.

A shot is a function that builds a scene and returns update(t): everything
that moves is a plain function of time in seconds, so any frame can be drawn
alone and a render can stop and resume anywhere.
"""
import math
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).parent))
import script  # noqa: E402

BUILD = Path(os.environ.get("FILM_BUILD", Path(__file__).parent / "build"))
TAIL = 1.0  # extra seconds rendered after each shot, used by the crossfades

GOLD = (1.0, 0.62, 0.22)      # matter we know
DARK = (0.42, 0.55, 1.0)      # dark matter
ELECTRON = (0.25, 0.9, 1.0)
TAU = math.tau


# ---------------------------------------------------------------- time
def ease(t, a, b):
    """0 before a, 1 after b, smooth in between."""
    x = np.clip((t - a) / (b - a), 0, 1)
    return x * x * x * (x * (6 * x - 15) + 10)


def cached(name, make):
    """Keep slow numpy assets on disk between runs."""
    path = BUILD / "cache" / f"{name}.npz"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, *map(np.asarray, make()))
    with np.load(path) as z:
        return [z[key] for key in z.files]


def mix(a, b, x):
    return np.asarray(a, float) * (1 - x) + np.asarray(b, float) * x


def pulse(t, t0, decay):
    return 0.0 if t < t0 else math.exp(-(t - t0) / decay)


def cues(shot):
    return script.clock(shot)[0]


# ---------------------------------------------------------------- scene
def new_scene(engine="EEVEE", samples=48, exposure=0.0, look="AgX - Medium High Contrast",
              bloom=(1.0, 0.5, 0.6), rays=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    r = s.render
    r.resolution_x, r.resolution_y, r.fps = 1920, 1080, script.FPS
    r.image_settings.file_format = "PNG"
    r.image_settings.compression = 15
    r.use_persistent_data = True
    if engine == "CYCLES":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in os.environ.get("FILM_GPU", "OPTIX HIP").split():      # NVIDIA, else AMD, else the processor
            prefs.compute_device_type = kind
            prefs.get_devices()
            for d in prefs.devices:
                d.use = d.type == kind
            if any(d.use for d in prefs.devices):
                break
        r.engine = "CYCLES"
        c = s.cycles
        c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "GPU", samples, True, 0.04
        c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
        c.denoising_use_gpu = True
        c.max_bounces, c.transmission_bounces, c.transparent_max_bounces = 8, 8, 16
        c.caustics_reflective = c.caustics_refractive = False
        c.sample_clamp_indirect = 8
    else:
        r.engine = "BLENDER_EEVEE"
        s.eevee.taa_render_samples = samples
        s.eevee.use_raytracing = rays
        s.eevee.shadow_pool_size = '1024'
        r.hair_type = 'STRIP'
        s.eevee.use_shadow_jitter_viewport = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = look
    s.view_settings.exposure = exposure
    s.world = bpy.data.worlds.new("World")
    s.world.node_tree.nodes.clear()
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.clip_start, cam.data.clip_end = 0.01, 5000
    s.collection.objects.link(cam)
    s.camera = cam
    if bloom:
        glow(s, *bloom)
    return s


def glow(scene, threshold, strength, size):
    tree = bpy.data.node_groups.new("Glow", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers, glare, out = (tree.nodes.new(k) for k in
                          ("CompositorNodeRLayers", "CompositorNodeGlare", "NodeGroupOutput"))
    for key, value in dict(Type="Bloom", Quality="High", Threshold=threshold,
                           Strength=strength, Size=size).items():
        glare.inputs[key].default_value = value
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], out.inputs[0])
    scene.compositing_node_group = tree


def look(eye, target, lens=35, roll=0.0, focus=None, fstop=2.8):
    cam = bpy.context.scene.camera
    eye, target = Vector(eye), Vector(target)
    q = (target - eye).to_track_quat("-Z", "Y")
    cam.matrix_world = Matrix.Translation(eye) @ q.to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, "Z")
    cam.data.lens = lens
    cam.data.dof.use_dof = focus is not None
    if focus is not None:
        cam.data.dof.focus_distance = focus if isinstance(focus, (int, float)) else (Vector(focus) - eye).length
        cam.data.dof.aperture_fstop = fstop


def link(name, data):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def light(kind, loc, energy, color=(1, 1, 1), size=1.0, target=None, **kw):
    data = bpy.data.lights.new(kind, kind)
    data.energy, data.color = energy, color
    if kind == "AREA":
        data.shape, data.size = "DISK", size
    elif kind == "SUN":
        data.angle = size
    else:
        data.shadow_soft_size = size
    for k, v in kw.items():
        setattr(data, k, v)
    ob = link(kind, data)
    ob.location = loc
    if target is not None:
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


# ---------------------------------------------------------------- nodes
def _put(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        socket.id_data.links.new(value, socket)
    elif socket.type == "RGBA" and len(value) == 3:
        socket.default_value = (*value, 1)
    else:
        socket.default_value = value


class Nodes:
    """n("TexNoise", Scale=4) adds a node and returns an output socket.

    Keywords are inputs (spaces as underscores) or node properties;
    positional arguments fill the inputs in order.
    """

    def __init__(self, tree):
        self.tree = tree

    def __call__(self, kind, *args, out=0, **kw):
        node = self.tree.nodes.new("ShaderNode" + kind)
        inputs = {k: v for k, v in kw.items() if k.replace("_", " ") not in node.inputs}
        for k, v in inputs.items():
            setattr(node, k, v)
        for i, v in enumerate(args):
            if v is not None:
                _put(node.inputs[i], v)
        for k, v in kw.items():
            if k not in inputs:
                _put(node.inputs[k.replace("_", " ")], v)
        return node.outputs[out]

    def math(self, op, *args, clamp=False):
        return self("Math", *args, operation=op, use_clamp=clamp)

    def ramp(self, fac, *stops, interpolation="EASE"):
        out = self("ValToRGB", fac)
        ramp = out.node.color_ramp
        ramp.interpolation = interpolation
        while len(ramp.elements) < len(stops):
            ramp.elements.new(0.5)
        for e, (pos, color) in zip(ramp.elements, stops):
            e.position = pos
            e.color = (*([color] * 3 if isinstance(color, (int, float)) else color), 1)
        return out

    def disc(self):
        """0 at the heart of a point, 1 at its edge."""
        if bpy.context.scene.render.engine != "CYCLES":
            return self("VectorMath", self("Attribute", attribute_name="corner", out="Vector"), operation="LENGTH", out="Value")
        d = self("VectorMath", self("NewGeometry", out="Position"), self("PointInfo", out="Position"), operation="SUBTRACT")
        across = self("VectorMath", self("VectorMath", d, self("NewGeometry", out="Incoming"), operation="CROSS_PRODUCT"), operation="LENGTH", out="Value")
        return self.math("DIVIDE", across, self("PointInfo", out="Radius"))

    def blend(self, fac, a, b, mode="MIX"):
        out = self("MixRGB", fac, a, b, blend_type=mode)
        return out


def material(name, build, **props):
    """build(n) returns the surface shader socket."""
    m = bpy.data.materials.new(name)
    m.node_tree.nodes.clear()
    n = Nodes(m.node_tree)
    out = m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    m.node_tree.links.new(build(n), out.inputs["Surface"])
    m.cycles.emission_sampling = "NONE"     # glowing surfaces are pictures; lamps do the lighting
    for k, v in props.items():
        setattr(m, k, v)
    return m


def principled(name, color, rough=0.5, metal=0.0, **kw):
    return material(name, lambda n: n("BsdfPrincipled", Base_Color=color, Roughness=rough,
                                      Metallic=metal, **kw))


def emitter(name, strength=1.0):
    """Round glowing points; colour and alpha come from their 'col' attribute."""
    def build(n):
        col = n("Attribute", attribute_name="col", out="Color")
        alpha = n("Attribute", attribute_name="col", out="Alpha")
        alpha = n.math("MULTIPLY", alpha, n("MapRange", n.disc(), 0.85, 1.0, 1.0, 0.0))
        return n("MixShader", alpha, n("BsdfTransparent"), n("Emission", col, strength))
    return material(name, build, surface_render_method="DITHERED")


def atom(name, strength=1.0):
    """A helium atom: a small lamp with a bright heart and an amber edge."""
    def build(n):
        d = n.disc()
        tint = n.ramp(d, (0.0, (1.0, 0.93, 0.74)), (0.55, (1.0, 0.66, 0.26)), (1.0, (0.50, 0.14, 0.02)))
        level = n("SeparateColor", n("Attribute", attribute_name="col", out="Color"))
        return n("MixShader", n("MapRange", d, 0.92, 1.0, 1.0, 0.0), n("BsdfTransparent"), n("Emission", tint, n.math("MULTIPLY", level, strength)))
    return material(name, build, surface_render_method="DITHERED")


def additive(name, strength=1.0):
    """Light that adds to what is behind it: beams, haze, dust."""
    def build(n):
        col = n("Attribute", attribute_name="col", out="Color")
        alpha = n("Attribute", attribute_name="col", out="Alpha")
        return n("AddShader", n("BsdfTransparent"), n("Emission", col, n.math("MULTIPLY", alpha, strength)))
    return material(name, build, surface_render_method="BLENDED", use_transparency_overlap=True)


def world(build):
    tree = bpy.context.scene.world.node_tree
    n = Nodes(tree)
    out = tree.nodes.new("ShaderNodeOutputWorld")
    tree.links.new(build(n), out.inputs["Surface"])
    return n


# ---------------------------------------------------------------- geometry
def mesh(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts).tolist(), [], [list(map(int, f)) for f in faces])
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.update()
    if mat:
        me.materials.append(mat)
    return link(name, me)


def lathe(name, profile, mat, seg=96, shape=None):
    """Spin (radius, height) pairs around z. shape(angle, i) can bend them."""
    profile = np.asarray(profile, float)
    a = np.arange(seg) * TAU / seg
    k = len(profile)
    r = np.tile(profile[:, 0], (seg, 1))
    z = np.tile(profile[:, 1], (seg, 1))
    if shape:
        r, z = shape(a[:, None], r, z)
    v = np.stack([r * np.cos(a)[:, None], r * np.sin(a)[:, None], z], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(seg), np.arange(k - 1), indexing="ij")
    i2 = (i + 1) % seg
    f = np.stack([i * k + j, i2 * k + j, i2 * k + j + 1, i * k + j + 1], -1).reshape(-1, 4)
    return mesh(name, v, f, mat)


def sphere(name, r, mat, loc=(0, 0, 0), seg=64):
    a = np.linspace(-np.pi / 2, np.pi / 2, seg // 2 + 1)
    ob = lathe(name, np.stack([r * np.cos(a), r * np.sin(a)], -1), mat, seg)
    ob.location = loc
    return ob


def box(name, size, loc, mat, bevel=0.0):
    x, y, z = np.asarray(size, float) / 2
    v = [(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = mesh(name, v, f, mat, smooth=False)
    ob.location = loc
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
    return ob


def tube(name, path, radius, mat, seg=16):
    """A swept tube; radius is a number or one value per point."""
    p = np.asarray(path, float)
    r = np.broadcast_to(np.asarray(radius, float), len(p))
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
    up = np.array([0, 0, 1.0]) if abs(d[0, 2]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(d, up)
    u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-12
    w = np.cross(d, u)
    a = np.arange(seg) * TAU / seg
    v = (p[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * u[:, None]
                                          + np.sin(a)[None, :, None] * w[:, None])).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(len(p) - 1), np.arange(seg), indexing="ij")
    j2 = (j + 1) % seg
    f = np.stack([i * seg + j, i * seg + j2, (i + 1) * seg + j2, (i + 1) * seg + j], -1).reshape(-1, 4)
    caps = [tuple(range(seg)), tuple(range((len(p) - 1) * seg, len(p) * seg))]
    return mesh(name, v, [*map(tuple, f), *caps], mat)


class Points:
    """A cloud of round points with position, radius and colour per point."""

    def __init__(self, name, n, mat):
        self.n, self.flat = n, bpy.context.scene.render.engine != "CYCLES"
        self.data = squares(name, n) if self.flat else bpy.data.pointclouds.new(name)
        if not self.flat:
            self.data.resize(n)
            self.data.attributes.new("radius", "FLOAT", "POINT")
        self.data.attributes.new("col", "FLOAT_COLOR", "POINT")
        self.data.materials.append(mat)
        self.pos, self.radius = np.zeros((n, 3)), np.zeros(n)
        self.ob = link(name, self.data)
        self.ob.visible_shadow = False          # lights and thin air; shadows cost most of an EEVEE frame
        self.all.append(self)
    all = []

    def set(self, pos=None, radius=None, col=None):
        a = self.data.attributes
        if pos is not None:
            self.pos = np.ascontiguousarray(pos, np.float32)
        if radius is not None:
            self.radius = np.broadcast_to(np.float32(radius), self.n).copy()
        if not self.flat:
            a["position"].data.foreach_set("vector", self.pos.ravel())
            a["radius"].data.foreach_set("value", self.radius)
        if col is not None:
            rgba = _rgba(col, self.n)
            a["col"].data.foreach_set("color", np.repeat(rgba.reshape(-1, 4), 4, 0).ravel() if self.flat else rgba)
        self.data.update_tag()
        return self

    def face(self, camera):
        """Turn every square towards the lens."""
        to = self.ob.matrix_world.inverted() @ camera.matrix_world
        away = unit(self.pos - np.array(to.translation) + 1e-9)
        right = unit(np.cross(away, np.array(to.col[1][:3])))
        up = np.cross(right, away)
        r = 0.7 * self.radius[:, None, None]
        self.data.attributes["position"].data.foreach_set("vector", np.float32(
            self.pos[:, None] + r * (CORNERS[:, :1] * right[:, None] + CORNERS[:, 1:2] * up[:, None])).ravel())
        self.data.update_tag()


CORNERS = np.array([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], np.float32)


def squares(name, n):
    """n loose squares for EEVEE: some drivers join the points of a real point cloud into beams."""
    me = bpy.data.meshes.new(name)
    me.vertices.add(4 * n)
    me.loops.add(4 * n)
    me.loops.foreach_set("vertex_index", np.arange(4 * n, dtype=np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(0, 4 * n, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.attributes.new("corner", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.tile(CORNERS, (n, 1)).ravel())
    return me


class Lines:
    """n thin curves with k points each; colour and alpha per point."""

    def __init__(self, name, n, k, mat):
        self.data = bpy.data.hair_curves.new(name)
        self.data.add_curves([k] * n)
        self.n, self.k = n, k
        for key, kind in (("radius", "FLOAT"), ("col", "FLOAT_COLOR")):
            if key not in self.data.attributes:
                self.data.attributes.new(key, kind, "POINT")
        self.data.materials.append(mat)
        self.ob = link(name, self.data)
        self.ob.visible_shadow = False          # lights and thin air; shadows cost most of an EEVEE frame

    def set(self, pos=None, radius=None, col=None):
        a, m = self.data.attributes, self.n * self.k
        if pos is not None:
            a["position"].data.foreach_set("vector", np.ascontiguousarray(pos, np.float32).ravel())
        if radius is not None:
            a["radius"].data.foreach_set("value", np.broadcast_to(np.float32(radius), (self.n, self.k)).ravel().copy())
        if col is not None:
            a["col"].data.foreach_set("color", _rgba(np.broadcast_to(col, (self.n, self.k, 4)).reshape(m, 4), m))
        self.data.update_tag()
        return self


def _rgba(col, n):
    col = np.asarray(col, np.float32)
    if col.shape[-1] == 3:
        col = np.concatenate([col, np.ones((*col.shape[:-1], 1), np.float32)], -1)
    return np.broadcast_to(col, (n, 4)).astype(np.float32).ravel()


def scatter(name, proto, pos, rot=None, scale=1.0):
    """Instance an object on points. rot is an array of Euler angles."""
    n = len(pos)
    ob = mesh(name, pos, [])
    at = ob.data.attributes
    at.new("rot", "FLOAT_VECTOR", "POINT").data.foreach_set(
        "vector", np.float32(np.zeros((n, 3)) if rot is None else rot).ravel())
    at.new("size", "FLOAT", "POINT").data.foreach_set("value", np.broadcast_to(np.float32(scale), n).copy())
    g = bpy.data.node_groups.new(name, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    add = g.nodes.new
    gi, go, inst, info = add("NodeGroupInput"), add("NodeGroupOutput"), add("GeometryNodeInstanceOnPoints"), add("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = proto
    for key, kind, socket in (("rot", "FLOAT_VECTOR", "Rotation"), ("size", "FLOAT", "Scale")):
        a = add("GeometryNodeInputNamedAttribute")
        a.data_type = kind
        a.inputs["Name"].default_value = key
        g.links.new(a.outputs["Attribute"], inst.inputs[socket])
    g.links.new(gi.outputs[0], inst.inputs["Points"])
    g.links.new(info.outputs["Geometry"], inst.inputs["Instance"])
    g.links.new(inst.outputs[0], go.inputs[0])
    ob.modifiers.new("Scatter", "NODES").node_group = g
    proto.hide_render = True
    return ob


def image(name, pixels):
    """numpy (h, w, 3 or 4), row 0 at the bottom, linear light."""
    h, w = pixels.shape[:2]
    if pixels.shape[2] == 3:
        pixels = np.concatenate([pixels, np.ones((h, w, 1))], -1)
    img = bpy.data.images.new(name, w, h, float_buffer=True, alpha=True)
    img.colorspace_settings.name = "Linear Rec.709"
    img.pixels.foreach_set(np.float32(pixels).ravel())
    img.update()
    return img


def plane(name, size, mat, loc=(0, 0, 0), rot=(0, 0, 0)):
    w, h = size
    ob = mesh(name, [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)],
              [(0, 1, 2, 3)], mat, smooth=False)
    uv = ob.data.uv_layers.new(name="UV")
    uv.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    ob.location, ob.rotation_euler = loc, rot
    return ob


# ---------------------------------------------------------------- noise
def fbm(shape, octaves=6, seed=0, tile=False, gain=0.5, base=2):
    """Smooth fractal noise in 0..1 on a 2D grid (tile: wraps left-right)."""
    rng = np.random.default_rng(seed)
    h, w = shape
    y, x = np.linspace(0, 1, h, endpoint=False), np.linspace(0, 1, w, endpoint=False)
    out, amp, total = np.zeros(shape), 1.0, 0.0
    for o in range(octaves):
        c = base * 2 ** o
        ch, cw = c, max(1, round(c * w / h))
        g = rng.random((ch + 2, cw + 2))
        if tile:
            g[:, cw] = g[:, 0]
            g[:, cw + 1] = g[:, 1]
        fy, fx = y * ch, x * cw
        iy, ix = fy.astype(int), fx.astype(int)
        ty, tx = fy - iy, fx - ix
        ty, tx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
        a = g[iy][:, ix] * (1 - tx) + g[iy][:, ix + 1] * tx
        b = g[iy + 1][:, ix] * (1 - tx) + g[iy + 1][:, ix + 1] * tx
        out += amp * (a * (1 - ty)[:, None] + b * ty[:, None])
        total += amp
        amp *= gain
    return out / total


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def sphere_dirs(n, rng):
    return unit(rng.normal(size=(n, 3)))


# ---------------------------------------------------------------- render
def run(shots):
    """blender -b -P <file> -- shot [--at t t ...] [--scale 50] [--samples n]"""
    args = sys.argv[sys.argv.index("--") + 1:]
    name, opt, key = args[0], {}, None
    for a in args[1:]:
        if a.startswith("--"):
            key = a[2:]
            opt[key] = []
        else:
            opt[key].append(float(a))
    update = shots[name]()
    s = bpy.context.scene
    if "scale" in opt:
        s.render.resolution_percentage = int(opt["scale"][0])
    if "samples" in opt:
        n = int(opt["samples"][0])
        if s.render.engine == "CYCLES":
            s.cycles.samples = n
        else:
            s.eevee.taa_render_samples = n
    frames = round((script.clock(name)[1] + TAIL) * script.FPS)
    if "at" in opt:
        folder, todo = BUILD / "stills", [round(t * script.FPS) for t in opt["at"]]
    else:
        folder, todo = BUILD / "frames" / name, range(frames)
    if s.render.use_motion_blur:
        cam = s.camera
        cam.rotation_mode = "QUATERNION"
        span = range(-1, frames + 1) if "at" not in opt else sorted({f + d for f in todo for d in (-1, 0, 1)})
        for f in span:
            update(f / script.FPS)
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_quaternion", frame=f)
    folder.mkdir(parents=True, exist_ok=True)
    for f in todo:
        path = folder / (f"{name}_{f / script.FPS:05.1f}.png" if "at" in opt else f"{f:04d}.png")
        if "at" not in opt and path.exists():
            continue
        s.frame_set(f)
        update(f / script.FPS)
        bpy.context.view_layer.update()
        for p in Points.all:
            if p.flat:
                p.face(s.camera)
        # a frame gets its name only when it is whole and on the disk, so a render resumes cleanly even after a power cut
        part = folder / "part.png"
        s.render.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        with open(part, "rb+") as f_:
            os.fsync(f_.fileno())
        os.replace(part, path)

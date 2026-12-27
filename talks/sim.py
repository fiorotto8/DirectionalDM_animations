"""The physics behind the drawn clips: small Monte Carlos, numpy only.

Sky directions are unit vectors in galactic axes: x to the galactic centre, y along the rotation, z to the north pole.
Run this file to check the numbers quoted in README.md.
"""
import numpy as np

# ---------------------------------------------------------------- dark matter
V0, VESC, VPEC = 238.0, 544.0, np.array([11.1, 12.2, 7.3])      # km/s, standard halo model
VSUN = np.array([0, V0, 0]) + VPEC
C = 299792.458
WIMP, FLUORINE = 10.0, 17.69                                    # GeV
THRESHOLD = 3.0                                                 # keV
CYGNUS = VSUN / np.linalg.norm(VSUN)


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def tilt(axis, cos, rng):
    """Turn each axis by the angle whose cosine is given, around a random azimuth."""
    a = unit(np.cross(axis, rng.normal(size=axis.shape)))
    return axis * cos[:, None] + a * np.sqrt(np.clip(1 - cos ** 2, 0, None))[:, None]


def wimp_recoils(n):
    """Recoil directions and energies (keV) from elastic scattering, isotropic in the centre of mass."""
    rng = np.random.default_rng(1)
    dirs, energy = [], []
    while sum(map(len, energy)) < n:
        v = rng.normal(scale=V0 / np.sqrt(2), size=(20 * n, 3))
        v = v[np.linalg.norm(v, axis=1) < VESC] - VSUN
        speed = np.linalg.norm(v, axis=1)
        keep = rng.random(len(v)) < speed / (VESC + np.linalg.norm(VSUN))         # rate goes with the speed
        v, speed = v[keep], speed[keep]
        u = rng.random(len(v))
        mu = WIMP * FLUORINE / (WIMP + FLUORINE)
        e = 2e6 * mu ** 2 * (speed / C) ** 2 / FLUORINE * u
        ok = e > THRESHOLD
        dirs.append(tilt(unit(v[ok]), np.sqrt(u[ok]), rng))
        energy.append(e[ok])
    return np.concatenate(dirs)[:n], np.concatenate(energy)[:n]


def isotropic(n):
    return unit(np.random.default_rng(2).normal(size=(n, 3)))


# ---------------------------------------------------------------- solar neutrinos
def neutrino_cosines(n):
    """cos(angle between the recoil and the neutrino) for boron-8 neutrinos scattering coherently."""
    rng = np.random.default_rng(3)
    e = np.linspace(0.1, 15.0, 600)
    flux = e ** 2 * (15.1 - e) ** 2.75 * e ** 2                 # boron-8 spectrum times the cross section's E^2
    cdf = np.cumsum(flux) / flux.sum()
    out = np.empty(0)
    while len(out) < n:
        en = np.interp(rng.random(20 * n), cdf, e)
        x = rng.random(len(en))                                 # x = E/Emax, density proportional to 1 - x
        keep = rng.random(len(en)) < 1 - x
        er = 2e3 * en ** 2 / (FLUORINE * 1e3) * x                 # keV
        out = np.concatenate([out, np.sqrt(x[keep & (er > THRESHOLD)])])
    return out[:n]


OBLIQ = np.radians(23.4393)


def equatorial_to_galactic(v):
    pole, centre = np.radians([192.85948, 27.12825]), np.radians([266.40510, -28.93617])
    def d(ra, dec):
        return np.array([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)])
    z, x = d(*pole), d(*centre)
    x = unit(x - z * (x @ z))
    return v @ np.stack([x, np.cross(z, x), z], 1)


def sun_direction(day):
    """Where the Sun is in the sky, day = days after 1 January 2026 (good to a hundredth of a degree)."""
    n = 9497.0 - 0.5 + np.asarray(day, float)                   # days from J2000
    L, g = np.radians(280.460 + 0.9856474 * n), np.radians(357.528 + 0.9856003 * n)
    lam = L + np.radians(1.915) * np.sin(g) + np.radians(0.020) * np.sin(2 * g)
    return equatorial_to_galactic(np.stack([np.cos(lam), np.cos(OBLIQ) * np.sin(lam), np.sin(OBLIQ) * np.sin(lam)], -1))


# ---------------------------------------------------------------- sky maps
def lonlat(v):
    return np.arctan2(v[..., 1], v[..., 0]), np.arcsin(np.clip(v[..., 2], -1, 1))


def mollweide(lon, lat):
    """x in -2..2 with longitude growing to the left, y in -1..1."""
    th = np.array(lat, float)
    for _ in range(30):
        th -= (2 * th + np.sin(2 * th) - np.pi * np.sin(lat)) / np.maximum(2 + 2 * np.cos(2 * th), 1e-6)
    lon = (np.asarray(lon) + np.pi) % (2 * np.pi) - np.pi
    return -2 / np.pi * lon * np.cos(th), np.sin(th)


def map_grid(h):
    """Directions seen by the pixels of a map h pixels high; the mask is 1 inside."""
    y, x = np.mgrid[0:h, 0:2 * h]
    x, y = (x + 0.5) / h * 2 - 2, 1 - (y + 0.5) / h * 2
    inside = x ** 2 / 4 + y ** 2 < 1
    th = np.arcsin(np.clip(y, -1, 1))
    lat = np.arcsin(np.clip((2 * th + np.sin(2 * th)) / np.pi, -1, 1))
    lon = -np.pi * x / (2 * np.maximum(np.cos(th), 1e-6))
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1), inside


def density(grid, events, width=12.0, steps=None):
    """Events per steradian over isotropy, smoothed by width degrees; with steps, a cumulative (unnormalised) stack."""
    k = 1 / np.radians(width) ** 2
    norm = 4 * np.pi * k / (2 * np.pi * (1 - np.exp(-2 * k)))
    flat = grid.reshape(-1, 3).astype(np.float32)
    edges = [0, len(events)] if steps is None else [0, *steps]
    out, total = [], np.zeros(len(flat), np.float32)
    for a, b in zip(edges[:-1], edges[1:]):
        for c in range(a, b, 200):
            total = total + np.exp(k * (flat @ events[c:min(b, c + 200)].T.astype(np.float32) - 1)).sum(1) * norm
        out.append(total.reshape(grid.shape[:2]))
    return out[0] / len(events) if steps is None else np.stack(out)


# ---------------------------------------------------------------- tracks in He:CF4 60:40, 900 mbar, 293 K
PIXEL = 0.0155                                                  # cm
W = 0.035                                                       # keV for one electron-ion pair
RHO = 1.39e-3
ATOMS = ((2, 1.335e19, 0.0418, 4.0026), (6, 0.890e19, 0.078, 12.011), (9, 3.56e19, 0.115, 18.998))   # Z, per cm3, J in keV, A


def electron_track(energy, rng, start=(0, 0, 0), direction=None):
    """Single-scattering Monte Carlo: screened Rutherford deflections, continuous Bethe losses (Joy and Luo)."""
    p, d = np.array(start, float), unit(rng.normal(size=3)) if direction is None else unit(np.array(direction, float))
    e, pos, dep = float(energy), [p.copy()], []
    while e > 0.3:
        rate = []
        for z, n, _, _ in ATOMS:
            al = 3.4e-3 * z ** 0.67 / e
            rate.append((n * 5.21e-21 * z ** 2 / e ** 2 * 4 * np.pi / (al * (1 + al)) * ((e + 511) / (e + 1024)) ** 2, al))
        total = sum(r for r, _ in rate)
        step = min(rng.exponential(1 / total), 0.05)
        loss = sum(78500 * n * a / 6.022e23 / RHO * z / a / e * np.log(1.166 * (e + 0.85 * j) / j) for z, n, j, a in ATOMS) * RHO * step
        loss = min(loss, e)
        p = p + d * step
        e -= loss
        pos.append(p.copy())
        dep.append(loss)
        if step < 0.05:
            al = rng.choice([a for _, a in rate], p=[r / total for r, _ in rate])
            r = rng.random()
            d = tilt(d[None], np.array([1 - 2 * al * r / (1 + al - r)]), rng)[0]
    return np.array(pos), np.array(dep)


def quench(e):
    """Share of a helium recoil's energy that ends in ionisation (rough)."""
    return 0.9 * e / (e + 8)


def helium_track(energy, rng, start=(0, 0, 0), direction=None):
    """energy in keV; about 1.1 mm at 100 keV; the ionisation is densest where the recoil starts."""
    d = unit(rng.normal(size=3)) if direction is None else unit(np.array(direction, float))
    length, n = 0.11 * (energy / 100) ** 0.75 * rng.normal(1, 0.08), 40
    s = np.linspace(0, 1, n)
    dirs = unit(d + np.cumsum(rng.normal(size=(n, 3)) * 0.05 * (1 + 3 * s[:, None]), 0))
    pos = np.array(start, float) + np.concatenate([np.zeros((1, 3)), np.cumsum(dirs * length / n, 0)])
    dep = 1.25 - 0.9 * s
    return pos, dep / dep.sum() * energy * quench(energy)


def mip_track(a, b, rng):
    """A straight line from a to b that now and then frees a faster electron."""
    a, b = np.array(a, float), np.array(b, float)
    length = np.linalg.norm(b - a)
    n = max(2, int(length / 0.03))
    pos = a + (b - a) * np.linspace(0, 1, n + 1)[:, None]
    parts = [(pos, rng.gamma(0.6, 1.7 * length / n / 0.6, n))]
    for _ in range(rng.poisson(0.10 * length)):
        t = 1 / rng.uniform(1 / 60, 1 / 1.0)                    # keV, falling as 1/T^2
        parts.append(electron_track(t, rng, a + (b - a) * rng.random()))
    return parts


def electrons(parts, rng):
    """Positions of the freed electrons along the pieces of a track."""
    out = []
    for pos, dep in parts:
        k = rng.poisson(dep / W)
        i = np.repeat(np.arange(len(dep)), k)
        out.append(pos[i] + (pos[i + 1] - pos[i]) * rng.random(len(i))[:, None])
    return np.concatenate(out)


def picture(xyz, shape, rng, z, corner=(0, 0), light=20.0, noise=0.7):
    """What the camera sees after a drift of z cm: diffusion, gain spread, photon counting, sensor noise."""
    img = np.zeros(shape)
    if len(xyz):
        k = rng.poisson(light * rng.exponential(1.0, len(xyz)))
        sigma = np.sqrt(0.030 ** 2 + 0.010 ** 2 * z)            # cm: the GEMs, then 100 um per sqrt(cm)
        spread = rng.normal(size=(len(xyz), 2)) * 0.010 * np.sqrt(z)
        at = np.repeat(xyz[:, :2] + spread, k, 0) + rng.normal(size=(k.sum(), 2)) * np.sqrt(max(sigma ** 2 - 1e-4 * z, 0))
        img = np.histogram2d(at[:, 1], at[:, 0], bins=shape, range=((corner[1], corner[1] + shape[0] * PIXEL), (corner[0], corner[0] + shape[1] * PIXEL)))[0]
    return img + rng.normal(scale=noise, size=shape)


def light_density(xyz, rng, z):
    """Energy (keVee) and energy per lit pixel of one track, as in an analysis."""
    lo = xyz[:, :2].min(0) - 0.4
    shape = tuple(int(np.ceil(s / PIXEL)) for s in (np.ptp(xyz[:, 1]) + 0.8, np.ptp(xyz[:, 0]) + 0.8))
    img = picture(xyz, shape, rng, z, lo)
    c = np.cumsum(np.cumsum(np.pad(img, ((3, 2), (3, 2))), 0), 1)
    smooth = (c[5:, 5:] - c[:-5, 5:] - c[5:, :-5] + c[:-5, :-5]) / 25
    hits = (smooth > 0.8).sum()
    e = img[smooth > 0.8].sum() / 20 * W
    return e, e / hits


def population(kind, n, seed):
    """n events of one kind -> their (energy, light density)."""
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        z = rng.uniform(5, 45)
        if kind == "nuclear":
            parts = [helium_track(np.exp(rng.uniform(np.log(12), np.log(130))), rng)]
        elif kind == "electron":
            parts = [electron_track(rng.uniform(4, 100), rng)]
        else:
            a = rng.uniform(4, 45)
            parts = mip_track((0, 0, 0), unit(rng.normal(size=3) * [1, 1, 0.4]) * a, rng)
        xyz = electrons(parts, rng)
        if len(xyz) > 30:
            e, d = light_density(xyz, rng, z)
            if e < 105:
                out.append((e, d))
    return np.array(out)


if __name__ == "__main__":
    from multiprocessing import Pool
    d, e = wimp_recoils(20000)
    back = np.degrees(np.arccos(np.clip(-d @ CYGNUS, -1, 1)))
    l, b = np.degrees(lonlat(CYGNUS))
    print(f"wind from l={l:.1f} b={b:.1f} at {np.linalg.norm(VSUN):.0f} km/s; recoils above 3 keV: {np.mean(back < 90):.0%} point back to the Cygnus half, mean energy {e.mean():.1f} keV")
    assert np.mean(back < 90) > 0.9 and np.linalg.norm(isotropic(20000).mean(0)) < 0.02
    sep = np.degrees(np.arccos(sun_direction(np.arange(365)) @ CYGNUS))
    day = lambda k: str(np.datetime64("2026-01-01") + np.timedelta64(int(k), "D"))
    print(f"Sun to Cygnus: {sep.min():.0f} deg on {day(sep.argmin())}, {sep.max():.0f} deg on {day(sep.argmax())}")
    x = neutrino_cosines(20000)
    print(f"neutrino recoils above 3 keV: half within {np.degrees(np.arccos(np.median(x))):.0f} deg of the neutrino")
    # the centre and pole of the Galaxy land where they should
    assert np.allclose(equatorial_to_galactic(np.array([np.cos(np.radians(-28.93617)) * np.cos(np.radians(266.4051)), np.cos(np.radians(-28.93617)) * np.sin(np.radians(266.4051)), np.sin(np.radians(-28.93617))])), [1, 0, 0], atol=1e-3)
    rng = np.random.default_rng(0)
    for en in (10, 35, 70):
        tr = [electron_track(en, rng) for _ in range(20)]
        print(f"electron {en} keV: path {np.mean([np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p, _ in tr]):.2f} cm, extent {np.mean([np.linalg.norm(p - p[0], axis=1).max() for p, _ in tr]):.2f} cm, energy kept {np.mean([q.sum() for _, q in tr]):.1f} keV")
    grid, inside = map_grid(200)
    m = density(grid, -d[:4000])
    assert abs(m[inside].mean() - 1) < 0.03                     # equal-area map: the mean density is that of isotropy
    print(f"peak of the dark-matter map: {m.max():.1f} times isotropy")
    with Pool(6) as pool:
        r = pool.starmap(population, [(k, 40, 5) for k in ("nuclear", "electron", "mip")])
    for k, a in zip(("nuclear", "electron", "mip"), r):
        mid = a[(a[:, 0] > 25) & (a[:, 0] < 60)]
        print(f"{k}: light density at 25-60 keVee {np.median(mid[:, 1]):.4f} keV per pixel ({len(mid)} events)")

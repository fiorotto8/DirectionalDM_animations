"""Music, sound effects and voices, all synthesised or mixed with numpy.

python sound.py  ->  build/mix-the-invisible-wind.wav (see make.py for the other names)
"""
import subprocess

import numpy as np

import script

SR = 48000
rng = np.random.default_rng(11)
START = script.starts()
TOTAL = sum(script.clock(s)[1] for s in script.SHOTS)
N = int((TOTAL + 1) * SR)
music, effects, voice = (np.zeros((N, 2), np.float32) for _ in range(3))


def at(shot, name=None, line=None):
    """Film time of a shot, of one of its events, or of the start of a line."""
    t = START[shot]
    if name:
        t += script.event(shot, name)
    if line is not None:
        t += script.clock(shot)[0][line][0]
    return t


def add(bus, t, x, gain=1.0, pan=0.0):
    """Lay a mono or stereo sound on a bus; pan -1 left, 1 right."""
    x = np.asarray(x, np.float32)
    if x.ndim == 1:
        a = (pan + 1) * np.pi / 4
        x = np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.414
    i = int(t * SR)
    if i < 0:
        x, i = x[-i:], 0
    x = x[:max(0, N - i)]
    bus[i:i + len(x)] += gain * x


def secs(d):
    return np.arange(int(d * SR), dtype=np.float32) / SR


def fast(n):
    """The next length that an FFT likes."""
    k = 2 ** int(np.ceil(np.log2(n)))
    return min(k, *(m * k // 8 for m in (5, 6) if m * k // 8 >= n), k)


def fade(n, a, r):
    """Smooth attack and release, in seconds."""
    t = np.arange(n) / SR
    up, down = np.clip(t / a, 0, 1), np.clip((n / SR - t) / r, 0, 1)
    return (np.sin(up * np.pi / 2) * np.sin(down * np.pi / 2)) ** 2


def band(x, lo, hi):
    """Soft band-pass by FFT."""
    size = fast(len(x))
    f = np.fft.rfftfreq(size, 1 / SR) + 1e-6
    g = np.float32(1 / np.sqrt(1 + (lo / f) ** 4) / np.sqrt(1 + (f / hi) ** 4))
    return np.fft.irfft(np.fft.rfft(np.float32(x), size, axis=0) * (g if x.ndim == 1 else g[:, None]), size, axis=0)[:len(x)]


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


# ---------------------------------------------------------------- instruments
def pad(notes, d, bright=1.0):
    """Slow strings: a few detuned voices, high harmonics rolled off."""
    t = secs(d)
    out = np.zeros((len(t), 2), np.float32)
    if not notes:
        return out
    x = np.arange(8192) / 8192 * 2 * np.pi
    for m in notes:
        f = hz(m)
        wave = np.float32(sum(np.sin(h * x) * h ** -(2.35 - 0.45 * bright) / 3 for h in range(1, 9) if f * h < 5000))
        for side in (0, 1):
            for cents in (-6, 0, 5):
                turns = np.arange(len(t)) * (f * 2 ** ((cents + 2.5 * (side - 0.5)) / 1200) / SR) + rng.random()
                turns += 0.0076 * np.sin(2 * np.pi * rng.uniform(3.8, 4.8) * t + rng.uniform(0, 6))
                out[:, side] += wave[(turns * 8192).astype(np.int64) & 8191]
    return out * fade(len(t), min(2.2, d * 0.35), min(2.6, d * 0.4))[:, None] / (len(notes) ** 0.7)


def key(m, d=5.0, vel=0.7):
    """A felt piano."""
    t = secs(d)
    f, x = hz(m), 0.0
    for h in range(1, 12):
        fh = f * h * np.sqrt(1 + 0.0004 * h * h)
        if fh > 9000:
            break
        x = x + np.sin(np.float32(2 * np.pi * fh) * t + h) * h ** -(2.4 - 0.9 * vel) * np.exp(-t * (0.55 + 0.35 * h) * (f / 260) ** 0.55)
    knock = band(rng.normal(size=len(t)), 150, 900) * np.exp(-t * 60) * 0.35
    return (x + knock) * np.clip(t / 0.006, 0, 1) * fade(len(t), 0.004, 0.5) * vel


def pluck(m, d=1.6, vel=0.6):
    """Pizzicato."""
    t, f = secs(d), hz(m)
    x = sum(np.sin(2 * np.pi * f * h * t) * h ** -1.5 * np.exp(-t * (4.5 + 2.6 * h)) for h in range(1, 9))
    return x * np.clip(t / 0.004, 0, 1) * vel


def bell(m, d=4.0, vel=0.5):
    t, f = secs(d), hz(m)
    x = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * k) for r, a, k in ((1, 1, 1.0), (2.0, 0.35, 1.8), (2.76, 0.28, 2.6), (5.4, 0.12, 5.0)) if f * r < 14000)
    return x * np.clip(t / 0.003, 0, 1) * vel * fade(len(t), 0.003, 0.4)


def boom(f=46, d=4.0):
    t = secs(d)
    return np.sin(2 * np.pi * (f * t + 9 * (1 - np.exp(-t * 7)) / 7)) * np.exp(-t * 1.5) * np.clip(t / 0.01, 0, 1)


# ---------------------------------------------------------------- score
# shot: chords (low note first); the bar follows the length of the shot
D = 50
SCORE = {
    "tree": [(38, 57, 62, 64), (35, 57, 62, 66), (43, 59, 62, 69), (38, 57, 62, 66)],
    "galaxy": [(34, 58, 62, 65), (41, 57, 60, 65), (36, 55, 60, 64), (38, 57, 60, 65, 69)],
    "scales": [(38, 57, 62, 65), (43, 58, 62, 67), (45, 57, 61, 64), (38, 53, 57, 62)],
    "apple": [(41, 57, 60, 64), (45, 57, 60, 64), (41, 57, 60, 71), (40, 55, 59, 64)],
    "bicycle": [(38, 57, 62, 66), (43, 59, 62, 67), (45, 57, 61, 64), (38, 57, 62, 66)],
    "sun": [(38, 57, 62, 65), (34, 58, 62, 65), (41, 57, 60, 65), (36, 55, 60, 64)],
    "swan": [(43, 59, 62, 66), (42, 57, 62, 66), (40, 55, 59, 66), (45, 57, 62, 64), (43, 59, 62, 69)],
    "mountain": [(38, 57, 62, 64), (34, 58, 62), (38, 57, 62)],
    "box": [(35, 54, 59, 62), (43, 55, 59, 62), (40, 55, 59, 64)],
    "billiards": [(40, 55, 59, 62), (45, 55, 61, 64), (38, 54, 57, 61), (35, 54, 59, 62), (43, 55, 59, 62), (40, 55, 59, 66), (35, 57, 62, 66)],
    "recoil": [(40, 59, 64), (43, 59, 62, 69), (45, 57, 64, 69), (47, 59, 62, 66)],
    "avalanche": [(40, 55, 59, 64), (45, 57, 61, 64, 69)],
    "photo": [(38,), (43, 59, 62, 66)],
    "leaves": [(38, 57, 62, 64), (43, 59, 62, 69), (45, 57, 61, 69), (35, 57, 62, 66), (43, 59, 62, 66)],
    "dawn": [(38, 57, 62, 66), (43, 59, 62, 69), (45, 57, 62, 64), (38, 57, 62, 66, 69)],
}
LEVEL = dict(tree=0.8, galaxy=1.0, scales=0.45, apple=0.75, bicycle=0.6, sun=1.15, swan=1.0, mountain=0.7, box=0.8,
             billiards=0.45, recoil=0.8, avalanche=0.95, photo=0.55, leaves=0.95, dawn=1.05)
MOTIF = [(0.0, 69), (1.0, 66), (1.5, 64), (3.0, 62)]        # the wind: it opens, returns and closes the film


def motif(t, beat, up=0, gain=0.30):
    for b, m in MOTIF:
        add(music, t + b * beat, key(m + up, 6, 0.55), gain, 0.1)


def write_music():
    for shot, chords in SCORE.items():
        t0, d = START[shot], script.clock(shot)[1]
        bar = d / len(chords)
        beat = bar / round(bar / 1.05)
        for i, ch in enumerate(chords):
            t = t0 + i * bar
            add(music, t - 0.8, pad(ch[1:], bar + 2.6), 0.050 * LEVEL[shot])
            add(music, t - 0.5, pad(ch[:1], bar + 1.8, 0.4), 0.075 * LEVEL[shot])
            beats = np.arange(0, bar - 0.1, beat)
            if shot in ("scales", "billiards"):                 # light feet
                for k, b in enumerate(beats):
                    if shot == "billiards" and at(shot, line=3) - 1 < t + b < at(shot, line=6):      # none in the dark
                        continue
                    add(music, t + b, pluck(ch[0] + 12 if k % 2 == 0 else ch[1 + k // 2 % (len(ch) - 1)], vel=0.5), 0.22, 0.25 * (-1) ** k)
                    if k % 2:
                        add(music, t + b + beat / 2, pluck(ch[-1] + 12, vel=0.35), 0.15, -0.3)
            elif shot in ("bicycle", "avalanche"):              # wheels
                for k, b in enumerate(np.arange(0, bar - 0.1, beat / 2)):
                    rise = 0.35 + 0.65 * (i + b / bar) / len(chords)
                    if shot == "bicycle" and t + b < at("bicycle", line=3):
                        continue
                    add(music, t + b, key(ch[1 + k % (len(ch) - 1)] + 12 * (k // 3 % 2), 3, 0.42 * rise), 0.16, 0.3 * np.sin(k))
            elif shot in ("galaxy", "swan", "sun"):             # stars
                for k, b in enumerate(beats):
                    add(music, t + b + rng.uniform(-0.03, 0.03), bell(ch[1 + (k * 2 + i) % (len(ch) - 1)] + (24 if k % 3 else 12), vel=0.35), 0.085, rng.uniform(-0.6, 0.6))
                if shot == "sun":
                    add(music, t, boom(hz(ch[0]), 3.5), 0.16)
            elif shot in ("box", "leaves"):                     # a heartbeat
                for b in beats[::2]:
                    add(music, t + b, key(ch[0] + 12, 2.5, 0.35), 0.16, -0.15)
    b = 1.05
    motif(at("tree") + 0.6, 1.0, gain=0.24)
    title = at("tree", line=4) + 1.9
    add(music, title, boom(36.7, 6), 0.40)
    add(music, title - 0.1, pad((50, 57, 62, 64, 69), 7.5, 1.3), 0.085)
    motif(title + 0.5, b, 12, 0.20)
    motif(at("swan", line=1) + 3.6, b, 0, 0.18)
    motif(at("photo", line=1) + 1.0, b, 12, 0.16)
    wind = at("leaves", line=2) + 1.3                            # "that is the wind."
    add(music, wind, boom(36.7, 6), 0.30)
    add(music, wind - 2.5, pad((57, 62, 66, 69, 74), 6.0, 1.4), 0.10)
    motif(wind + 0.2, b, 12, 0.22)
    end = at("dawn", line=1) + 3.6
    motif(end, 1.15, 0, 0.32)
    motif(end + 5.2, 1.25, 12, 0.18)
    add(music, end - 0.3, pad((38, 50, 57, 62, 66, 69), 11.5, 1.2), 0.12)


# ---------------------------------------------------------------- effects
def curve(points, d):
    """Breakpoints (time, value) to a smooth envelope of d seconds."""
    p = np.array(points, float)
    return np.interp(secs(d), p[:, 0], p[:, 1])


def slow_noise(d, rate, lo=0.0):
    k = rng.random(int(d * rate) + 3)
    return lo + (1 - lo) * np.interp(secs(d) * rate, np.arange(len(k)), k)


def breeze(t, env, leaves=0.0, body=1.0):
    """Wind, and the leaves in it."""
    d = len(env) / SR
    x = np.zeros((len(env), 2))
    for lo, hi, g in ((120, 380, 1.0), (350, 900, 0.55), (900, 2200, 0.22)):
        for s in (0, 1):
            x[:, s] += body * g * band(rng.normal(size=len(env)), lo, hi) * slow_noise(d, 0.9, 0.3) * env ** 1.2
    if leaves:
        for s in (0, 1):
            grain = np.repeat(rng.random(len(env) // 240 + 1) ** 5, 240)[:len(env)]
            grain = np.convolve(grain, np.hanning(200) / 100, "same")
            x[:, s] += leaves * band(rng.normal(size=len(env)), 2200, 9000) * (0.25 + 2.6 * grain) * env ** 1.6
    add(effects, t, x, 0.30)


def ticks(t, d, rate, lo, hi, gain):
    """A shower of tiny clicks; rate(x) per second with x from 0 to 1."""
    n = int(d * 200)
    for k in np.nonzero(rng.random(n) < np.array([rate(i / n) for i in range(n)]) / 200)[0]:
        f, dd = rng.uniform(lo, hi), secs(0.09)
        add(effects, t + k / 200, np.sin(2 * np.pi * f * dd) * np.exp(-dd * 70), gain * rng.uniform(0.3, 1), rng.uniform(-0.8, 0.8))


def clink(t, f, gain, pan=-0.3):
    d = secs(1.6)
    x = sum(a * np.sin(2 * np.pi * f * r * d) * np.exp(-d * k) for r, a, k in ((1, 1, 5), (2.71, 0.6, 7), (4.95, 0.35, 11), (7.8, 0.2, 18)))
    add(effects, t, x * np.clip(d / 0.001, 0, 1), gain, pan)


def write_effects():
    c = {s: script.clock(s) for s in script.SHOTS}
    # the tree: air, then a gust on "the leaves move"
    d, g = c["tree"][1] + 1, c["tree"][0][1][0]
    breeze(at("tree"), curve([(0, 0.25), (g, 0.3), (g + 1.6, 1.0), (g + 4, 0.55), (g + 7, 0.25), (d - 2, 0.2), (d, 0)], d), 0.55)
    # galaxy: a deep turning
    d = c["galaxy"][1] + 1
    low = band(rng.normal(size=(int(d * SR), 2)), 30, 110) * fade(int(d * SR), 2, 2)[:, None]
    add(effects, at("galaxy"), low, 0.35)
    fly = c["galaxy"][0][1][1] - 2.2
    breeze(at("galaxy") + fly, curve([(0, 0), (1.6, 0.8), (3.2, 0)], 3.2), 0.0, 0.7)
    # scales
    a0, a1 = c["scales"][0][1]
    for k, (t, f) in enumerate(((a0 - 0.15, 620), (a0 + 0.28 * (a1 - a0), 840), (a0 + 0.53 * (a1 - a0), 980), (a0 + 0.70 * (a1 - a0), 1250), (a0 + 0.84 * (a1 - a0), 1180))):
        clink(at("scales") + t + 0.42, f, 0.050 - 0.006 * k)
    add(effects, at("scales", "dark"), boom(41, 4.5), 0.42, 0.3)
    clink(at("scales", "dark") + 0.1, 330, 0.035, 0.4)
    # apple: a stream, then glass
    d = c["apple"][1] + 1
    breeze(at("apple"), curve([(0, 0), (c["apple"][0][1][0] + 2, 0.05), (c["apple"][0][1][1], 0.5), (d - 2, 0.45), (d, 0)], d), 0.0, 0.7)
    g0, g1 = c["apple"][0][2][1] - 1.0, c["apple"][0][3][1] + 0.4
    for k in range(26):
        add(effects, at("apple") + g0 + (g1 - g0) * k / 26, bell(86 + [0, 2, 4, 7, 9, 12][k % 6], 2.2, 0.3), 0.022, 0.9 - 1.8 * k / 26)
    # bicycle: silence, then spokes, chain and wind
    ride = c["bicycle"][0][3][1] - 0.2
    d = c["bicycle"][1] - ride + 1
    env = curve([(0, 0), (3.0, 0.9), (d - 1.2, 0.8), (d, 0)], d)
    breeze(at("bicycle") + ride, env, 0.0, 1.0)
    phase = np.cumsum(env * 21 / SR)
    tick = np.exp(-((phase % 1) * 26)) * band(rng.normal(size=len(env)), 1800, 6000) * env
    add(effects, at("bicycle") + ride, tick, 0.10, 0.2)
    clink(at("bicycle") + ride - 0.1, 1760, 0.05, 0.1)
    clink(at("bicycle") + ride + 0.12, 1760, 0.04, 0.1)
    # sun
    d = c["sun"][1] + 1
    add(effects, at("sun"), band(rng.normal(size=(int(d * SR), 2)), 25, 95) * fade(int(d * SR), 1.5, 1.5)[:, None], 0.50)
    h = c["sun"][0][2][0]
    breeze(at("sun"), curve([(0, 0.12), (h, 0.2), (h + 2.5, 0.9), (d - 1, 0.6), (d, 0)], d), 0.0, 0.9)
    # swan: night air
    d = c["swan"][1] + 1
    breeze(at("swan"), curve([(0, 0.2), (c["swan"][0][2][0], 0.2), (c["swan"][0][2][1], 0.6), (d - 2, 0.35), (d, 0)], d), 0.12, 0.6)
    # mountain: the rain above, the quiet below
    r0, r1 = c["mountain"][0][1][0], c["mountain"][0][2][1]
    ticks(at("mountain") + r0 - 0.5, r1 - r0 + 1.5, lambda x: 75 * np.sin(np.pi * min(1, x * 1.05)) ** 0.7 * (1 - x) ** 0.8, 2500, 7000, 0.060)
    d = c["mountain"][1] + 2
    add(effects, at("mountain"), band(rng.normal(size=(int(d * SR), 2)), 35, 130) * curve([(0, 0), (r1 - 3, 0.1), (r1, 1), (d - 2, 0.8), (d, 0)], d)[:, None], 0.35)
    for t in (3.6, 1.7, 0.6):                                                                  # drops in the tunnel
        dd = secs(0.25)
        add(effects, at("mountain") + c["mountain"][1] - t, np.sin(2 * np.pi * (900 * dd + 900 * dd ** 2)) * np.exp(-dd * 22), 0.045, rng.uniform(-0.5, 0.5))
    # box: water slides, copper opens
    for name, dur, lo, hi in (("water", 2.6, 60, 420), ("copper", 2.6, 45, 240)):
        n = int(dur * SR)
        add(effects, at("box", name), band(rng.normal(size=(n, 2)), lo, hi) * fade(n, 0.8, 1.0)[:, None], 0.55)
        add(effects, at("box", name) + dur - 0.3, boom(55, 1.6), 0.16)
    add(effects, at("box", "copper") + 0.4, bell(50, 5, 0.6), 0.055)
    # billiards
    dd = secs(0.12)
    crack = (np.sin(2 * np.pi * 2350 * dd) + 0.6 * np.sin(2 * np.pi * 3900 * dd) + 0.5 * rng.normal(size=len(dd))) * np.exp(-dd * 95)
    add(effects, at("billiards", "hit"), crack, 0.40, 0.05)
    add(effects, at("billiards", "click"), crack, 0.30, -0.25)
    add(effects, at("billiards", "click"), bell(74, 5, 0.6), 0.05, -0.25)
    dull = crack * np.exp(-dd * 60)                             # no room to ring
    add(effects, at("billiards", "stop"), dull, 0.40, 0.1)
    add(effects, at("billiards", "stop"), boom(60, 0.5), 0.35, 0.1)
    n = int(1.7 * SR)
    add(effects, at("billiards", "hit") + 0.03, band(rng.normal(size=n), 90, 420) * np.linspace(1, 0, n) ** 1.3, 0.35, -0.2)
    # recoil
    hit = at("recoil", "hit")
    breeze(hit - 0.9, curve([(0, 0), (0.88, 0.9), (0.95, 0.1), (1.6, 0)], 1.6), 0.0, 0.9)
    add(effects, hit, boom(52, 3.5), 0.50, 0.2)
    add(effects, hit, bell(81, 5, 0.6), 0.07, 0.2)
    ticks(hit + 0.05, 5.0, lambda x: 95 * (1 - x) ** 1.2, 3200, 9000, 0.050)
    # avalanche: one, two, four, ...
    s0, shine = at("avalanche", line=0) + 2.0, at("avalanche", "shine")
    ticks(s0, shine - s0, lambda x: 1.5 * 2 ** (6.4 * x), 2400, 8500, 0.050)
    for k, m in enumerate((74, 78, 81, 86, 90, 93)):
        add(effects, shine - 0.25 + 0.06 * k, bell(m, 4.5, 0.4), 0.045, -0.5 + 0.2 * k)
    # photo: shutter, then the grain lands
    click = at("photo", "click")
    for t, f, g in ((-0.05, 1500, 0.30), (0.09, 1100, 0.24)):
        dd = secs(0.07)
        add(effects, click + t, band(rng.normal(size=len(dd)), f * 0.5, f * 4) * np.exp(-dd * 85), g)
    for k, (t, g) in enumerate(((0, 0.16), (0.285, 0.05))):
        dd = secs(0.2)
        add(effects, at("photo", "land") + t, (np.sin(2 * np.pi * 420 * dd) + 0.4 * rng.normal(size=len(dd))) * np.exp(-dd * 55), g, 0.35)
    # leaves: one, a hundred, the wind
    d, w = c["leaves"][1] + 1, c["leaves"][0]
    breeze(at("leaves"), curve([(0, 0.2), (w[1][0], 0.25), (w[2][0], 0.7), (w[2][1], 1.0), (w[3][0] - 0.8, 0.7), (w[3][0] + 0.5, 0.12), (d, 0.12)], d), 0.5)
    # dawn: air and a few birds
    d = c["dawn"][1]
    breeze(at("dawn"), curve([(0, 0.15), (2, 0.4), (d - 3, 0.3), (d, 0)], d), 0.4)
    for k in range(9):
        t, f, p = at("dawn") + rng.uniform(1, d - 4), rng.uniform(3000, 4600), rng.uniform(-0.8, 0.8)
        for j in range(rng.integers(2, 5)):
            dd = secs(0.09)
            add(effects, t + 0.15 * j, np.sin(2 * np.pi * (f * dd + 500 * np.sin(2 * np.pi * 14 * dd) / 88)) * np.hanning(len(dd)), 0.010, p)


# ---------------------------------------------------------------- mix
def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def write_voices():
    for shot in script.SHOTS:
        for place, _, path in script.spoken(shot):
            x = band(read(path), 75, 18000)
            loud = np.sqrt(np.mean(x[np.abs(x) > 0.02 * np.abs(x).max()] ** 2))
            x = np.tanh(x / loud * 0.115 * 1.25) / 1.25                    # same loudness for both, peaks held softly
            add(voice, START[shot] + place["start"] - place["lead"], x)


def reverb(x, d=3.2, damp=3200):
    n = int(d * SR)
    ir = rng.normal(size=(n, 2)) * np.exp(-np.arange(n) / SR * 6.9 / d)[:, None]
    ir = band(ir, 180, damp)
    ir /= np.sqrt((ir ** 2).sum(0))
    size = fast(len(x) + n)
    return np.fft.irfft(np.fft.rfft(x, size, axis=0) * np.fft.rfft(np.float32(ir), size, axis=0), size, axis=0)[:len(x)]


def smooth(x, width):
    k = int(width * SR)
    c = np.cumsum(np.concatenate([np.zeros(k), x, np.zeros(k)]))
    return ((c[k:] - c[:-k]) / k)[k // 2:k // 2 + len(x)]


def mix():
    write_music()
    write_effects()
    write_voices()
    bed = music * 0.98 + 0.55 * reverb(music)
    fx = effects * 0.8 + 0.30 * reverb(effects, 2.4, 5000)
    talk = smooth(smooth((np.abs(voice[:, 0]) > 0.004).astype(np.float32), 0.35), 0.35)
    duck = 1 - 0.58 * np.clip(talk * 1.6, 0, 1)
    out = voice + 0.035 * reverb(voice, 1.1, 4500) + bed * duck[:, None] + fx * (0.35 + 0.65 * duck)[:, None]
    n = len(out)
    out *= np.minimum(1, np.minimum(np.arange(n) / SR / 0.8, np.clip((TOTAL - np.arange(n) / SR) / 2.5, 0, 1)))[:, None]
    return out, bed * duck[:, None] + fx * (0.35 + 0.65 * duck)[:, None], talk


def save(path, x, target=-16.0, ceiling=-3.4):
    """Write at the loudness of web video. The limiter works on true peaks, and leaves room for the 2 dB that AAC can add."""
    raw, gain = np.float32(x).tobytes(), 0.0
    for _ in range(4):                                      # the limiter takes a little loudness away: put it back
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af",
                        f"volume={gain:.3f}dB,aresample=192000,alimiter=limit={10 ** (ceiling / 20):.4f}:attack=3:release=60:level=disabled,aresample={SR}",
                        "-c:a", "pcm_s24le", str(path)], input=raw, check=True)
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, check=True).stderr.decode()
        off = target - float(log.rsplit("I:", 1)[1].split()[0])
        if abs(off) < 0.05:
            break
        gain += off


if __name__ == "__main__":
    from make import BUILD, MIX
    out, under, talk = mix()
    assert np.isfinite(out).all()
    BUILD.mkdir(parents=True, exist_ok=True)
    save(MIX, out)
    on = talk > 0.9
    db = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)  # noqa: E731
    gap = db(voice[on]) - db(under[on])
    print(f"voice {db(voice[on]):.1f} dB, {gap:.1f} dB above the music, peak {np.abs(out).max():.2f}")
    assert gap > 9, "the music covers the voice"

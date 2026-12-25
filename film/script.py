"""The Invisible Wind: narration and clock.

Every shot reads its cue times from here, so replacing a take in film/voice/
(same file name) re-times the picture, the subtitles and the music.

A line is (voice, text, pause after it in seconds). He tells the everyday
images, she tells the science.
"""
import subprocess
from functools import cache
from pathlib import Path

FPS = 24
VOICE = Path(__file__).parent / "voice"
VOICES = {"he": "bm_george", "she": "bf_emma"}

# shot: (silence before the first line, lines)
SHOTS = {
    "tree": (3.2, [
        ("he", "No one has ever seen the wind.", 0.9),
        ("he", "We see the leaves move, and we know it's there.", 1.3),
        ("she", "Above our heads, there is something just as invisible.", 0.4),
        ("she", "It fills our whole galaxy, and we know it only by what it moves.", 0.7),
        ("she", "We call it dark matter.", 5.5),
    ]),
    "galaxy": (1.2, [
        ("she", "Take a galaxy. A hundred billion suns, turning together.", 0.8),
        ("she", "The outermost stars move so fast that they ought to fly away, like drops from a spinning umbrella.", 2.2),
        ("she", "But they stay.", 1.6),
        ("he", "So, what is holding them?", 0.9),
        ("she", "Something that gives no light, and casts no shadow.", 2.6),
    ]),
    "scales": (0.8, [
        ("he", "Take a pair of scales. On one side, put everything we know.", 0.4),
        ("he", "The stars, the planets, the sea, you and me.", 1.0),
        ("he", "On the other side, the dark matter.", 2.4),
        ("she", "It weighs more than five times as much. And we can't see it.", 1.6),
    ]),
    "apple": (0.9, [
        ("he", "And it isn't only out there. It should be here, too.", 0.8),
        ("she", "If dark matter is made of particles, as many of us suspect, millions of them could be crossing this apple every second.", 0.8),
        ("she", "They leave no mark. They pass through walls, through mountains, through us.", 0.6),
        ("he", "As if the world were made of glass.", 2.8),
    ]),
    "bicycle": (1.0, [
        ("he", "So how do you catch a wind that blows through everything?", 0.8),
        ("he", "First, you work out where it comes from.", 1.0),
        ("he", "Picture a perfectly still day. Not a leaf is moving.", 1.4),
        ("he", "Now, get on a bicycle.", 2.8),
        ("he", "There's a wind in your face. But the air hasn't moved.", 0.5),
        ("he", "You have.", 1.6),
    ]),
    "sun": (0.8, [
        ("she", "Our Sun is doing the same. It carries us around the galaxy, at more than two hundred kilometres every second.", 0.4),
        ("he", "Rome to Paris, in five seconds.", 0.9),
        ("she", "So dark matter should reach us as a headwind, from the direction we are heading.", 1.8),
    ]),
    "swan": (0.8, [
        ("she", "In the sky, that direction has a name. Cygnus, the Swan.", 1.4),
        ("he", "The Italian word is cigno. And CYGNO is the name of our experiment.", 1.2),
        ("she", "As the hours pass, the Swan crosses the sky, and the wind turns with it.", 1.2),
        ("she", "Nothing on Earth does that. Not the rocks, not the air, not our own instruments.", 0.6),
        ("he", "Only something from beyond the Earth can follow the stars.", 1.6),
    ]),
    "mountain": (0.9, [
        ("he", "But to hear a whisper, you need silence.", 0.8),
        ("she", "And the sky is noisy. Particles rain down on us, day and night.", 0.7),
        ("she", "So we went under the Gran Sasso, in central Italy, beneath fourteen hundred metres of rock.", 1.0),
        ("she", "Down here, that rain is a million times thinner.", 1.8),
    ]),
    "box": (0.8, [
        ("she", "This is where our next detector is taking shape. A wall of water. A shell of copper.", 0.6),
        ("she", "And at the centre, a box that is almost empty.", 1.0),
        ("he", "Almost. Inside there is gas, about as thin as the air you are breathing.", 1.6),
    ]),
    "billiards": (0.6, [
        ("he", "Why gas? Imagine a game of billiards, with a cue ball that nobody can see.", 0.8),
        ("he", "Suddenly, a ball runs away.", 2.2),
        ("he", "You never saw what hit it. But look at where it goes, and you can tell where the blow came from.", 1.8),
        ("she", "In our box, the billiard balls are atoms of helium. And in a gas, they have room to run.", 1.0),
    ]),
    "recoil": (0.8, [
        ("she", "Once in a very long while, one of them could be struck.", 1.4),
        ("she", "It leaps forward, tearing electrons from the gas, and leaves a trail.", 0.4),
        ("he", "Like footprints in fresh snow.", 1.2),
        ("she", "An electric field draws the trail, intact, to the edge of the box.", 1.4),
    ]),
    "avalanche": (0.6, [
        ("she", "There, in holes as thin as a hair, each electron sets off an avalanche.", 0.9),
        ("she", "And the avalanche shines.", 2.0),
    ]),
    "photo": (0.6, [
        ("he", "In the dark, a camera is waiting.", 1.6),
        ("she", "And here it is. The portrait of an atom in flight.", 0.6),
        ("she", "The whole journey, no longer than a grain of sand.", 2.4),
    ]),
    "leaves": (0.8, [
        ("he", "One picture proves nothing. A single leaf can move for a thousand reasons.", 1.4),
        ("he", "But when a hundred leaves all lean the same way,", 1.2),
        ("he", "that is the wind.", 3.0),
        ("she", "It hasn't happened yet. Not to us, not to anyone.", 0.6),
        ("she", "Dark matter may turn out to be something else entirely. That's why we call it research.", 2.2),
    ]),
    "dawn": (1.0, [
        ("he", "No one has ever seen the wind.", 1.3),
        ("she", "But under a mountain, in Italy, someone is watching the leaves.", 11.0),
    ]),
}

# moments shared by the picture and the sound: (line, "start" or "end" of it, seconds from there)
EVENTS = {
    ("scales", "dark"): (3, "end", -0.35),
    ("box", "water"): (1, "start", 2.75),
    ("box", "copper"): (1, "start", 4.05),
    ("billiards", "hit"): (2, "start", 0.98),
    ("recoil", "hit"): (1, "end", -0.42),
    ("avalanche", "shine"): (2, "start", 0.75),
    ("photo", "click"): (2, "start", -0.35),
    ("photo", "land"): (3, "end", -1.05),
}


def take(shot: str, i: int) -> Path:
    return VOICE / f"{shot}_{i + 1}.ogg"


@cache
def seconds(path: Path) -> float:
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                   "format=duration", "-of", "csv=p=0", str(path)])
    return float(out)


@cache
def clock(shot: str) -> tuple[list[tuple[float, float]], float]:
    """(start, end) of each line inside the shot, and the shot length."""
    t, lines = SHOTS[shot]
    cues = []
    for i, (_, _, pause) in enumerate(lines):
        end = t + seconds(take(shot, i))
        cues.append((t, end))
        t = end + pause
    return cues, round(t * FPS) / FPS


def event(shot: str, name: str) -> float:
    line, edge, offset = EVENTS[shot, name]
    return clock(shot)[0][line - 1][edge == "end"] + offset


def starts() -> dict[str, float]:
    t, out = 0.0, {}
    for shot in SHOTS:
        out[shot] = t
        t += clock(shot)[1]
    return out


if __name__ == "__main__":
    for shot, t0 in starts().items():
        cues, length = clock(shot)
        print(f"{int(t0 // 60)}:{t0 % 60:05.2f}  {shot:10} {length:5.1f}s ",
              " ".join(f"{a:.1f}-{b:.1f}" for a, b in cues))
    print("total", sum(clock(s)[1] for s in SHOTS))

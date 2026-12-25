"""Build the film: python make.py

Renders every shot (finished frames are kept, so it can stop and resume),
mixes the sound and writes ../media/the-invisible-wind-*.mp4 and .srt.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import script

HERE = Path(__file__).parent
BUILD = Path(os.environ.get("FILM_BUILD", HERE / "build"))
MEDIA = HERE.parent / "media"
BLENDER = os.environ.get("BLENDER") or shutil.which("blender") or "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
LOGO = Path(os.environ.get("CYGNO_LOGO", HERE.parent / "assets/logo/cygno-logo.jpg"))     # private: not in the repository
FILES = {"nature.py": ("tree", "leaves", "dawn", "bicycle", "swan", "mountain"), "space.py": ("galaxy", "sun"),
         "props.py": ("scales", "apple", "billiards"), "detector.py": ("box", "recoil", "avalanche", "photo")}
FONTS = Path("C:/Windows/Fonts")
TAIL = 1.0          # seconds of overlap between shots
W, H = 1920, 1080


def render(args=()):
    """One shot at a time: two together draw more power than a laptop can be trusted to give."""
    for f, shots in FILES.items():
        for s in shots:
            subprocess.run([BLENDER, "-b", "--factory-startup", "-noaudio", "--python-exit-code", "1", "-P", str(HERE / f), "--", s, *args],
                           check=True, stdout=subprocess.DEVNULL)
            print("rendered", s, flush=True)


# ---------------------------------------------------------------- words on screen
def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def spaced(d, xy, text, f, fill, gap):
    """Centred text with air between the letters."""
    width = sum(d.textlength(ch, font=f) + gap for ch in text) - gap
    x = xy[0] - width / 2
    for ch in text:
        d.text((x, xy[1]), ch, font=f, fill=fill, anchor="ls")
        x += d.textlength(ch, font=f) + gap


def draw_cards(out):
    out.mkdir(parents=True, exist_ok=True)
    white, soft = (255, 250, 240, 255), (255, 250, 240, 190)

    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    spaced(d, (1370, 560), "THE INVISIBLE WIND", font("GARA.TTF", 70), white, 11)
    spaced(d, (1370, 620), "the search for dark matter under the Gran Sasso", font("GARAIT.TTF", 33), soft, 2)
    im.save(out / "title.png")

    im = Image.new("RGBA", (W, H))
    ImageDraw.Draw(im).text((W - 60, H - 48), "simulated image", font=font("GARAIT.TTF", 30), fill=soft, anchor="rs")
    im.save(out / "simulated.png")

    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    if LOGO.exists():
        size = 290
        logo = Image.open(LOGO).convert("RGB").resize((size, size), Image.LANCZOS)
        mask = Image.new("L", (size * 4, size * 4))
        ImageDraw.Draw(mask).ellipse([6, 6, size * 4 - 6, size * 4 - 6], fill=255)
        im.paste(logo, (1290 - size // 2, 140), mask.resize((size, size), Image.LANCZOS))
    else:
        spaced(d, (1290, 400), "CYGNO", font("GARA.TTF", 110), white, 24)
    spaced(d, (1290, 505), "web.infn.it/cygnus   ·   @cygno.exp", font("GARA.TTF", 34), white, 2)
    spaced(d, (1290, 565), "a film by Davide Fiorina", font("GARAIT.TTF", 30), soft, 1)
    im.save(out / "end.png")


def cards():
    """(name, start, end, fade) of each card; the pictures are in BUILD/cards."""
    if FONTS.is_dir():                  # elsewhere, bring the pictures from a Windows computer
        draw_cards(BUILD / "cards")
    start = script.starts()
    said = start["tree"] + script.clock("tree")[0][4][1]
    last = start["dawn"] + script.clock("dawn")[0][1][1]
    end = start["dawn"] + script.clock("dawn")[1]
    photo = start["photo"]
    return [("title", said + 0.7, start["galaxy"] - 0.2, 1.0),
            ("simulated", photo + script.event("photo", "click") + 0.8, start["leaves"] - 0.2, 0.6),
            ("end", last + 1.6, end + 1, 1.4)]


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def subtitles(path):
    """One or two lines of at most 42 letters; longer sentences are split in time."""
    entries = []
    for shot, t0 in script.starts().items():
        for (a, b), (_, text, _) in zip(script.clock(shot)[0], script.SHOTS[shot][1]):
            rows, row = [], ""
            for word in text.split():
                if len(row) + len(word) + 1 > 42:
                    rows.append(row)
                    row = word
                else:
                    row = f"{row} {word}".strip()
            rows.append(row)
            blocks = [rows[i:i + 2] for i in range(0, len(rows), 2)]
            total, at = sum(len(" ".join(x)) for x in blocks), t0 + a
            for x in blocks:
                span = (b - a) * len(" ".join(x)) / total
                entries.append((at, at + span + (0.25 if x is blocks[-1] else 0), "\n".join(x)))
                at += span
    path.write_text("\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}\n" for i, (a, b, t) in enumerate(entries, 1)), encoding="utf-8")


# ---------------------------------------------------------------- assembly
def assemble(name, size=H, crf=16, preset="slow", audio="256k"):
    MEDIA.mkdir(exist_ok=True)
    srt = MEDIA / "the-invisible-wind.srt"
    subtitles(srt)
    shots, start = list(script.SHOTS), script.starts()
    total = start[shots[-1]] + script.clock(shots[-1])[1]
    cmd, graph = ["ffmpeg", "-v", "error", "-stats", "-y"], []
    for s in shots:
        cmd += ["-framerate", str(script.FPS), "-i", str(BUILD / "frames" / s / "%04d.png")]
    for i in range(len(shots)):
        graph.append(f"[{i}:v]scale={W}:{H}:flags=lanczos,format=gbrp,settb=AVTB,setpts=PTS-STARTPTS[s{i}]")
    last = "s0"
    for i, s in enumerate(shots[1:], 1):
        graph.append(f"[{last}][s{i}]xfade=transition=fade:duration={TAIL}:offset={start[s]:.4f}[x{i}]")
        last = f"x{i}"
    k = len(shots)
    for j, (card, a, b, f) in enumerate(cards()):
        cmd += ["-loop", "1", "-framerate", str(script.FPS), "-t", f"{b - a:.3f}", "-i", str(BUILD / "cards" / f"{card}.png")]
        graph.append(f"[{k + j}:v]format=rgba,fade=in:d={f}:alpha=1,fade=out:st={b - a - f:.3f}:d={f}:alpha=1,setpts=PTS-STARTPTS+{a:.3f}/TB[c{j}]")
        graph.append(f"[{last}][c{j}]overlay=eof_action=pass:format=auto[o{j}]")
        last = f"o{j}"
    # a little grain keeps the dark skies free of bands
    graph.append(f"[{last}]fade=in:d=1.5,fade=out:st={total - 2.2:.3f}:d=2.2,scale=-2:{size}:flags=lanczos,noise=alls=5:allf=t,"
                 "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]")
    n = k + 3
    cmd += ["-i", str(BUILD / "mix.wav"), "-i", str(srt), "-filter_complex", ";".join(graph), "-map", "[v]", "-map", f"{n}:a", "-map", f"{n + 1}:s",
            "-t", f"{total:.3f}", "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", audio,
            "-c:s", "mov_text", "-metadata:s:s:0", "language=eng", "-metadata", "title=The Invisible Wind", "-metadata", "artist=Davide Fiorina",
            "-movflags", "+faststart", str(MEDIA / name)]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    render()
    subprocess.run([sys.executable, str(HERE / "sound.py")], check=True)
    assemble("the-invisible-wind-1080p.mp4")
    assemble("the-invisible-wind-720p.mp4", 720, 25, audio="160k")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{cards()[0][1] + 2:.2f}", "-i", str(MEDIA / "the-invisible-wind-1080p.mp4"),
                    "-frames:v", "1", "-vf", "scale=1280:-2", "-q:v", "3", str(MEDIA / "the-invisible-wind.jpg")], check=True)

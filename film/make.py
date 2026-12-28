"""Build the film: python make.py

Renders every shot (finished frames are kept, so it can stop and resume),
mixes the sound and writes ../media/the-invisible-wind-*.mp4 and .srt.
With FILM_LANG=it the same pictures become ../media/il-vento-invisibile-*.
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
IT = script.LANGUAGE == "it"
NAME = "il-vento-invisibile" if IT else "the-invisible-wind"
CARDS, MIX = BUILD / ("cards-it" if IT else "cards"), BUILD / f"mix-{NAME}.wav"
TITLE, TAGLINE, SIMULATED, CREDIT = (
    ("Il vento invisibile", "la ricerca della materia oscura sotto il Gran Sasso", "immagine simulata", "un film di Davide Fiorina") if IT else
    ("The Invisible Wind", "the search for dark matter under the Gran Sasso", "simulated image", "a film by Davide Fiorina"))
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
    spaced(d, (1370, 560), TITLE.upper(), font("GARA.TTF", 70), white, 11)
    spaced(d, (1370, 620), TAGLINE, font("GARAIT.TTF", 33), soft, 2)
    im.save(out / "title.png")

    im = Image.new("RGBA", (W, H))
    ImageDraw.Draw(im).text((W - 60, H - 48), SIMULATED, font=font("GARAIT.TTF", 30), fill=soft, anchor="rs")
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
    spaced(d, (1290, 565), CREDIT, font("GARAIT.TTF", 30), soft, 1)
    im.save(out / "end.png")


def cards():
    """(name, start, end, fade) of each card; the pictures are in CARDS."""
    if FONTS.is_dir():                  # elsewhere, bring the pictures from a Windows computer
        draw_cards(CARDS)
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


def halve(text, after=""):
    """Break at the space nearest the middle; with `after`, only behind one of these marks."""
    i = min((i for i, ch in enumerate(text) if ch == " " and (not after or text[i - 1] in after)), key=lambda i: abs(i - len(text) / 2))
    return [text[:i], text[i + 1:]]


def subtitles(path):
    """One or two even lines of about 42 letters; a longer sentence is divided at a comma or a full stop, where the voice pauses."""
    rows = lambda text: [text] if len(text) <= 42 else halve(text)  # noqa: E731
    entries = []
    for shot, t0 in script.starts().items():
        for place, text, _ in script.spoken(shot):
            blocks = halve(text, ".,?") if "break" in place else [text]
            times = [place[k] for k in ("start", "break", "end") if k in place]
            for k, x in enumerate(blocks):
                entries.append((t0 + times[k], t0 + times[k + 1] + (0.25 if x is blocks[-1] else 0), "\n".join(rows(x))))
    path.write_text("\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}\n" for i, (a, b, t) in enumerate(entries, 1)), encoding="utf-8")


# ---------------------------------------------------------------- assembly
def assemble(name, size=H, crf=16, preset="slow", audio="320k"):
    MEDIA.mkdir(exist_ok=True)
    srt = MEDIA / f"{NAME}.srt"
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
        cmd += ["-loop", "1", "-framerate", str(script.FPS), "-t", f"{b - a:.3f}", "-i", str(CARDS / f"{card}.png")]
        graph.append(f"[{k + j}:v]format=rgba,fade=in:d={f}:alpha=1,fade=out:st={b - a - f:.3f}:d={f}:alpha=1,setpts=PTS-STARTPTS+{a:.3f}/TB[c{j}]")
        graph.append(f"[{last}][c{j}]overlay=eof_action=pass:format=auto[o{j}]")
        last = f"o{j}"
    # a little grain keeps the dark skies free of bands
    graph.append(f"[{last}]fade=in:d=1.5,fade=out:st={total - 2.2:.3f}:d=2.2,scale=-2:{size}:flags=lanczos,noise=alls=5:allf=t,"
                 "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]")
    n = k + 3
    cmd += ["-i", str(MIX), "-i", str(srt), "-filter_complex", ";".join(graph), "-map", "[v]", "-map", f"{n}:a", "-map", f"{n + 1}:s",
            "-t", f"{total:.3f}", "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", audio,
            "-c:s", "mov_text", "-metadata:s:s:0", f"language={'ita' if IT else 'eng'}", "-metadata", f"title={TITLE}", "-metadata", "artist=Davide Fiorina",
            "-movflags", "+faststart", str(MEDIA / name)]
    subprocess.run(cmd, check=True)


def small():
    """The copy for phones and for the repository: about 20 MB, with the subtitles in the picture."""
    style = "FontName=Liberation Sans,FontSize=16,Outline=1,Shadow=0,MarginV=14,MarginL=20,MarginR=20"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{NAME}-720p.mp4", "-map", "0:v", "-map", "0:a", "-c:a", "copy",
                    "-vf", f"scale=854:-2,subtitles={NAME}.srt:force_style='{style}'", "-c:v", "libx264", "-profile:v", "main", "-pix_fmt", "yuv420p",
                    "-crf", "30", "-maxrate", "900k", "-bufsize", "1800k", "-movflags", "+faststart", f"{NAME}-480p.mp4"], check=True, cwd=MEDIA)


def preview():
    """A silent GIF for the front page: ten moments, little more than a second each."""
    moments = {"galaxy": 10, "apple": 16, "bicycle": 14, "swan": 14.5, "mountain": 5.5, "box": 10.5,
               "billiards": script.event("billiards", "hit") - 0.4, "recoil": 9, "avalanche": 5.5, "leaves": 12}
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for shot, t in moments.items():
        cmd += ["-ss", f"{script.starts()[shot] + t:.2f}", "-t", "1.2", "-i", str(MEDIA / f"{NAME}-1080p.mp4")]
    face = (FONTS / "GARA.TTF").as_posix().replace(":", r"\:")
    # without the grain a GIF is much lighter
    subprocess.run([*cmd, "-filter_complex", f"concat=n={len(moments)},fps=10,scale=560:-2:flags=lanczos,hqdn3d=4:3:12:12,"
                    f"drawtext=fontfile='{face}':text='The Invisible Wind · Davide Fiorina · CC BY 4.0':x=10:y=h-20:fontsize=14:fontcolor=white@0.75,"
                    "split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
                    str(MEDIA / f"{NAME}.gif")], check=True)


if __name__ == "__main__":
    render()
    subprocess.run([sys.executable, str(HERE / "sound.py")], check=True)
    assemble(f"{NAME}-1080p.mp4")
    assemble(f"{NAME}-720p.mp4", 720, 25, audio="192k")
    small()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{cards()[0][1] + 2:.2f}", "-i", str(MEDIA / f"{NAME}-1080p.mp4"),
                    "-frames:v", "1", "-vf", "scale=1280:-2", "-q:v", "3", str(MEDIA / f"{NAME}.jpg")], check=True)
    if not IT:
        preview()

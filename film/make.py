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

import script

HERE = Path(__file__).parent
BUILD = Path(os.environ.get("FILM_BUILD", HERE / "build"))
MEDIA = HERE.parent / "media"
BLENDER = os.environ.get("BLENDER") or shutil.which("blender") or "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
FILES = {"nature.py": ("tree", "leaves", "dawn", "bicycle", "swan", "mountain"), "space.py": ("galaxy", "sun"),
         "props.py": ("scales", "apple", "billiards"), "detector.py": ("box", "recoil", "avalanche", "photo")}
IT = script.LANGUAGE == "it"
NAME = "il-vento-invisibile" if IT else "the-invisible-wind"
CARDS, MIX = HERE / "cards" / script.LANGUAGE, BUILD / f"mix-{NAME}.wav"
TITLE = "Il vento invisibile" if IT else "The Invisible Wind"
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
def cards():
    """(name, start, end, fade) of each card; the pictures are in CARDS."""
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
    path.write_text("\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}\n" for i, (a, b, t) in enumerate(entries, 1)), encoding="utf-8", newline="\n")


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
    # without the grain a GIF is much lighter
    subprocess.run([*cmd, "-i", str(HERE / "cards/credit.png"), "-filter_complex",
                    f"concat=n={len(moments)},fps=10[film];[film][{len(moments)}:v]overlay,scale=560:-2:flags=lanczos,hqdn3d=4:3:12:12,"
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

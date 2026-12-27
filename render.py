"""Render the animations: python render.py [name ...] [--hd]

A name is a video of media/ without .mp4, such as landscape/02_wimp_recoil or stories/04_gem.
Without names, all of them. --hd writes the 1080p versions to media/hd/.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from manim import tempconfig

ROOT = Path(__file__).resolve().parent
LANDSCAPE = {
    "01_galactic_wind": "GalacticWind",
    "02_wimp_recoil": "WIMPRecoil",
    "03_tpc_readout": "TPCReadout",
    "04_cygno04_full_track": "CYGNO04FullTrack",
    "05_lngs_positioning": "LNGSPositioning",
}


def videos():
    """name: (file, class, and for the vertical ones the section to draw)"""
    out = {f"landscape/{name}": (f"scenes/{name}.py", scene, None) for name, scene in LANDSCAPE.items()}
    for scene in yaml.safe_load((ROOT / "config/vertical.yaml").read_text())["scenes"]:
        for name, section in [(f"portrait/{scene['id']}", "full")] + [(f"stories/{s['id']}", s["id"]) for s in scene["sections"]]:
            out[name] = scene["file"], scene["class_name"], section
    return out


def render(name, hd):
    file, scene, section = videos()[name]
    if section:
        os.environ["CYGNO_VERTICAL_SECTION"] = section
        width, height, fps = (1080, 1920, 30) if hd else (360, 640, 30)
    else:
        width, height, fps = (1920, 1080, 60) if hd else (854, 480, 30)
    out = ROOT / "media" / ("hd" if hd else "") / f"{name}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work, tempconfig(dict(
            pixel_width=width, pixel_height=height, frame_rate=fps, media_dir=work, disable_caching=True,
            verbosity="WARNING", **(dict(frame_width=9, frame_height=16) if section else {}))):
        spec = importlib.util.spec_from_file_location("scene", ROOT / file)
        module = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(ROOT))
        spec.loader.exec_module(module)
        film = getattr(module, scene)()
        film.render()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(film.renderer.file_writer.movie_file_path), "-c", "copy",
                        "-metadata", "artist=Davide Fiorina", "-movflags", "+faststart", str(out)], check=True)


if __name__ == "__main__":
    hd = "--hd" in sys.argv
    names = [a for a in sys.argv[1:] if a != "--hd"] or list(videos())
    if len(names) == 1:
        render(names[0], hd)
    else:  # a new process each, because Manim reads its settings when a scene is imported
        for name in names:
            subprocess.run([sys.executable, __file__, name, *["--hd"] * hd], check=True)

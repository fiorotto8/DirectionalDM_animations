# The Invisible Wind · Il vento invisibile

## What is true, and what is drawn

- Dark matter outweighs ordinary matter by about 5.4 to 1. The Sun moves around the galaxy at about 230 km/s.
- "Millions through an apple every second" holds if dark matter is made of particles of up to about 100 GeV. Nobody knows that yet.
- The Swan, its stars and the Milky Way are where they are in the sky. Particle sizes, speeds and numbers are not to scale.
- The rock of the Gran Sasso (1,400 m) reduces cosmic rays by about a million.
- The detector follows the layout of CYGNO-04: water, copper, 0.4 m³ of a helium-based gas, amplification foils and cameras on two sides. It is simplified; the water tanks are drawn transparent.
- In a liquid or a crystal, a struck atom travels about a thousand times less than in a thin gas: too little to read its direction. CYGNO is not the only experiment that looks for it.
- The picture of the recoil is a simulation. No dark matter particle has been observed, by CYGNO or by anyone else.

Sources: [CYGNO-04 status, IDM 2026](https://indico.capa.unizar.es/event/40/contributions/862/) ·
[the CYGNO experiment](https://arxiv.org/abs/2306.04568) ·
[directional recoil detection, a review](https://arxiv.org/abs/2102.04596) ·
[dark matter searches underground at LNGS](https://indico.cern.ch/event/1556684/contributions/6614350/)

## Render it

On Windows or Linux, with [Blender 5.3](https://www.blender.org/download/), FFmpeg, and Python with NumPy:

| Windows | Ubuntu |
|:---|:---|
| `winget install Gyan.FFmpeg` | `sudo apt install ffmpeg python3-numpy` |
| `pip install numpy` | |

```
cd film
python make.py                                            # the film, in ../media (python3 on Linux)
blender -b -P space.py -- galaxy --at 3 11 --scale 50     # or just two stills, half size, in build/stills
```

- For the Italian film, set `FILM_LANG` to `it` first: `$env:FILM_LANG="it"` in PowerShell, `export FILM_LANG=it` on Linux.
- On Windows, write the full path of `blender.exe` in place of `blender`. `make.py` finds it in its usual folder; if yours is
  elsewhere, set `BLENDER` to that path in the same way.
- A graphics card with 8 GB needs a few hours. The render can stop and resume: finished frames stay in `build`, and
  deleting a folder there draws that shot again.

The words are in `script.py`, their recordings in `voice/`, and the title pictures in `cards/`. The voices are synthetic, made with ZONOS3-Mini.
To change a sentence, replace its text, its recording and its place in `places.json`: the pictures don't change.

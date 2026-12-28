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

With [Blender 5.3](https://www.blender.org/), FFmpeg, Python with NumPy and Pillow, and the Garamond font of Windows:

```
cd film
blender -b -P space.py -- galaxy --at 3 11 --scale 50     # two stills, half size
python make.py                                            # the film; with FILM_LANG=it, the Italian one
```

A graphics card with 8 GB needs a few hours. Finished frames stay in `film/build`: delete a folder there to draw that shot again.

The words are in `script.py`, and their recordings in `voice/`. The voices are synthetic, made with ZONOS3-Mini.
To change a sentence, replace its text, its recording and its place in `places.json`: the pictures don't change.

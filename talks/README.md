# Clips for talks

In PowerPoint: Insert > Video > This Device, then Playback > Start: Automatically. A clip stops on its last frame, which is
a complete figure; for `neutrinos`, also tick Loop until Stopped. The background is `#070b14`.

## What is simulated

- **sky, headtail**: standard halo model (v0 = 238 km/s, escape speed 544 km/s), 10 GeV WIMP on fluorine, recoils above
  3 keV, perfect angular resolution (the colour is smoothed by 14°). The map is in galactic coordinates with the
  galactic centre in the middle and longitude growing to the left, and each recoil is drawn where it points back to.
  The background is given the dark matter spectrum on purpose, so that only direction can tell the two apart.
- **neutrinos**: the same dark matter, and boron-8 neutrinos scattering coherently on fluorine, with 30° angular
  resolution. Each spot is scaled to its own maximum, so their brightness says nothing about the rates.
  The Sun is between 61° (early March) and 119° (early September) from Cygnus.
- **particles**: tracks in He:CF4 60:40, with diffusion and camera noise. Electrons come from a single-scattering Monte
  Carlo. The helium recoils use a rough range and a rough quenching factor: good for a picture, not for a sensitivity.
- **depth, tpc, gem**: not to scale. The number of electrons drawn is far smaller than the real one.
- **cygno04**: a simplified drawing. Numbers as of October 2026: 0.4 m³, 2 x 50 cm drift, GEMs of 50 x 80 cm²,
  3 + 3 cameras, 8 + 8 PMTs, 10 cm of copper, 100 cm of water. The arrangement of the PMTs is indicative.

## Render them

On Ubuntu 24.04 or later. On Windows, use Ubuntu inside Windows: `wsl --install`.

```
sudo apt install ffmpeg fonts-ubuntu python3-numpy python3-cairo python3-gi python3-gi-cairo gir1.2-pango-1.0
cd talks
python3 flat.py                             # sky, headtail, neutrinos, particles, depth
python3 flat.py sky --at 5 11               # or just two stills, in build/
```

The other clips also need [Blender 5.3](https://www.blender.org/download/). On Windows, run the `blender` lines in Windows
and the `python3` ones in Ubuntu, in the same folder.

```
blender -b -P scenes.py -- tpc              # the frames; also gem, cygno04
blender -b -P scenes.py -- tpc --track      # where the labels go
python3 labels.py tpc                       # the clip; add --clean for no words
```

`wind` uses three shots of the film:

```
blender -b -P ../film/space.py -- galaxy    # also sun; and swan, from ../film/nature.py
blender -b -P scenes.py -- galaxy --track   # also sun, swan
python3 labels.py wind
```

`sim.py` holds the physics.

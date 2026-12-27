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

With Blender 5.3, FFmpeg, Python with NumPy, pycairo and PyGObject (Pango), and the Ubuntu Sans font:

```
cd talks
python3 flat.py                                       # sky, headtail, neutrinos, particles, depth
python3 flat.py sky --at 5 11                         # two stills, in build/
blender -b -P scenes.py -- tpc                        # frames of a 3D clip; also gem, cygno04
blender -b -P scenes.py -- tpc --track                # where its labels go; also galaxy, sun, swan
python3 labels.py                                     # wind, tpc, gem, cygno04; add --clean for no words
```

`sim.py` holds the physics. `wind` uses the frames of the film's galaxy, sun and swan shots, in `film/build/frames`.

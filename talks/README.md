# Clips for conference talks

CYGNO looks for the direction of dark matter with a gas detector that photographs the tracks of single particles.
These nine short silent clips each show one idea of that search, for use on slides.

| Clip | Length | What it shows |
|---|---|---|
| [wind](../media/talks/wind-480p.mp4) | 18.8 s | The Milky Way in its halo, the Sun moving through it, the wind from Cygnus |
| [sky](../media/talks/sky-480p.mp4) | 12 s | Dark matter and an isotropic background: same energies, different sky maps |
| [headtail](../media/talks/headtail-480p.mp4) | 10.5 s | One spot becomes two when the sense of the recoils is lost |
| [neutrinos](../media/talks/neutrinos-480p.mp4) | 14 s, loops | One year: the dark matter spot stays, the solar neutrinos follow the Sun |
| [tpc](../media/talks/tpc-480p.mp4) | 12.5 s | How the detector works: recoil, drift, GEMs, light, camera and PMTs |
| [gem](../media/talks/gem-480p.mp4) | 12.5 s | One electron through three GEMs |
| [depth](../media/talks/depth-480p.mp4) | 13.5 s | Two tracks with the same picture and different PMT signals: the third coordinate |
| [particles](../media/talks/particles-480p.mp4) | 16 s | Muon, electron recoil and nuclear recoil, then the light-density plot |
| [cygno04](../media/talks/cygno04-480p.mp4) | 13.5 s | Water, copper, then the two chambers of CYGNO-04 with their parts named |

The clips are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): use and change them, and leave the credit in the
corner visible. In a text, cite: Davide Fiorina, name of the clip, 2026, CC BY 4.0,
https://github.com/fiorotto8/DirectionalDM_animations. The code is BSD-3-Clause.

The repository holds 480p previews. The 1080p files for slides are too large for it: ask the authors, or make them as
described below. They come with 720p copies, a full-size PNG of the last frame (September for `neutrinos`) for the PDF of
the talk, and versions of `wind`, `tpc`, `gem` and `cygno04` without words.

In PowerPoint use Insert > Video > This Device, then Playback > Start: Automatically. A clip stops on its last frame,
which is a complete figure. For `neutrinos` also tick Loop until Stopped. The background is `#070b14`.

## What is simulated

Tell the audience these are simulations or illustrations: none of them shows CYGNO data.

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

## Make them again

`sim.py` holds the physics (run it to check the numbers above), `flat.py` draws the simulated clips, `scenes.py` the 3D
ones, `labels.py` adds the words. They need Blender 5.3, FFmpeg, and Python with NumPy, pycairo and PyGObject (Pango),
with the Ubuntu Sans font. `wind` uses the frames of the film's galaxy, sun and swan shots, in `film/build/frames`.

```
python3 flat.py                                       # sky, headtail, neutrinos, particles, depth
python3 flat.py sky --at 5 11                         # two stills, in build/
blender -b -P scenes.py -- tpc                        # frames of a 3D clip; also gem, cygno04
blender -b -P scenes.py -- tpc --track                # where its labels go; also galaxy, sun, swan
python3 labels.py                                     # wind, tpc, gem, cygno04; add --clean for no words
```

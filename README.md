# CYGNO: directional dark matter in motion, first animations

Silent Manim animations on how the [CYGNO](https://web.infn.it/cygnus/) experiment looks for the direction of dark matter,
from the halo of our galaxy to a track in the detector. They are illustrations: no measured events are shown, and numbers
of particles, light and noise are not to scale.

The current videos are on the [main branch](https://github.com/fiorotto8/DirectionalDM_animations).

## Landscape

| | |
|:---:|---|
| [![A wind from the galaxy](media/landscape/01_galactic_wind.jpg)](media/landscape/01_galactic_wind.mp4) | **A wind from the galaxy**<br>The dark matter halo, the motion of the Sun and the wind from Cygnus. |
| [![From a collision to a track](media/landscape/02_wimp_recoil.jpg)](media/landscape/02_wimp_recoil.mp4) | **From a collision to a track**<br>A gas nucleus recoils, ionises the gas and leaves a track with a head and a tail. |
| [![The detector and its sensors](media/landscape/03_tpc_readout.jpg)](media/landscape/03_tpc_readout.mp4) | **The detector and its sensors**<br>The time projection chamber, its cameras and its light sensors. |
| [![One event, start to end](media/landscape/04_cygno04_full_track.jpg)](media/landscape/04_cygno04_full_track.mp4) | **One event, start to end**<br>Recoil, drift, amplification, light, acquisition and analysis. |
| [![Inside the Gran Sasso](media/landscape/05_lngs_positioning.jpg)](media/landscape/05_lngs_positioning.mp4) | **Inside the Gran Sasso**<br>The way to Hall F and the shielding of the detector. |

## Vertical

| Full video | Short clips |
|---|---|
| [A wind from the galaxy](media/portrait/01_galactic_wind.mp4) | [Halo](media/stories/01_halo.mp4) · [Wind from Cygnus](media/stories/01_cygnus_wind.mp4) |
| [From a collision to a track](media/portrait/02_wimp_recoil.mp4) | [Recoil](media/stories/02_recoil.mp4) · [Ionisation](media/stories/02_ionization.mp4) · [Head and tail](media/stories/02_sense.mp4) |
| [One event, start to end](media/portrait/04_cygno04_full_track.mp4) | [Recoil](media/stories/04_recoil.mp4) · [Drift](media/stories/04_drift.mp4) · [GEM](media/stories/04_gem.mp4) · [Readout](media/stories/04_readout.mp4) · [Acquisition](media/stories/04_daq_cloud.mp4) · [Analysis](media/stories/04_offline.mp4) |
| [Inside the Gran Sasso](media/portrait/05_lngs_positioning.mp4) | [Gran Sasso](media/stories/05_gran_sasso.mp4) · [Hall F](media/stories/05_hall_f.mp4) · [Assembly](media/stories/05_assembly.mp4) |

## Render them

On Linux or WSL, with Python 3.12, FFmpeg and LaTeX:

```
pip install -r requirements.txt
python render.py stories/04_gem        # one video, named as in media/
python render.py --hd                  # all of them in 1080p, in media/hd/
```

The CYGNO logo and QR codes (`assets/logo/`), the picture of the underground halls (`assets/LNGS/`) and the detector
dimensions (`config/local.yaml`) are not in the repository: ask the author.

## Use and cite

Everyone may show, share and adapt the videos under [CC BY 4.0](LICENSE), citing the author:

> Davide Fiorina, *CYGNO directional dark matter animations*, 2026, CC BY 4.0, https://github.com/fiorotto8/DirectionalDM_animations

The code is under [BSD-3-Clause](LICENSE-CODE). The names and logos of CYGNO, INFN, LNGS and Instagram are not covered by
these licences.

[Davide Fiorina](https://fiorotto8.github.io/) · [ORCID](https://orcid.org/0000-0002-7104-257X)

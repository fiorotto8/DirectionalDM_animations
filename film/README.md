# The Invisible Wind · Il vento invisibile

How the film is made, and what in it is true. To watch it, see the [front page](../README.md).

| | Shots | The idea | The image |
|---|---|---|---|
| **1** | tree, galaxy, scales, apple | Something unseen holds the galaxy together, and it should be here too | drops flying off an umbrella; a pair of scales; an apple of glass |
| **2** | bicycle, sun, swan | We move through it, so it should blow in our face, from the constellation of the Swan | a bicycle on a windless day |
| **3** | mountain, box, billiards | To notice it we need silence, and a gas | billiards against a ball nobody can see |
| **4** | recoil, avalanche, photo | One struck atom leaves a trail, and the trail becomes a picture | footprints in snow; a grain of sand |
| **5** | leaves, dawn | One picture proves nothing; a hundred, all leaning the same way, would | the leaves again |

Everything is drawn by code: there are no stock pictures, no downloaded
textures and no recorded music. The colours always mean the same thing: gold is
the matter we know, blue streaks are dark matter, cyan points are electrons.

## What is true, and what is drawn

- Dark matter outweighs ordinary matter by about 5.4 to 1. The Sun moves around the galaxy at about 230 km/s.
- "Millions through an apple every second" holds if dark matter is made of particles of up to about 100 GeV. Nobody knows that yet, and the film says so.
- The Swan, its stars and the Milky Way are where they are in the sky. Particle sizes, speeds and numbers are not to scale.
- The rock of the Gran Sasso (1,400 m) reduces cosmic rays by about a million.
- The detector follows the layout of CYGNO-04: water, copper, 0.4 m³ of a helium-based gas, amplification foils and cameras on two sides. It is simplified; the water tanks are drawn transparent.
- The picture of the recoil is a simulation, and is labelled so. No dark matter particle has been observed, by CYGNO or by anyone else.

Sources: [CYGNO-04 status, IDM 2026](https://indico.capa.unizar.es/event/40/contributions/862/) ·
[the CYGNO experiment](https://arxiv.org/abs/2306.04568) ·
[dark matter searches underground at LNGS](https://indico.cern.ch/event/1556684/contributions/6614350/)

## Make it again

You need [Blender 5.3](https://www.blender.org/), FFmpeg, and Python with NumPy and Pillow.
The title cards use the Garamond that comes with Windows. A graphics card with
8 GB renders the film in a few hours.

```
cd film
python script.py                                               # the clock of the film
blender -b -P space.py -- galaxy --at 3 11 --scale 50          # two stills, half size
python make.py                                                 # everything
```

`make.py` keeps the frames it has finished in `film/build`, so it can be stopped and resumed;
delete `film/build/frames/<shot>` to draw a shot again.

| File | What it holds |
|---|---|
| [script.py](script.py) | the words, and the clock that everything else follows |
| [voice/](voice) | one recording per line: those in `en/` and `it/` are heard, the first ones (`*.ogg`) set the clock |
| [nature.py](nature.py), [space.py](space.py), [props.py](props.py), [detector.py](detector.py) | one function per shot |
| [kit.py](kit.py) | the few Blender helpers they share |
| [sound.py](sound.py) | music, effects and mix |
| [make.py](make.py) | render, titles, subtitles, final files |

To change a sentence, edit it in `script.py`, replace its recording in `voice/en/` or `voice/it/`, and set its place in
the `places.json` there: sound and subtitles follow, and nothing is rendered again as long as the line fits before the next one.
`FILM_LANG=it python make.py` makes the Italian version, *Il vento invisibile*, from the same pictures.

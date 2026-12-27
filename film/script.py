"""The Invisible Wind: narration and clock.

Picture, music and effects keep the clock of the first English recordings
(film/voice/*.ogg). The words are heard in the new voices, film/voice/new/en
and film/voice/new/it: a line starts on its cue, so a take can be replaced
without rendering anything, as long as it fits before the next line.

A line is (voice, text, pause after it in seconds). He tells the everyday
images, she tells the science.

FILM_LANG=it makes the Italian version, FILM_VOICES=old the one with the first
voices (film/voice/*.ogg and film/voice/it).
"""
import os
import subprocess
from functools import cache
from pathlib import Path

FPS = 24
VOICE = Path(__file__).parent / "voice"
LANGUAGE = os.environ.get("FILM_LANG", "en")
OLD = os.environ.get("FILM_VOICES", "new") == "old"
TAKES = VOICE / {"en": ".", "it": "it"}[LANGUAGE] if OLD else VOICE / "new" / LANGUAGE

# shot: (silence before the first line, lines)
SHOTS = {
    "tree": (3.2, [
        ("he", "No one has ever seen the wind.", 0.9),
        ("he", "We see the leaves move, and we know it's there.", 1.3),
        ("she", "Above our heads, there is something just as invisible.", 0.4),
        ("she", "It fills our whole galaxy, and we know it only by what it moves.", 0.7),
        ("she", "We call it dark matter.", 5.5),
    ]),
    "galaxy": (1.2, [
        ("she", "Take a galaxy. A hundred billion suns, turning together.", 0.8),
        ("she", "The outermost stars move so fast that they ought to fly away, like drops from a spinning umbrella.", 2.2),
        ("she", "But they stay.", 1.6),
        ("he", "So, what is holding them?", 0.9),
        ("she", "Something that gives no light, and casts no shadow.", 2.6),
    ]),
    "scales": (0.8, [
        ("he", "Take a pair of scales. On one side, put everything we know.", 0.4),
        ("he", "The stars, the planets, the sea, you and me.", 1.0),
        ("he", "On the other side, the dark matter.", 2.4),
        ("she", "It weighs more than five times as much. And we can't see it.", 1.6),
    ]),
    "apple": (0.9, [
        ("he", "And it isn't only out there. It should be here, too.", 0.8),
        ("she", "If dark matter is made of particles, as many of us suspect, millions of them could be crossing this apple every second.", 0.8),
        ("she", "They leave no mark. They pass through walls, through mountains, through us.", 0.6),
        ("he", "As if the world were made of glass.", 2.8),
    ]),
    "bicycle": (1.0, [
        ("he", "So how do you catch a wind that blows through everything?", 0.8),
        ("he", "First, you work out where it comes from.", 1.0),
        ("he", "Picture a perfectly still day. Not a leaf is moving.", 1.4),
        ("he", "Now, get on a bicycle.", 2.8),
        ("he", "There's a wind in your face. But the air hasn't moved.", 0.5),
        ("he", "You have.", 1.6),
    ]),
    "sun": (0.8, [
        ("she", "Our Sun is doing the same. It carries us around the galaxy, at more than two hundred kilometres every second.", 0.4),
        ("he", "Rome to Paris, in five seconds.", 0.9),
        ("she", "So dark matter should reach us as a headwind, from the direction we are heading.", 1.8),
    ]),
    "swan": (0.8, [
        ("she", "In the sky, that direction has a name. Cygnus, the Swan.", 1.4),
        ("he", "The Italian word is cigno. And CYGNO is the name of our experiment.", 1.2),
        ("she", "As the hours pass, the Swan crosses the sky, and the wind turns with it.", 1.2),
        ("she", "Nothing on Earth does that. Not the rocks, not the air, not our own instruments.", 0.6),
        ("he", "Only something from beyond the Earth can follow the stars.", 1.6),
    ]),
    "mountain": (0.9, [
        ("he", "But to hear a whisper, you need silence.", 0.8),
        ("she", "And the sky is noisy. Particles rain down on us, day and night.", 0.7),
        ("she", "So we went under the Gran Sasso, in central Italy, beneath fourteen hundred metres of rock.", 1.0),
        ("she", "Down here, that rain is a million times thinner.", 1.8),
    ]),
    "box": (0.8, [
        ("she", "This is where our next detector is taking shape. A wall of water. A shell of copper.", 0.6),
        ("she", "And at the centre, a box that is almost empty.", 1.0),
        ("he", "Almost. Inside there is gas, about as thin as the air you are breathing.", 1.6),
    ]),
    "billiards": (0.6, [
        ("he", "Why gas? Imagine a game of billiards, with a cue ball that nobody can see.", 0.8),
        ("he", "Suddenly, a ball runs away.", 2.2),
        ("he", "You never saw what hit it. But look at where it goes, and you can tell where the blow came from.", 1.8),
        ("she", "In our box, the billiard balls are atoms of helium. And in a gas, they have room to run.", 1.0),
    ]),
    "recoil": (0.8, [
        ("she", "Once in a very long while, one of them could be struck.", 1.4),
        ("she", "It leaps forward, tearing electrons from the gas, and leaves a trail.", 0.4),
        ("he", "Like footprints in fresh snow.", 1.2),
        ("she", "An electric field draws the trail, intact, to the edge of the box.", 1.4),
    ]),
    "avalanche": (0.6, [
        ("she", "There, in holes as thin as a hair, each electron sets off an avalanche.", 0.9),
        ("she", "And the avalanche shines.", 2.0),
    ]),
    "photo": (0.6, [
        ("he", "In the dark, a camera is waiting.", 1.6),
        ("she", "And here it is. The portrait of an atom in flight.", 0.6),
        ("she", "The whole journey, no longer than a grain of sand.", 2.4),
    ]),
    "leaves": (0.8, [
        ("he", "One picture proves nothing. A single leaf can move for a thousand reasons.", 1.4),
        ("he", "But when a hundred leaves all lean the same way,", 1.2),
        ("he", "that is the wind.", 3.0),
        ("she", "It hasn't happened yet. Not to us, not to anyone.", 0.6),
        ("she", "The day it does, we will know, at last, what holds the galaxies together.", 2.2),
    ]),
    "dawn": (1.0, [
        ("he", "No one has ever seen the wind.", 1.3),
        ("she", "But under a mountain, in Italy, someone is watching the leaves.", 11.0),
    ]),
}

ITALIAN = {
    "tree": ["Nessuno ha mai visto il vento.",
             "Vediamo muoversi le foglie, e sappiamo che c'è.",
             "Sopra di noi c'è qualcosa di altrettanto invisibile.",
             "Riempie tutta la galassia, e la conosciamo solo da ciò che muove.",
             "La chiamiamo materia oscura."],
    "galaxy": ["Prendiamo una galassia. Cento miliardi di soli, che girano insieme.",
               "Le stelle più esterne corrono così veloci che dovrebbero volare via, come gocce da un ombrello che gira.",
               "E invece restano.",
               "Che cosa le trattiene?",
               "Qualcosa che non fa luce, e non fa ombra."],
    "scales": ["Prendiamo una bilancia. Su un piatto, tutto ciò che conosciamo.",
               "Le stelle, i pianeti, il mare, tu, e io.",
               "Sull'altro piatto, la materia oscura.",
               "Pesa più di cinque volte tanto. E non riusciamo a vederla."],
    "apple": ["E non è solo lassù. Dovrebbe essere anche qui.",
              "Se la materia oscura è fatta di particelle, come molti di noi sospettano, "
              "milioni potrebbero attraversare questa mela ogni secondo.",
              "Non lasciano traccia. Attraversano i muri, le montagne, e noi.",
              "Come se il mondo fosse di vetro."],
    "bicycle": ["Ma come si cattura un vento che attraversa ogni cosa?",
                "Per prima cosa, bisogna capire da dove viene.",
                "Immaginate una giornata senza vento. Non si muove una foglia.",
                "Ora, salite in bicicletta.",
                "Sentite il vento in faccia. Ma l'aria non si è mossa.",
                "Voi, sì."],
    "sun": ["Il nostro Sole fa lo stesso. Ci porta attraverso la galassia, a più di duecento chilometri al secondo.",
            "Da Roma a Parigi, in cinque secondi.",
            "Così la materia oscura dovrebbe venirci incontro come un vento, dalla direzione in cui andiamo."],
    "swan": ["Nel cielo, quella direzione ha un nome. Cygnus, il Cigno.",
             "E CYGNO, con la ipsilon, è il nome del nostro esperimento.",
             "Con il passare delle ore, il Cigno attraversa il cielo, e il vento gira con lui.",
             "Nulla, sulla Terra, fa così. Non le rocce, non l'aria, non i nostri strumenti.",
             "Solo ciò che viene da oltre la Terra può seguire le stelle."],
    "mountain": ["Ma per sentire un sussurro, serve silenzio.",
                 "E il cielo è rumoroso. Ci piovono addosso particelle, giorno e notte.",
                 "Così siamo andati sotto il Gran Sasso, in Abruzzo, al riparo di millequattrocento metri di roccia.",
                 "Quaggiù, quella pioggia è un milione di volte più rada."],
    "box": ["Qui sta nascendo il nostro prossimo rivelatore. Un muro d'acqua. Un guscio di rame.",
            "E al centro, una scatola quasi vuota.",
            "Quasi. Dentro c'è un gas, leggero più o meno come l'aria che respirate."],
    "billiards": ["Perché un gas? Immaginate un biliardo, con una biglia che nessuno può vedere.",
                  "All'improvviso, un'altra biglia scappa via.",
                  "Non avete visto che cosa l'ha colpita. Ma guardate dove va, e capirete da dove è arrivato il colpo.",
                  "Nella nostra scatola, le biglie sono atomi di elio. E in un gas, hanno spazio per correre."],
    "recoil": ["Molto, molto di rado, uno di loro potrebbe essere colpito.",
               "Balza in avanti, strappa elettroni al gas, e lascia una scia.",
               "Come impronte nella neve fresca.",
               "Un campo elettrico porta la scia, intatta, fino al bordo della scatola."],
    "avalanche": ["Lì, in fori sottili come un capello, ogni elettrone scatena una valanga.",
                  "E la valanga brilla."],
    "photo": ["Nel buio, una fotocamera aspetta.",
              "Ed eccolo. Il ritratto di un atomo in volo.",
              "Tutto il viaggio, non più lungo di un granello di sabbia."],
    "leaves": ["Una foto sola non prova nulla. Una foglia può muoversi per mille motivi.",
               "Ma quando cento foglie si piegano tutte dalla stessa parte,",
               "quello è il vento.",
               "Non è ancora successo. Né a noi, né a nessun altro.",
               "Quel giorno sapremo, finalmente, che cosa tiene insieme le galassie."],
    "dawn": ["Nessuno ha mai visto il vento.",
             "Ma sotto una montagna, in Italia, qualcuno sta guardando le foglie."],
}
# the first voices still say the former last line of "leaves"
FORMER = {"en": "Dark matter may turn out to be something else entirely. That's why we call it research.",
          "it": "La materia oscura potrebbe rivelarsi tutt'altra cosa. È per questo che la chiamiamo ricerca."}
BREATH = 0.35       # shortest silence between two lines

# moments shared by the picture and the sound: (line, "start" or "end" of it, seconds from there)
EVENTS = {
    ("scales", "dark"): (3, "end", -0.35),
    ("box", "water"): (1, "start", 2.75),
    ("box", "copper"): (1, "start", 4.05),
    ("billiards", "hit"): (2, "start", 0.98),
    ("recoil", "hit"): (1, "end", -0.42),
    ("avalanche", "shine"): (2, "start", 0.75),
    ("photo", "click"): (2, "start", -0.35),
    ("photo", "land"): (3, "end", -1.05),
}


def take(shot: str, i: int) -> Path:
    return VOICE / f"{shot}_{i + 1}.ogg"


@cache
def seconds(path: Path) -> float:
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                   "format=duration", "-of", "csv=p=0", str(path)])
    return float(out)


@cache
def clock(shot: str) -> tuple[list[tuple[float, float]], float]:
    """(start, end) of each line inside the shot, and the shot length."""
    t, lines = SHOTS[shot]
    cues = []
    for i, (_, _, pause) in enumerate(lines):
        end = t + seconds(take(shot, i))
        cues.append((t, end))
        t = end + pause
    return cues, round(t * FPS) / FPS


def spoken(shot: str) -> list[tuple[float, float, str, Path]]:
    """(start, end, text, recording) of each line as it is heard: it starts on its cue, or a breath
    after the line before it. If its last word belongs to something on screen, a longer line starts earlier."""
    cues, length = clock(shot)
    words = ITALIAN[shot] if LANGUAGE == "it" else [text for _, text, _ in SHOTS[shot][1]]
    if OLD and shot == "leaves":
        words = [*words[:-1], FORMER[LANGUAGE]]
    out, end = [], -BREATH
    lands = {line for (s, _), (line, edge, _) in EVENTS.items() if s == shot and edge == "end" and not OLD}
    for i, ((cue, cue_end), text) in enumerate(zip(cues, words, strict=True)):
        path = TAKES / take(shot, i).name
        early = min(0.5, max(0, seconds(path) - (cue_end - cue))) if i + 1 in lands else 0
        start = max(cue - early, end + BREATH)
        end = start + seconds(path)
        assert start - cue < 0.6 and end < length, f"{shot} {i + 1} is too long: {text}"
        out.append((start, end, text, path))
    return out


def event(shot: str, name: str) -> float:
    line, edge, offset = EVENTS[shot, name]
    return clock(shot)[0][line - 1][edge == "end"] + offset


def starts() -> dict[str, float]:
    t, out = 0.0, {}
    for shot in SHOTS:
        out[shot] = t
        t += clock(shot)[1]
    return out


if __name__ == "__main__":
    for shot, t0 in starts().items():
        cues, length = clock(shot)
        print(f"{int(t0 // 60)}:{t0 % 60:05.2f}  {shot:10} {length:5.1f}s ",
              " ".join(f"{a:.1f}-{b:.1f}" for a, b in cues))
    print("total", sum(clock(s)[1] for s in SHOTS))

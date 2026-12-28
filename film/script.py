"""The Invisible Wind: narration and clock.

A line is (voice, text, length, pause after it), in seconds. The lengths set the
clock of the pictures, music and effects. The words are heard in the recordings
of voice/en and voice/it, placed by the places.json beside them: a recording can
be replaced without rendering anything, as long as it fits before the next line.

He tells the everyday images, she tells the science.

FILM_LANG=it makes the Italian version.
"""
import json
import os
from functools import cache
from pathlib import Path

FPS = 24
VOICE = Path(__file__).parent / "voice"
LANGUAGE = os.environ.get("FILM_LANG", "en")
TAKES = VOICE / LANGUAGE

# shot: (silence before the first line, lines)
SHOTS = {
    "tree": (3.2, [
        ("he", "No one has ever seen the wind.", 2.423333, 0.9),
        ("he", "We see the leaves move, and we know it's there.", 2.968708, 1.3),
        ("she", "Above our heads, there is something just as invisible.", 2.979208, 0.4),
        ("she", "It fills our whole galaxy, and we know it only by what it moves.", 3.952667, 0.7),
        ("she", "We call it dark matter.", 1.653, 5.5),
    ]),
    "galaxy": (1.2, [
        ("she", "Take a galaxy. A hundred billion suns, turning together.", 3.527625, 0.8),
        ("she", "The outermost stars move so fast that they ought to fly away, like drops from a spinning umbrella.", 5.623458, 2.2),
        ("she", "But they stay.", 1.176, 1.6),
        ("he", "So, what is holding them?", 1.835792, 0.9),
        ("she", "Something that gives no light, and casts no shadow.", 2.909292, 2.6),
    ]),
    "scales": (0.8, [
        ("he", "Take a pair of scales. On one side, put everything we know.", 4.160583, 0.4),
        ("he", "The stars, the planets, the sea, you and me.", 3.238292, 1.0),
        ("he", "On the other side, the dark matter.", 2.670583, 2.4),
        ("she", "It weighs more than five times as much. And it is invisible.", 3.617583, 1.6),
    ]),
    "apple": (0.9, [
        ("he", "And it isn't only out there. It should be here, too.", 3.279125, 0.8),
        ("she", "If dark matter is made of particles, millions of them could be crossing this apple every second.", 7.04725, 0.8),
        ("she", "They leave no mark. They pass through walls, through mountains, through us.", 4.057083, 0.6),
        ("he", "As if the world were made of glass.", 2.915875, 2.8),
    ]),
    "bicycle": (1.0, [
        ("he", "So how do you catch a wind that blows through everything?", 3.481792, 0.8),
        ("he", "First, you work out where it comes from.", 2.62275, 1.0),
        ("he", "Picture a perfectly still day. Not a leaf is moving.", 4.054792, 1.4),
        ("he", "Now, get on a bicycle.", 1.860875, 2.8),
        ("he", "There's a wind in your face. But the air hasn't moved.", 4.057792, 0.5),
        ("he", "You have.", 1.043167, 1.6),
    ]),
    "sun": (0.8, [
        ("she", "Our Sun is doing the same. It carries us around the galaxy, at more than two hundred kilometres every second.", 6.400667, 0.4),
        ("he", "Rome to Paris, in five seconds.", 2.659625, 0.9),
        ("she", "So dark matter should reach us as a headwind, from the direction we are heading.", 4.215333, 1.8),
    ]),
    "swan": (0.8, [
        ("she", "In the sky, that direction has a name. Cygnus, the Swan.", 3.576833, 1.4),
        ("he", "From that Latin name comes the name of our experiment: CYGNO.", 5.43, 1.2),
        ("she", "As the hours pass, the Swan crosses the sky, and the wind turns with it.", 4.328792, 1.2),
        ("she", "Nothing on Earth does that. Not the rocks, not the air, not our own instruments.", 4.451583, 0.6),
        ("he", "Only something from beyond the Earth can follow the stars.", 4.031792, 1.6),
    ]),
    "mountain": (0.9, [
        ("he", "But to hear a whisper, you need silence.", 3.027625, 0.8),
        ("she", "And the sky is noisy. Particles rain down on us, day and night.", 3.999542, 0.7),
        ("she", "So we went under the Gran Sasso, in central Italy, beneath fourteen hundred metres of rock.", 5.538208, 1.0),
        ("she", "Down here, that rain is a million times thinner.", 2.702125, 1.8),
    ]),
    "box": (0.8, [
        ("she", "This is where our next detector is taking shape. A wall of water. A shell of copper.", 5.052417, 0.6),
        ("she", "And at the centre, a box that is almost empty.", 2.9245, 1.0),
        ("he", "Almost. Inside there is gas, about as thin as the air you are breathing.", 4.991125, 1.6),
    ]),
    "billiards": (0.6, [
        ("he", "Why gas? Imagine a game of billiards, with a cue ball that nobody can see.", 5.267917, 0.8),
        ("he", "Suddenly, a ball runs away.", 2.519208, 2.2),
        ("he", "You never saw what hit it. But look at where it goes, and you can tell where the blow came from.", 6.122375, 1.4),
        ("she", "For decades, all over the world, we have searched for that blow in many ways, with larger and larger detectors.", 6.7, 1.2),
        ("he", "Most of them listen for the click of the ball. We want to see where the blow comes from.", 5.45, 0.9),
        ("he", "In a liquid or a crystal, the ball stops at once.", 3.8, 0.9),
        ("she", "In our box, the billiard balls are atoms of helium. And in a gas, they have room to run.", 5.160208, 1.0),
    ]),
    "recoil": (0.8, [
        ("she", "Once in a while, one of them could be struck.", 2.851708, 1.4),
        ("she", "It leaps forward, tearing electrons from the gas, and leaves a trail.", 3.76025, 0.4),
        ("he", "Like footprints in fresh snow.", 2.634708, 1.2),
        ("she", "An electric field draws the trail, intact, to the edge of the box.", 3.933917, 1.4),
    ]),
    "avalanche": (0.6, [
        ("she", "There, in holes as thin as a hair, each electron sets off an avalanche.", 4.179042, 0.9),
        ("she", "And the avalanche shines.", 1.695958, 2.0),
    ]),
    "photo": (0.6, [
        ("he", "In the dark, a camera is waiting.", 2.738542, 1.6),
        ("she", "And here it is. The portrait of an atom in flight.", 3.026792, 0.6),
        ("she", "The whole journey, no longer than a grain of sand.", 2.699042, 2.4),
    ]),
    "leaves": (0.8, [
        ("he", "One picture is a beginning. A single leaf can move for a thousand reasons.", 5.557333, 1.4),
        ("he", "But when a hundred leaves all lean the same way,", 3.294792, 1.2),
        ("he", "that is the wind.", 1.831667, 3.0),
        ("she", "That is the day we are working for.", 3.044375, 0.6),
        ("she", "On that day, we will know, at last, what holds the galaxies together.", 5.093583, 2.2),
    ]),
    "dawn": (1.0, [
        ("he", "No one has ever seen the wind.", 2.483833, 1.3),
        ("she", "But under a mountain, in Italy, someone is watching the leaves.", 3.6475, 11.0),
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
               "Pesa più di cinque volte tanto. Ed è invisibile."],
    "apple": ["E non è solo lassù. Dovrebbe essere anche qui.",
              "Se la materia oscura è fatta di particelle, "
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
             "Da quel nome latino viene quello del nostro esperimento: CYGNO, con la ipsilon.",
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
                  "Da decenni, in tutto il mondo, cerchiamo quel colpo in modi diversi, con rivelatori sempre più grandi.",
                  "Quasi tutti ascoltano il rumore della biglia. Noi vogliamo vedere da dove arriva il colpo.",
                  "In un liquido, o in un cristallo, la biglia si ferma subito.",
                  "Nella nostra scatola, le biglie sono atomi di elio. E in un gas, hanno spazio per correre."],
    "recoil": ["Ogni tanto, uno di loro potrebbe essere colpito.",
               "Balza in avanti, strappa elettroni al gas, e lascia una scia.",
               "Come impronte nella neve fresca.",
               "Un campo elettrico porta la scia, intatta, fino al bordo della scatola."],
    "avalanche": ["Lì, in fori sottili come un capello, ogni elettrone scatena una valanga.",
                  "E la valanga brilla."],
    "photo": ["Nel buio, una fotocamera aspetta.",
              "Ed eccolo. Il ritratto di un atomo in volo.",
              "Tutto il viaggio, non più lungo di un granello di sabbia."],
    "leaves": ["Una foto è un inizio. Una foglia può muoversi per mille motivi.",
               "Ma quando cento foglie si piegano tutte dalla stessa parte,",
               "quello è il vento.",
               "È il giorno per cui lavoriamo.",
               "Quel giorno sapremo, finalmente, che cosa tiene insieme le galassie."],
    "dawn": ["Nessuno ha mai visto il vento.",
             "Ma sotto una montagna, in Italia, qualcuno sta guardando le foglie."],
}

# moments shared by the picture and the sound: (line, "start" or "end" of it, seconds from there)
EVENTS = {
    ("scales", "dark"): (3, "end", -0.35),
    ("box", "water"): (1, "start", 2.75),
    ("box", "copper"): (1, "start", 4.05),
    ("billiards", "hit"): (2, "start", 0.98),
    ("billiards", "click"): (5, "start", -0.7),
    ("billiards", "stop"): (6, "start", 2.3),
    ("recoil", "hit"): (1, "end", -0.42),
    ("avalanche", "shine"): (2, "start", 0.75),
    ("photo", "click"): (2, "start", -0.35),
    ("photo", "land"): (3, "end", -1.05),
}


@cache
def clock(shot: str) -> tuple[list[tuple[float, float]], float]:
    """(start, end) of each line inside the shot, and the shot length."""
    t, lines = SHOTS[shot]
    cues = []
    for _, _, length, pause in lines:
        end = t + length
        cues.append((t, end))
        t = end + pause
    return cues, round(t * FPS) / FPS


@cache
def places() -> dict[str, dict[str, float]]:
    """Of each line, in seconds of its shot: start and end of the words, and for a long one the pause where its
    subtitle breaks. "lead" is the silence before the first word in the recording."""
    return json.loads((TAKES / "places.json").read_text())


def spoken(shot: str) -> list[tuple[dict[str, float], str, Path]]:
    """(place, text, recording) of each line as it is heard."""
    words = ITALIAN[shot] if LANGUAGE == "it" else [text for _, text, _, _ in SHOTS[shot][1]]
    out = [(places()[f"{shot}_{i}"], text, TAKES / f"{shot}_{i}.flac") for i, text in enumerate(words, 1)]
    ends = [0, *(place["end"] for place, _, _ in out)]
    assert all(end < place["start"] for end, (place, _, _) in zip(ends, out)) and ends[-1] < clock(shot)[1], f"lines overlap in {shot}"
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

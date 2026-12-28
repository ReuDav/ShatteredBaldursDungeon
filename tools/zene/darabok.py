"""Fifteen original pieces, written for this game.

Every region has its own key, metre, players and theme.  Its three pieces
share that theme: the calm one sings it, the tense one breaks it into scraps
over a driving pulse, the boss piece hammers it out in the brass.

Names end in ``_a``, so another version of a piece can stand beside it.
"""

from __future__ import annotations

from szerzo import Part, Piece


def d(ki, szoveg, **o):
    return "dallam", dict(ki=ki, szoveg=szoveg, **o)


def pad(*kik, **o):
    return "szonyeg", dict(kik=kik, **o)


def penget(ki, *mintak, **o):
    return "pengetes", dict(ki=ki, mintak=mintak, **o)


def hajt(ki, minta, **o):
    return "hajtas", dict(ki=ki, minta=minta, **o)


def bas(ki, **o):
    return "basszus", dict(ki=ki, **o)


def alap(ki, hang, **o):
    return "alap", dict(ki=ki, hang=hang, **o)


def dob(**rows):
    return "dob", rows


def jel(mi, *hol, **o):
    return "jel", dict(mi=mi, hol=hol, **o)


#: Who takes over a tune when a passage comes back.
_SWAP = {"harsona": "kurt", "kurt": "harsona", "hegeduk": "hegedu", "fagott": "bracsak",
         "bracsak": "csellok", "citera": "hegedu", "furulya": "oboa", "oboa": "furulya",
         "okarina": "oboa", "basszusfurulya": "fagott", "vonos_psz": "hegedu",
         "hegedu": "vonos_psz"}


def again(parts: list[Part], up: int, power: float = 0.0) -> list[Part]:
    """The passage once more in another key, its tunes in other hands."""
    out = []
    for part in parts:
        layers = []
        for kind, options in part.layers:
            if kind == "dallam":
                options = dict(options, ki=_SWAP.get(options["ki"], options["ki"]))
            layers.append((kind, options))
        end = None if part.end is None else min(1.0, part.end + power)
        out.append(Part(part.chords, layers, min(1.0, part.power + power), end, part.up + up))
    return out


LOW = ("csellok", "d2"), ("csellok", "a2")
STRINGS = (*LOW, ("bracsak", "f3"), ("bracsak", "c4"))
FULL = (("bogo", "d2"), ("csellok", "a2"), ("bracsak", "f3"), ("hegeduk", "c4"), ("hegeduk", "a4"))
LOWS = (("bogo", "d2"), ("csellok", "d3"), ("bracsak", "a3"))

PIECES: dict[str, Piece] = {}

# ----------------------------------------------------------------------
# Csatorna: D dór.  Lant és basszusfurulya egy nedves boltív alatt.
# ----------------------------------------------------------------------
SA = "Dm Dm C G Dm F C Dm"
SB = "Bb F C Dm Bb F G Am"
SEW_A = ("d4:1.5 e4:.5 f4:1 a4:1 | g4:1.5 f4:.5 e4:1 d4:1 | e4:2 g4:1 c4:1 | d4:3 r:1 |"
         "f4:1.5 g4:.5 a4:1 d5:1 | c5:1.5 a4:.5 f4:2 | g4:1 e4:1 c4:1 e4:1 | d4:3 r:1")
SEW_B = ("d5:1.5 c5:.5 bb4:1 f4:1 | a4:3 c5:1 | g4:1.5 a4:.5 g4:1 e4:1 | f4:2 d4:2 |"
         "d5:1 f5:1 e5:1 d5:1 | c5:2 a4:2 | b4:1.5 a4:.5 g4:1 b4:1 | a4:3 r:1")
SEW_ANS = ("r:4 | a4:1 g4:.5 f4:.5 e4:2 | r:4 | b4:1 a4:.5 g4:.5 d4:2 | r:4 |"
           "f4:1 a4:1 c5:2 | r:4 | f4:.5 e4:.5 d4:3")
LUTE4 = ("0@0 2@.5 3@1 4@1.5 5@2 4@2.5 3@3 2@3.5", "0@0 2@1 3@1.5 4@2 3@3 4@3.5",
         "0@0 3@.5 2@1 4@1.5 3@2 5@3", "0@0 2@.5 4@1 5@2")
SPARSE4 = ("0@0 3@1.5 4@2", "0@0 2@1 5@2.5", "0@0 4@2 3@3", "0@0 5@1")
PIECES["sewers_a"] = Piece("Zöld víz a boltív alatt", 66, 4, [
    Part("Dm Dm C G", [penget("lant", *LUTE4, kozep="d3"), alap("csellok", "d2 a2", gain=.8)],
         .42, .5),
    Part(SA, [penget("lant", *LUTE4, kozep="d3"), alap("csellok", "d2 a2", gain=.7),
              d("basszusfurulya", SEW_A, gain=1.25)], .52),
    Part(SA, [penget("lant", *LUTE4, kozep="d3", dupla="harfa"), pad(*STRINGS, gain=.7),
              d("basszusfurulya", SEW_A, gain=1.2), d("vonos_psz", SEW_ANS, gain=.55, fel=12),
              dob(keret="6...|....|4..3|....")], .56, .62),
    Part(SB, [penget("koboz", *LUTE4, kozep="d3", gain=.8), pad(*FULL, gain=.75),
              d("furulya", SEW_B, gain=1.15, terc="basszusfurulya"),
              dob(keret="6..3|4...", csorgo="..2...2.", gain=.8)], .62, .72),
    Part("Dm C Bb Am", [penget("harfa", *SPARSE4, kozep="d2"), pad(*STRINGS, gain=.7),
                        d("csellok", "a3:3 g3:1 | e3:3 g3:1 | f3:2 d3:2 | e3:4", gain=1.0)],
         .55, .42),
    Part(SA, [penget("harfa", *SPARSE4, kozep="d2"), alap("bogo", "d2", gain=.6),
              d("hegedu", SEW_A, gain=1.0, fel=0), jel("citera", 7, 15, 23, 30, gain=.5)], .46),
    Part(SA, [penget("lant", *LUTE4, kozep="d3"), penget("harfa", *SPARSE4, kozep="d2", gain=.7),
              pad(*STRINGS, gain=.75), d("hegedu", SEW_ANS, gain=.7, fel=12),
              d("basszusfurulya", SEW_A, gain=1.2), dob(keret="6...|..3.|5...|..2.")], .58, .68),
    Part(SB, [penget("koboz", *LUTE4, kozep="d3", gain=.8), penget("harfa", *LUTE4, kozep="d3",
                                                                   gain=.5),
              pad(*FULL, gain=.9), d("hegedu", SEW_B, gain=1.05, terc="bracsak"),
              d("furulya", SEW_B, gain=.7), dob(keret="7..3|5..3", keret_t="..3.|..4.", gain=.9)],
         .72, .80),
    Part(SA, [penget("lant", *LUTE4, kozep="d3"), pad(*STRINGS, gain=.65),
              d("furulya", SEW_A, gain=1.0)], .62, .5),
    Part("Dm Dm C G Dm Dm", [penget("lant", *LUTE4[1:], kozep="d3"),
                             alap("csellok", "d2 a2", gain=.75),
                             jel("harang", 0, hang="d4", gain=.35)], .48, .40),
], 4.2, .60)

ST = "Dm Dm Bb Bb Gm Gm A A"
SEW_FRAG = ("d3:1.5 e3:.5 f3:2 | r:4 | r:2 f3:1 a3:1 | f3:3 r:1 | d3:1.5 e3:.5 f3:2 | r:4 |"
            "e3:1 g3:1 f3:1 e3:1 | c#3:3 r:1")
PULSE = "X.11.1X.1.1.X.1."
PIECES["sewers_tense_a"] = Piece("Valami mozog a vízben", 98, 4, [
    Part("Dm Dm Dm Dm", [hajt("csello_pizz", "X.....1.", kozep="d2"),
                         alap("remego_cs", "d2", gain=.5), dob(keret="5.......|......3.")], .4, .5),
    Part(ST, [hajt("csello_spic", PULSE, kozep="d2", gain=.8), alap("remego", "a3", gain=.35),
              dob(keret="6.....3.", darb_t="..2...2.", gain=.8)], .5),
    Part(ST, [hajt("csello_spic", PULSE, kozep="d2", gain=.8), pad(*LOWS, gain=.55),
              d("fagott", SEW_FRAG, gain=1.0), dob(keret="6..3..4.", darb_t="..2.2.3.")],
         .56, .62),
    Part("Gm Gm Dm Dm Eb Eb A A", [
        hajt("csello_spic", PULSE, kozep="d2", gain=.8), hajt("bracsa_spic", "1.8.5.8.",
                                                              kozep="d3", gain=.55),
        pad(*FULL, gain=.6), d("hegedu", "bb4:3 a4:1 | g4:4 | a4:3 g4:1 | f4:4 | g4:2 bb4:2 |"
                                         "eb5:4 | e5:2 c#5:2 | a4:4", gain=.9),
        dob(keret="7..4..5.", darb="....5...", darb_t="..2.2.32")], .64, .76),
    Part("Dm Dm Dm Dm", [alap("remego", "d4 a4", gain=.4), alap("bogo", "d2", gain=.7),
                         d("basszusfurulya", "a4:2 g4:.5 f4:.5 e4:1 | d4:4 | r:4 |"
                                             "c#4:1 d4:3", gain=1.1), dob(keret="4.......")],
         .42, .45),
    Part(ST, [hajt("csello_spic", PULSE, kozep="d2", gain=.8), hajt("csello_pizz", "X..5..8.",
                                                                    kozep="d2", gain=.6),
              pad(*LOWS, gain=.6), d("kurt", SEW_FRAG, gain=.8),
              dob(keret="7..3..5.", darb_t="..2.3.3.")], .55, .70),
    Part("Gm Gm Dm Dm Eb Eb A A", [
        hajt("csello_spic", "X.11X.1.X.11X.51", kozep="d2", gain=.8),
        hajt("hegedu_spic", "1.8.5.8.1.8.5.83", kozep="d4", gain=.5), pad(*FULL, gain=.7),
        d("hegeduk", "d5:3 c5:1 | bb4:4 | a4:2 d5:2 | f5:4 | eb5:3 d5:1 | bb4:4 | c#5:2 e5:2 |"
                     "a5:4", gain=.95, terc="bracsak"),
        dob(ostob="8.....5.", keret="..4.5..4", darb_t="2.323.32"),
        jel("tanyer", 28, gain=.35)], .74, .88),
    Part(ST, [hajt("csello_spic", PULSE, kozep="d2", gain=.8), pad(*LOWS, gain=.55),
              d("fagott", SEW_FRAG, gain=.9), dob(keret="6..3..4.")], .62, .5),
    Part("Dm Dm Bb A", [hajt("csello_pizz", "X.....1.", kozep="d2"),
                        alap("remego_cs", "d2", gain=.45), dob(keret="5.......")], .45, .4),
] , 3.0, .42)

GOO_A = ("d3:1 d3:.5 e3:.5 f3:1 a3:1 | g3:1.5 f3:.5 e3:2 | f3:1 f3:.5 g3:.5 a3:1 bb3:1 |"
         "a3:3 r:1 | bb3:1.5 a3:.5 g3:1 bb3:1 | a3:1 f3:1 d3:2 | e3:1 g3:1 f3:1 e3:1 | c#3:3 r:1")
GOO_B = ("f4:2 a4:1 d5:1 | c5:1.5 bb4:.5 a4:2 | bb4:2 g4:1 d5:1 | c#5:3 r:1 |"
         "d5:1 e5:1 f5:1 a5:1 | g5:1.5 f5:.5 d5:2 | eb5:1 d5:1 bb4:1 g4:1 | a4:3 r:1")
GH = "Dm C Bb A Gm Dm Eb A"
GH2 = "Dm F Gm A Dm Gm Eb A"
GDR = dict(nagydob="8.....5.|7..4..6.", tam_a="....5...|..4...45", tam_f="......3.|....4.4.")
PIECES["sewers_boss_a"] = Piece("A Nyálka ébredése", 124, 4, [
    Part("Dm Dm Dm Dm", [hajt("csello_spic", "X.1.X1.1X.1.3.2.", kozep="d2"),
                         dob(nagydob="8.......|7.....5.", ostob="....5...")], .6, .75),
    Part(GH, [hajt("csello_spic", "X.1.X1.1X.1.3.1.", kozep="d2", gain=.8), bas("tuba", gain=.8),
              d("harsona", GOO_A, gain=1.05), dob(**GDR)], .74),
    Part(GH, [hajt("csello_spic", "X.1.X1.1X.1.3.1.", kozep="d2", gain=.8),
              hajt("bracsa_spic", "1.5.8.5.", kozep="d3", gain=.6), bas("tuba", gain=.8),
              d("harsona", GOO_A, gain=1.0), d("kurt", GOO_A, gain=.8, fel=12),
              pad(*FULL, gain=.45), dob(**GDR, keret_t="..3...33")], .8, .86),
    Part(GH2, [hajt("csello_spic", "X.8.5.8.X.8.5.31", kozep="d2", gain=.8), pad(*FULL, gain=.6),
               d("hegeduk", GOO_B, gain=1.05, terc="bracsak"), bas("bogo", gain=.8),
               dob(**GDR, darb_t="..2.3.2.")], .8, .9),
    Part("Bb Bb Gm Gm A A", [alap("remego", "d4", gain=.5), bas("bogo", gain=.9),
                             d("basszusfurulya", "d4:3 f4:1 | bb4:4 | g4:3 a4:1 | bb4:2 g4:2 |"
                                                 "e4:4 | c#4:4", gain=1.2),
                             dob(ostob="6.......|....4...", nagydob="5.......|........"),
                             jel("tanyer", 20, gain=.4)], .55, .7),
    Part(GH, [hajt("csello_spic", "X.11X.11X.115.31", kozep="d2", gain=.8),
              hajt("harsona_st", "X.....X.", kozep="d3", gain=.5), bas("tuba", gain=.8),
              d("kurt", GOO_A, gain=1.0, fel=12, terc="harsona"), pad(*FULL, gain=.5),
              dob(**GDR, keret_t="3.3.3.33")], .86, .92),
    Part(GH2, [hajt("csello_spic", "X.8.5.8.X.8.5.31", kozep="d2", gain=.8),
               hajt("hegedu_spic", "8.5.3.5.", kozep="d4", gain=.45), pad(*FULL, gain=.7),
               d("hegeduk", GOO_B, gain=1.05), d("kurt", GOO_B, gain=.85, fel=-12),
               bas("tuba", gain=.85), dob(**GDR, darb_t="..2.3.23"), jel("gong", 0, gain=.4)],
         .94, 1.0),
    Part("Dm Dm Bb A", [hajt("csello_spic", "X.1.X1.1X.1.3.2.", kozep="d2"),
                        hajt("harsona_st", "X.......", kozep="d3", gain=.6),
                        dob(nagydob="8.......|7.....5.", ostob="....5...")], .85, .65),
], 2.4, .34, loud=.135)

# ----------------------------------------------------------------------
# Börtön: e-moll, sötét második fokkal, háromnegyed.  Orgona, vonós pszaltérium.
# ----------------------------------------------------------------------
PA = "Em Em F Em Am Em F Em"
PB = "C G Am Em C D B B"
PRI_A = ("b4:2 c5:1 | b4:3 | a4:2 c5:1 | b4:2 g4:1 | e5:2 c5:1 | b4:1.5 a4:.5 g4:1 |"
         "a4:1 g4:1 f4:1 | e4:3")
PRI_B = ("g4:2 c5:1 | d5:2 b4:1 | c5:1.5 b4:.5 a4:1 | g4:2 e4:1 | e5:2 g5:1 | f#5:2 d5:1 |"
         "d#5:2 f#5:1 | b4:3")
PRI_C = ("e3:3 | g3:2 f3:1 | f3:2 a3:1 | g3:3 | a3:2 c4:1 | b3:3 | c4:1 b3:1 a3:1 | g3:3")
ORG = (("orgona", "e2"), ("orgona", "b2"), ("orgona", "g3"), ("orgona", "e4"))
WALTZ = ("0@0 2@1 3@1.5 4@2", "0@0 3@.5 4@1 3@2", "0@0 2@.5 4@1.5 5@2", "0@0 4@1")
PSTR = (("csellok", "e2"), ("csellok", "b2"), ("bracsak", "g3"), ("bracsak", "e4"))
PFUL = (("bogo", "e2"), ("csellok", "b2"), ("bracsak", "g3"), ("hegeduk", "e4"), ("hegeduk", "b4"))
PIECES["prison_a"] = Piece("Rozsda és imádság", 60, 3, [
    Part("Em Em F Em", [pad(*ORG, gain=.6), jel("harang", 0, hang="e4", gain=.45)], .4, .46),
    Part(PA, [pad(*ORG, gain=.55), d("vonos_psz", PRI_A, gain=1.0), alap("bogo", "e2", gain=.6)],
         .48),
    Part(PA, [pad(*ORG, gain=.45), penget("harfa", *WALTZ, kozep="e2", gain=.75),
              d("vonos_psz", PRI_A, gain=.95), d("csellok", PRI_C, gain=.8),
              jel("ullo", 11, gain=.10), jel("harang", 0, 12, hang="e4", gain=.35)], .52, .6),
    Part(PB, [pad(*PFUL, gain=.8), penget("harfa", *WALTZ, kozep="e2", gain=.8),
              d("hegedu", PRI_B, gain=1.05), dob(keret="5.....|4...2.", gain=.7)], .6, .72),
    Part("Em D C B", [pad(*PSTR, gain=.8), d("csellok", "g3:2 b3:1 | a3:3 | g3:2 e3:1 | f#3:3",
                                             gain=1.0)], .58, .45),
    Part(PA, [penget("lant", *WALTZ, kozep="e3", gain=.9), alap("csellok", "e2 b2", gain=.6),
              d("basszusfurulya", PRI_A, gain=1.15, fel=-12), jel("ullo", 23, gain=.08)], .46),
    Part(PA, [penget("lant", *WALTZ, kozep="e3", gain=.9), pad(*PSTR, gain=.7),
              d("basszusfurulya", PRI_A, gain=1.1), d("vonos_psz", PRI_C, gain=.5, fel=24),
              dob(keret="5.....|......", gain=.7)], .54, .62),
    Part(PB, [pad(*PFUL, gain=.9), pad(*ORG, gain=.4), penget("harfa", *WALTZ, kozep="e2"),
              d("hegeduk", PRI_B, gain=1.0, terc="bracsak"), d("kurt", PRI_B, gain=.5, fel=-12),
              dob(keret="6...3.|5...3.", gain=.9), jel("harang", 0, hang="e4", gain=.4)],
         .7, .84),
    Part(PB, [pad(*PFUL, gain=.8), penget("harfa", *WALTZ, kozep="e2"),
              d("hegedu", PRI_B, gain=.95), dob(keret="5.....|4.....", gain=.8)], .72, .56),
    Part(PA, [pad(*ORG, gain=.5), d("vonos_psz", PRI_A, gain=.95), alap("bogo", "e2", gain=.55),
              jel("harang", 0, hang="e4", gain=.35)], .5, .44),
    Part("Em Em F Em", [pad(*ORG, gain=.55), jel("citera", 4, 10, gain=.45)], .44, .38),
], 5.2, .70)

PT = "Em Em F F Em Em C B"
PRI_FRAG = ("b3:2 c4:1 | b3:3 | r:3 | a3:1 c4:1 a3:1 | b3:2 c4:1 | b3:3 | g3:1 e3:1 g3:1 |"
            "f#3:3")
MARCH3 = "X.11.1X..1.1"
PIECES["prison_tense_a"] = Piece("Lánccsörgés", 112, 3, [
    Part("Em Em Em Em", [hajt("csello_pizz", "X...1.", kozep="e2"), jel("ullo", 3, 9, gain=.14),
                         alap("remego_cs", "e2", gain=.5)], .4, .48),
    Part(PT, [hajt("csello_spic", MARCH3, kozep="e2", gain=.8), alap("remego", "b3", gain=.35),
              dob(keret="6...3.|5.....", gain=.8), jel("ullo", 21, gain=.12)], .5),
    Part(PT, [hajt("csello_spic", MARCH3, kozep="e2", gain=.8), pad(*PSTR, gain=.5),
              d("fagott", PRI_FRAG, gain=1.0), dob(keret="6...3.|5.3...", csorgod="..2...")],
         .56, .62),
    Part("Am Am Em Em F F B B", [
        hajt("csello_spic", MARCH3, kozep="e2", gain=.8), hajt("bracsa_spic", "1.8.5.",
                                                              kozep="e3", gain=.55),
        pad(*PFUL, gain=.6), d("hegeduk", "c5:3 | e5:2 c5:1 | b4:3 | g4:2 b4:1 | a4:3 |"
                                          "c5:2 a4:1 | b4:3 | d#5:3", gain=.95),
        dob(keret="7...4.|6.3.4.", keret_t="..3...")], .64, .78),
    Part("Em Em F Em", [alap("remego", "e4", gain=.4), d("vonos_psz", "b4:2 c5:1 | b4:3 |"
                                                         "a4:1 c5:1 a4:1 | b4:3", gain=.9),
                        alap("bogo", "e2", gain=.7), jel("harang", 0, hang="e4", gain=.4)],
         .45, .42),
    Part(PT, [hajt("csello_spic", MARCH3, kozep="e2", gain=.8), hajt("csello_pizz", "X..5..",
                                                                    kozep="e2", gain=.6),
              pad(*PSTR, gain=.55), d("kurt", PRI_FRAG, gain=.8),
              dob(keret="7...3.|6.3...", keret_t="..3.3."), jel("ullo", 9, 21, gain=.12)],
         .56, .7),
    Part("Am Am Em Em F F B B", [
        hajt("csello_spic", "X.11X.X.1131", kozep="e2", gain=.8),
        hajt("hegedu_spic", "8.5.3.", kozep="e4", gain=.5), pad(*PFUL, gain=.7),
        d("hegeduk", "e5:3 | a5:2 e5:1 | g5:3 | e5:2 b4:1 | f5:3 | a5:2 f5:1 | f#5:3 | d#5:3",
          gain=.95, terc="bracsak"),
        dob(ostob="8...5.|7.....", keret="..4.4.", csorgod="..3..3"), jel("tanyer", 20, gain=.35)],
         .76, .9),
    Part(PT, [hajt("csello_spic", MARCH3, kozep="e2", gain=.8), pad(*PSTR, gain=.5),
              d("fagott", PRI_FRAG, gain=.9), dob(keret="6...3.|5.....")], .62, .5),
    Part(PT, [hajt("csello_pizz", "X...1.", kozep="e2"), alap("remego_cs", "e2", gain=.45),
              d("vonos_psz", PRI_FRAG, gain=.6, fel=12), jel("ullo", 3, 15, gain=.12)], .5, .4),
], 3.6, .46)

TEN_A = ("e4:1 b4:1 a4:.5 g4:.5 f#4:1 | e4:1.5 f4:.5 e4:2 | g4:1 a4:1 b4:1 c5:1 | b4:3 r:1 |"
         "c5:1 b4:.5 a4:.5 g4:1 a4:1 | b4:1 g4:1 e4:2 | f4:1 a4:1 g4:1 f4:1 | d#4:3 r:1")
TEN_B = ("e5:2 d5:1 c5:1 | b4:2 g4:2 | a4:1 c5:1 e5:1 c5:1 | d#5:3 r:1 |"
         "g5:1.5 f#5:.5 e5:1 b4:1 | c5:1.5 d5:.5 e5:2 | f5:1 e5:1 c5:1 a4:1 | b4:3 r:1")
TH = "Em F G Em Am Em F B"
TH2 = "C Em Am B Em C F B"
RUN = "X1511151X1511183"
TDR = dict(ostob="8...5...|7.5...5.", darb="....6...", darb_t="3.323.33", keret="..4...4.")
PIECES["prison_boss_a"] = Piece("Az árnyék pengéje", 146, 4, [
    Part("Em Em Em Em", [hajt("csello_spic", RUN, kozep="e2", gain=.8),
                         dob(darb="6...4...", darb_t="..3.3.33")], .55, .7),
    Part(TH, [hajt("csello_spic", RUN, kozep="e2", gain=.8), bas("bogo", gain=.7),
              d("citera", TEN_A, gain=1.0), d("bracsak", TEN_A, gain=.7), dob(**TDR)], .7),
    Part(TH, [hajt("csello_spic", RUN, kozep="e2", gain=.8), bas("bogo", gain=.8),
              hajt("bracsa_spic", "8.5.3.5.", kozep="e3", gain=.55),
              d("kurt", TEN_A, gain=1.0), d("citera", TEN_A, gain=.8, fel=12),
              pad(*PFUL, gain=.45), dob(**TDR, nagydob="7.......")], .78, .85),
    Part(TH2, [hajt("csello_spic", RUN, kozep="e2", gain=.8), pad(*PFUL, gain=.6),
               d("hegeduk", TEN_B, gain=1.05, terc="bracsak"), bas("bogo", gain=.8),
               dob(**TDR, nagydob="7.....5.")], .8, .9),
    Part("Em F Em F Am B", [hajt("csello_pizz", "X..1..1.", kozep="e2", gain=.8),
                            d("furulya", "b4:2 c5:1 b4:1 | a4:4 | b4:2 e5:1 b4:1 | c5:4 |"
                                         "e5:2 c5:2 | d#5:4", gain=1.1),
                            alap("remego", "e4", gain=.4), dob(darb="5.......", darb_t="....2.3."),
                            jel("tanyer", 20, gain=.4)], .52, .7),
    Part(TH, [hajt("csello_spic", RUN, kozep="e2", gain=.8), bas("tuba", gain=.7),
              hajt("hegedu_spic", "8.5.8.3.", kozep="e4", gain=.45),
              d("kurt", TEN_A, gain=1.0, terc="harsona"), pad(*PFUL, gain=.5),
              dob(**TDR, nagydob="8.....5.")], .84, .9),
    Part(TH2, [hajt("csello_spic", RUN, kozep="e2", gain=.8), pad(*PFUL, gain=.65),
               d("hegeduk", TEN_B, gain=1.05), d("kurt", TEN_B, gain=.8, fel=-12),
               bas("tuba", gain=.8), dob(**TDR, nagydob="8..4..6.", tam_a="......45")], .9, .96),
    Part(TH2, [hajt("csello_spic", RUN, kozep="e2", gain=.8), pad(*PFUL, gain=.7),
               hajt("bracsa_spic", "8.5.3.5.", kozep="e3", gain=.55),
               d("hegedu", TEN_B, gain=.95, fel=0), d("harsona", TEN_B, gain=.8, fel=-12),
               bas("tuba", gain=.8), dob(**TDR, nagydob="8..4..6."), jel("gong", 0, gain=.35)],
         .96, 1.0),
    Part(TH, [hajt("csello_spic", RUN, kozep="e2", gain=.8), bas("bogo", gain=.8),
              d("citera", TEN_A, gain=1.0), d("kurt", TEN_A, gain=.6), dob(**TDR)], .82, .7),
    Part("Em Em F B", [hajt("csello_spic", RUN, kozep="e2", gain=.8),
                       dob(ostob="7.......", darb_t="..3.3.33")], .68, .56),
], 2.2, .32, loud=.135)

# ----------------------------------------------------------------------
# Barlang: a-moll, hatnyolcad.  Okarina, hárfa, kézidob, a mélyben bőgő.
# ----------------------------------------------------------------------
CA = "Am Am G Am Am C D Am"
CB = "F G Am Am F C Em Am"
CAV_A = ("a4:3 e4:2 g4:1 | a4:4 b4:1 c5:1 | b4:3 g4:2 a4:1 | e4:5 r:1 |"
         "a4:2 b4:1 c5:2 a4:1 | g4:3 e4:3 | f#4:2 a4:1 d5:2 b4:1 | a4:5 r:1")
CAV_B = ("c5:3 a4:2 f4:1 | b4:3 g4:2 d4:1 | c5:2 b4:1 a4:3 | e4:5 r:1 |"
         "a4:3 c5:3 | g4:2 e4:1 c4:3 | b4:2 e5:1 b4:3 | a4:5 r:1")
CAV_LOW = ("a2:6 | e3:3 a2:3 | g2:6 | a2:6 | a2:3 c3:3 | e3:6 | d3:3 f#3:3 | e3:6")
SIX = ("0@0 2@1 3@2 4@3 3@4 2@5", "0@0 3@1 4@2 5@3 4@4 3@5", "0@0 2@2 4@3 5@4",
       "0@0 3@2 4@3")
SIXS = ("0@0 4@3", "0@0 3@2 5@3", "0@0 5@4", "0@0 4@2")
CSTR = (("csellok", "a2"), ("csellok", "e3"), ("bracsak", "a3"), ("bracsak", "e4"))
CFUL = (("bogo", "a1"), ("csellok", "e3"), ("bracsak", "a3"), ("hegeduk", "e4"), ("hegeduk", "c5"))
PIECES["caves_a"] = Piece("Kristályok éneke", 138, 6, [
    Part("Am Am G Am", [penget("harfa", *SIXS, kozep="a2"), alap("bogo", "a1", gain=.7),
                        jel("citera", 5, 14, gain=.4)], .4, .46),
    Part(CA, [penget("harfa", *SIXS, kozep="a2"), alap("bogo", "a1", gain=.6),
              d("okarina", CAV_A, gain=1.1, fel=0)], .5),
    Part(CA, [penget("harfa", *SIX, kozep="a2", gain=.85), pad(*CSTR, gain=.6),
              d("okarina", CAV_A, gain=1.05),
              dob(ostob="5.....3.....|4...........", gain=.7), jel("citera", 21, 45, gain=.4)],
         .54, .6),
    Part(CB, [penget("harfa", *SIX, kozep="a2", gain=.85), pad(*CFUL, gain=.75),
              d("okarina", CAV_B, gain=1.0, terc="furulya"),
              dob(ostob="6.....4.....", darb_t="....2.....2.", gain=.8)], .6, .72),
    Part("F Em Dm Em", [pad(*CSTR, gain=.8), penget("citera", *SIXS, kozep="a4", gain=.5),
                        d("csellok", "a3:3 c4:3 | b3:6 | a3:3 f3:3 | e3:6", gain=1.0)], .56, .44),
    Part(CA, [penget("koboz", *SIX, kozep="a3", gain=.8), alap("csellok", "a2 e3", gain=.55),
              d("basszusfurulya", CAV_A, gain=1.15, fel=-12), dob(keret_t="3.....2.....", gain=.6)],
         .47),
    Part(CA, [penget("koboz", *SIX, kozep="a3", gain=.8), penget("harfa", *SIXS, kozep="a2"),
              pad(*CSTR, gain=.65), d("oboa", CAV_A, gain=.9),
              dob(ostob="6.....4.....|5.....4...3.", keret_t="....2.....2.")], .56, .66),
    Part(CB, [penget("harfa", *SIX, kozep="a2"), pad(*CFUL, gain=.9),
              d("hegeduk", CAV_B, gain=1.0, terc="bracsak"), d("okarina", CAV_B, gain=.7, fel=0),
              dob(ostob="7.....5.....|6.....5...4.", darb_t="..2.3...2.3.")], .72, .82),
    Part(CB, [penget("harfa", *SIX, kozep="a2"), pad(*CFUL, gain=.75),
              d("kurt", CAV_B, gain=.7, fel=-12), dob(ostob="6.....4.....")], .72, .56),
    Part(CA, [penget("harfa", *SIX, kozep="a2", gain=.8), alap("bogo", "a1", gain=.6),
              d("okarina", CAV_A, gain=1.0), jel("citera", 21, 45, gain=.4)], .52, .46),
    Part(CA, [penget("harfa", *SIXS, kozep="a2"), d("csellok", CAV_LOW, gain=.7),
              jel("citera", 5, 17, 29, 41, gain=.4)], .46, .38),
], 5.6, .72)

CT = "Am Am Bb Bb Am Am F E"
CAV_FRAG = ("a3:3 e3:2 g3:1 | a3:6 | r:6 | bb3:3 f3:3 | a3:3 e3:2 g3:1 | a3:6 | c4:3 a3:3 |"
            "g#3:6")
SIXP = "X.1.1.X.1.31"
CDR = dict(ostob="7.....4.....", darb="......4.....", darb_t="..2.2...2.23")
PIECES["caves_tense_a"] = Piece("Léptek a sötétben", 206, 6, [
    Part("Am Am Am Am", [hajt("csello_pizz", "X.....1.....", kozep="a2"),
                         alap("bogo", "a1", gain=.7), dob(ostob="5...........")], .4, .5),
    Part(CT, [hajt("csello_spic", SIXP, kozep="a2", gain=.8), alap("remego", "e4", gain=.35),
              dob(ostob="6.....3.....", darb_t="..2.....2...")], .5),
    Part(CT, [hajt("csello_spic", SIXP, kozep="a2", gain=.8), pad(*CSTR, gain=.5),
              d("fagott", CAV_FRAG, gain=1.0), dob(**CDR, ero=.8)], .57, .63),
    Part("Dm Dm Am Am Bb Bb E E", [
        hajt("csello_spic", SIXP, kozep="a2", gain=.8), hajt("bracsa_spic", "1.5.8.5.3.5.",
                                                            kozep="a3", gain=.5),
        pad(*CFUL, gain=.6), d("hegeduk", "a4:3 f4:3 | d5:6 | c5:3 b4:3 | a4:6 | bb4:3 d5:3 |"
                                          "f5:6 | e5:3 d5:3 | g#4:6", gain=.95), dob(**CDR)],
         .66, .78),
    Part("Am Am Bb Am", [alap("remego", "a3", gain=.4), alap("bogo", "a1", gain=.8),
                         d("okarina", "a4:3 b4:1 c5:2 | e5:6 | d5:2 c5:1 bb4:3 | a4:6", gain=1.0),
                         dob(ostob="4...........")], .43, .43),
    Part(CT, [hajt("csello_spic", SIXP, kozep="a2", gain=.8), pad(*CSTR, gain=.55),
              hajt("csello_pizz", "X..5..8..5..", kozep="a2", gain=.55),
              d("kurt", CAV_FRAG, gain=.8), dob(**CDR)], .56, .7),
    Part("Dm Dm Am Am Bb Bb E E", [
        hajt("csello_spic", "X.11.1X.1131", kozep="a2", gain=.8),
        hajt("hegedu_spic", "8.5.3.8.5.3.", kozep="a4", gain=.45), pad(*CFUL, gain=.7),
        d("hegeduk", "d5:3 a4:3 | f5:6 | e5:3 c5:3 | a5:6 | f5:3 d5:3 | bb4:6 | b4:3 e5:3 |"
                     "g#5:6", gain=.95, terc="bracsak"),
        dob(nagydob="8.....5.....", keret="..4.4...4.4.", darb_t="2.232.2.232."),
        jel("tanyer", 42, gain=.35)], .76, .9),
    Part(CT, [hajt("csello_spic", SIXP, kozep="a2", gain=.8), pad(*CSTR, gain=.5),
              d("fagott", CAV_FRAG, gain=.9), dob(**CDR, ero=.85)], .62, .52),
    Part(CT, [hajt("csello_spic", SIXP, kozep="a2", gain=.75), alap("remego_cs", "a2", gain=.4),
              d("basszusfurulya", CAV_FRAG, gain=.9, fel=12), dob(ostob="6.....3.....")],
         .54, .48),
    Part("Am Am F E", [hajt("csello_pizz", "X.....1.....", kozep="a2"),
                       alap("bogo", "a1", gain=.7), dob(ostob="5...........")], .46, .4),
], 3.6, .46)

DMA = ("a3:2 a3:1 c4:2 a3:1 | e4:3 d4:2 c4:1 | bb3:2 bb3:1 d4:2 f4:1 | e4:5 r:1 |"
       "f4:3 e4:2 d4:1 | c4:3 a3:3 | b3:2 d4:1 c4:2 b3:1 | g#3:5 r:1")
DMB = ("e5:3 c5:2 a4:1 | f5:4 e5:1 d5:1 | c5:3 e5:2 c5:1 | b4:5 r:1 |"
       "a4:2 c5:1 e5:2 a5:1 | g5:3 f5:2 d5:1 | f5:2 e5:1 d5:2 c5:1 | b4:3 g#4:3")
DH = "Am C Bb Am Dm Am E E"
DH2 = "Am F Am E Am G Dm E"
GEAR = "X.1X.1X.1311"
MDR = dict(nagydob="8.....6.....", ullo="......5.....|......5...4.", tam_a="...4.....4.4",
           keret="..3.3...3.3.")
PIECES["caves_boss_a"] = Piece("A gép szíve", 264, 6, [
    Part("Am Am Am Am", [hajt("csello_spic", GEAR, kozep="a2"),
                         dob(nagydob="8...........", ullo="......5.....", gain=.8)], .6, .74),
    Part(DH, [hajt("csello_spic", GEAR, kozep="a2", gain=.8), bas("tuba", kozep="a1", gain=.8),
              d("harsona", DMA, gain=1.05), dob(**MDR, gain=.85)], .75),
    Part(DH, [hajt("csello_spic", GEAR, kozep="a2", gain=.8), bas("tuba", kozep="a1", gain=.8),
              hajt("harsona_st", "X.....X.....", kozep="a2", gain=.5),
              d("harsona", DMA, gain=1.0), d("kurt", DMA, gain=.8), pad(*CFUL, gain=.45),
              dob(**MDR, gain=.9)], .8, .87),
    Part(DH2, [hajt("csello_spic", "X.8.5.X.8.5.", kozep="a2", gain=.8), pad(*CFUL, gain=.6),
               hajt("bracsa_spic", "1.5.8.1.5.8.", kozep="a3", gain=.5),
               d("hegeduk", DMB, gain=1.05, terc="bracsak"), bas("bogo", kozep="a1", gain=.8),
               dob(**MDR, gain=.9)], .82, .92),
    Part("Am Bb Am Bb F E", [hajt("csello_pizz", "X.....1.....", kozep="a2"),
                             d("fagott", "a3:3 c4:3 | bb3:6 | a3:3 e4:3 | d4:6 | c4:3 a3:3 |"
                                         "g#3:6", gain=1.1),
                             alap("remego", "a3", gain=.45),
                             dob(ullo="......3.....|............", ostob="6..........."),
                             jel("tanyer", 30, gain=.4)], .52, .7),
    Part(DH, [hajt("csello_spic", GEAR, kozep="a2", gain=.8), bas("tuba", kozep="a1", gain=.85),
              hajt("harsona_st", "X.....X...X.", kozep="a2", gain=.5),
              d("kurt", DMA, gain=1.0, fel=12, terc="harsona"), pad(*CFUL, gain=.5),
              dob(**MDR)], .86, .92),
    Part(DH2, [hajt("csello_spic", "X.8.5.X.8.5.", kozep="a2", gain=.8), pad(*CFUL, gain=.7),
               hajt("hegedu_spic", "8.5.3.8.5.3.", kozep="a4", gain=.4),
               d("hegeduk", DMB, gain=1.05), d("harsona", DMB, gain=.85, fel=-12),
               bas("tuba", kozep="a1", gain=.85), dob(**MDR), jel("gong", 0, gain=.4)], .94, 1.0),
    Part(DH2, [hajt("csello_spic", "X.8.5.X.8.5.", kozep="a2", gain=.8), pad(*CFUL, gain=.7),
               hajt("bracsa_spic", "1.5.8.1.5.8.", kozep="a3", gain=.5),
               d("hegeduk", DMB, gain=1.0, terc="bracsak"), d("kurt", DMB, gain=.85, fel=-12),
               bas("tuba", kozep="a1", gain=.85), dob(**MDR)], .98, .9),
    Part(DH, [hajt("csello_spic", GEAR, kozep="a2", gain=.8), bas("tuba", kozep="a1", gain=.8),
              d("harsona", DMA, gain=1.0), dob(**MDR, gain=.85)], .84, .74),
    Part(DH2, [hajt("csello_spic", GEAR, kozep="a2", gain=.8), bas("bogo", kozep="a1", gain=.8),
               d("bracsak", DMB, gain=.9, fel=-12), dob(**MDR, gain=.75)], .74, .7),
    Part("Am Am F E", [hajt("csello_spic", GEAR, kozep="a2"),
                       dob(nagydob="8...........", ullo="......5.....", gain=.8)], .7, .62),
], 2.6, .36, loud=.135)

# ----------------------------------------------------------------------
# Törp város: g-moll, méltóságos négyes.  Kürtök, harsonák, hárfa, csellók.
# ----------------------------------------------------------------------
KA = "Gm Gm Eb Bb Cm Gm Eb D"
KB = "Bb F Gm Dm Eb Bb Cm D"
CIT_A = ("g4:1.5 d4:.5 g4:1 a4:1 | bb4:2 a4:1 g4:1 | eb4:1.5 g4:.5 bb4:2 | d5:1.5 c5:.5 bb4:2 |"
         "c5:1.5 bb4:.5 a4:1 g4:1 | d4:1 g4:1 bb4:1 a4:1 | g4:2 eb4:2 | f#4:3 r:1")
CIT_B = ("d5:2 f5:1 d5:1 | c5:1.5 a4:.5 f4:2 | bb4:1 c5:1 d5:1 g4:1 | a4:2 f4:2 |"
         "g4:1 bb4:1 eb5:2 | d5:1.5 c5:.5 bb4:2 | c5:1 d5:1 eb5:1 c5:1 | d5:3 r:1")
CIT_C = ("g3:2 bb3:1 a3:1 | g3:3 d3:1 | eb3:2 g3:2 | f3:4 | eb3:2 g3:2 | d3:4 | g3:2 bb3:2 |"
         "a3:4")
KSTR = (("csellok", "g2"), ("csellok", "d3"), ("bracsak", "bb3"), ("bracsak", "g4"))
KFUL = (("bogo", "g1"), ("csellok", "d3"), ("bracsak", "bb3"), ("hegeduk", "g4"), ("hegeduk", "d5"))
KBR = (("tuba", "g1"), ("harsona", "d3"), ("harsona", "g3"), ("kurt", "bb3"))
PIECES["city_a"] = Piece("Üres trónok csarnoka", 69, 4, [
    Part("Gm Gm Eb D", [penget("harfa", *SPARSE4, kozep="g2"), alap("csellok", "g2 d3", gain=.7)],
         .42, .5),
    Part(KA, [penget("harfa", *SPARSE4, kozep="g2"), pad(*KSTR, gain=.65),
              d("kurt", CIT_A, gain=.95, fel=-12)], .5),
    Part(KA, [penget("harfa", *LUTE4, kozep="g2", gain=.8), pad(*KSTR, gain=.7),
              d("oboa", CIT_A, gain=.95), d("csellok", CIT_C, gain=.7),
              dob(nagydob="4.......|........", gain=.7)], .55, .62),
    Part(KB, [penget("harfa", *LUTE4, kozep="g2", gain=.8), pad(*KFUL, gain=.85),
              d("hegeduk", CIT_B, gain=1.0, terc="bracsak"),
              dob(nagydob="5.......|4.......", keret="....3...")], .64, .76),
    Part("Gm F Eb D", [pad(*KBR, gain=.75), d("kurt", "bb3:3 a3:1 | a3:3 f3:1 | g3:3 eb3:1 |"
                                                    "f#3:4", gain=.8)], .58, .48),
    Part(KA, [penget("lant", *LUTE4, kozep="g3", gain=.9), alap("csellok", "g2 d3", gain=.55),
              d("furulya", CIT_A, gain=1.05)], .46),
    Part(KA, [penget("lant", *LUTE4, kozep="g3", gain=.85), pad(*KSTR, gain=.7),
              d("hegedu", CIT_A, gain=1.0), d("fagott", CIT_C, gain=.7),
              dob(keret="5...|..3.", gain=.8)], .56, .66),
    Part(KB, [penget("harfa", *LUTE4, kozep="g2"), pad(*KFUL, gain=.9), pad(*KBR, gain=.45),
              d("hegeduk", CIT_B, gain=1.0), d("kurt", CIT_B, gain=.8, fel=-12),
              dob(nagydob="7.......|6.....3.", keret="....4...|..3.4...")], .76, .9),
    Part(KA, [penget("harfa", *LUTE4, kozep="g2", gain=.85), pad(*KSTR, gain=.75),
              d("kurt", CIT_A, gain=.9, fel=-12, terc="harsona"), dob(nagydob="5.......|........")],
         .7, .54),
    Part(KA, [penget("harfa", *SPARSE4, kozep="g2"), alap("csellok", "g2 d3", gain=.6),
              d("oboa", CIT_A, gain=.85)], .5, .44),
    Part("Gm Gm Eb D", [penget("harfa", *SPARSE4, kozep="g2"), alap("csellok", "g2 d3", gain=.65),
                        jel("harang", 0, hang="g4", gain=.3)], .45, .4),
], 4.8, .64)

KT = "Gm Gm Ab Ab Gm Gm Eb D"
CIT_FRAG = ("g3:1.5 d3:.5 g3:2 | bb3:4 | r:4 | ab3:1 c4:1 ab3:2 | g3:1.5 d3:.5 g3:2 | bb3:4 |"
            "g3:2 eb3:2 | f#3:4")
KPUL = "X.1.11.1X.1.1.31"
PIECES["city_tense_a"] = Piece("Gépek a falban", 104, 4, [
    Part("Gm Gm Gm Gm", [hajt("csello_pizz", "X...1...", kozep="g2"),
                         alap("remego_cs", "g2", gain=.5), dob(nagydob="5.......|........")],
         .42, .5),
    Part(KT, [hajt("csello_spic", KPUL, kozep="g2", gain=.8), alap("remego", "d4", gain=.35),
              dob(nagydob="6.......", keret_t="..3...3.")], .52),
    Part(KT, [hajt("csello_spic", KPUL, kozep="g2", gain=.8), pad(*KSTR, gain=.5),
              d("kurt", CIT_FRAG, gain=.85), dob(nagydob="6.....3.", keret_t="..3.2.3.")],
         .57, .64),
    Part("Cm Cm Gm Gm Ab Ab D D", [
        hajt("csello_spic", KPUL, kozep="g2", gain=.8), hajt("bracsa_spic", "1.8.5.8.",
                                                            kozep="g3", gain=.5),
        pad(*KFUL, gain=.6), d("hegeduk", "eb5:3 d5:1 | c5:4 | bb4:3 a4:1 | g4:4 | ab4:2 c5:2 |"
                                          "eb5:4 | d5:2 c5:2 | f#4:4", gain=.95),
        dob(nagydob="7.....4.", keret="..4...4.", ullo="....3...", gain=.9)], .66, .78),
    Part("Gm Gm Ab Gm", [alap("remego", "g4", gain=.38), alap("bogo", "g1", gain=.75),
                         d("oboa", "d5:2 bb4:1 g4:1 | a4:4 | ab4:2 c5:2 | bb4:4", gain=.95),
                         dob(nagydob="4.......")], .44, .44),
    Part(KT, [hajt("csello_spic", KPUL, kozep="g2", gain=.8), hajt("csello_pizz", "X..5..8.",
                                                                  kozep="g2", gain=.55),
              pad(*KSTR, gain=.55), d("harsona", CIT_FRAG, gain=.8),
              dob(nagydob="7.....4.", keret_t="..3.3.3.")], .57, .72),
    Part("Cm Cm Gm Gm Ab Ab D D", [
        hajt("csello_spic", "X.11X.1.X.11X.31", kozep="g2", gain=.8),
        hajt("hegedu_spic", "8.5.3.5.", kozep="g4", gain=.45), pad(*KFUL, gain=.7),
        d("hegeduk", "g5:3 eb5:1 | c5:4 | d5:2 g5:2 | bb5:4 | ab5:3 g5:1 | eb5:4 | f#5:2 d5:2 |"
                     "a5:4", gain=.95, terc="bracsak"),
        dob(ostob="8.....5.", nagydob="7.......", keret="..4.5..4", ullo="....3..."),
        jel("tanyer", 28, gain=.35)], .78, .92),
    Part(KT, [hajt("csello_spic", KPUL, kozep="g2", gain=.8), pad(*KSTR, gain=.5),
              d("kurt", CIT_FRAG, gain=.8), dob(nagydob="6.....3.", keret_t="..3...3.")], .64, .54),
    Part(KT, [hajt("csello_spic", KPUL, kozep="g2", gain=.75), alap("remego_cs", "g2", gain=.4),
              d("fagott", CIT_FRAG, gain=.9), dob(nagydob="6.......")], .55, .48),
    Part("Gm Gm Eb D", [hajt("csello_pizz", "X...1...", kozep="g2"),
                        alap("remego_cs", "g2", gain=.45), dob(nagydob="5.......|........")],
         .46, .42),
], 3.2, .44)

KING_A = ("g3:1.5 g3:.5 bb3:1 d4:1 | c4:1.5 bb3:.5 a3:2 | bb3:1 c4:1 d4:1 f4:1 | eb4:3 r:1 |"
          "d4:1.5 c4:.5 bb3:1 a3:1 | g3:1 bb3:1 d4:2 | c4:1 eb4:1 d4:1 c4:1 | d4:3 r:1")
KING_B = ("g5:2 d5:1 bb4:1 | c5:1.5 d5:.5 eb5:2 | f5:2 c5:1 a4:1 | bb4:3 r:1 |"
          "eb5:1.5 d5:.5 c5:1 g5:1 | f5:1 d5:1 bb4:2 | c5:1 d5:1 eb5:1 g5:1 | f#5:3 r:1")
KH = "Gm F Bb Eb Gm Gm Cm D"
KH2 = "Gm Cm F Bb Cm Bb Cm D"
THRONE = "X.11X.11X.115.31"
KDR = dict(nagydob="9.....6.|8..5..6.", tam_a="....6...|....6.45", tam_f="..4...4.|..4.4.4.")
PIECES["city_boss_a"] = Piece("A Törp Király utolsó udvara", 112, 4, [
    Part("Gm Gm Gm Gm", [hajt("csello_spic", THRONE, kozep="g2"),
                         dob(nagydob="8.......|7.....5.", tam_a="....5...", gain=.85),
                         jel("gong", 0, gain=.35)], .6, .75),
    Part(KH, [hajt("csello_spic", THRONE, kozep="g2", gain=.8), pad(*KBR, gain=.5),
              d("harsona", KING_A, gain=1.05), dob(**KDR, gain=.85)], .76),
    Part(KH, [hajt("csello_spic", THRONE, kozep="g2", gain=.8), pad(*KBR, gain=.5),
              hajt("bracsa_spic", "8.5.3.5.", kozep="g3", gain=.5), pad(*KFUL, gain=.45),
              d("harsona", KING_A, gain=1.0), d("kurt", KING_A, gain=.9, fel=12),
              dob(**KDR, gain=.9)], .82, .88),
    Part(KH2, [hajt("csello_spic", "X.8.5.8.X.8.5.31", kozep="g2", gain=.8), pad(*KFUL, gain=.65),
               d("hegeduk", KING_B, gain=1.05, terc="bracsak"), bas("tuba", kozep="g1", gain=.8),
               dob(**KDR, gain=.9)], .84, .94),
    Part("Eb Eb Cm Cm D D", [penget("harfa", *LUTE4, kozep="g2", gain=.9), alap("bogo", "g1",
                                                                               gain=.5),
                             d("hegedu", "g4:2 bb4:1 eb5:1 | d5:4 | c5:2 eb5:1 g5:1 | eb5:4 |"
                                         "d5:2 c5:1 a4:1 | f#4:4", gain=1.05),
                             pad(*KSTR, gain=.6), dob(nagydob="5.......|........"),
                             jel("tanyer", 20, gain=.45)], .55, .72),
    Part(KH, [hajt("csello_spic", THRONE, kozep="g2", gain=.8), pad(*KBR, gain=.55),
              hajt("harsona_st", "X.....X.", kozep="g3", gain=.45), pad(*KFUL, gain=.5),
              d("kurt", KING_A, gain=1.05, fel=12, terc="harsona"), dob(**KDR)], .88, .94),
    Part(KH2, [hajt("csello_spic", "X.8.5.8.X.8.5.31", kozep="g2", gain=.8), pad(*KFUL, gain=.75),
               hajt("hegedu_spic", "8.5.3.5.", kozep="g4", gain=.4), pad(*KBR, gain=.5),
               d("hegeduk", KING_B, gain=1.05), d("kurt", KING_B, gain=.9, fel=-12),
               dob(**KDR), jel("gong", 0, gain=.4)], .95, 1.0),
    Part(KH, [hajt("csello_spic", THRONE, kozep="g2", gain=.8), pad(*KBR, gain=.6),
              pad(*KFUL, gain=.55), d("harsona", KING_A, gain=1.05),
              d("hegeduk", KING_A, gain=.8, fel=24), dob(**KDR)], 1.0, .88),
    Part(KH2, [hajt("csello_spic", THRONE, kozep="g2", gain=.8), pad(*KSTR, gain=.55),
               d("bracsak", KING_B, gain=.95, fel=-12), bas("tuba", kozep="g1", gain=.7),
               dob(**KDR, gain=.75)], .8, .72),
    Part(KH, [hajt("csello_spic", THRONE, kozep="g2", gain=.8), pad(*KBR, gain=.45),
              d("harsona", KING_A, gain=.95), dob(**KDR, gain=.8)], .76, .72),
    Part("Gm Gm Eb D", [hajt("csello_spic", THRONE, kozep="g2"),
                        dob(nagydob="8.......|7.....5.", tam_a="....5...", gain=.85)], .72, .62),
], 2.8, .40, loud=.135)

# ----------------------------------------------------------------------
# Démoni csarnok: c-moll leszállított második fokkal.  Orgona, oboa, tremoló, gong.
# ----------------------------------------------------------------------
HA = "Cm Cm Db Cm Fm Cm G Cm"
HB = "Ab Eb Fm G Ab Db G Cm"
HAL_A = ("c5:2 db5:1 b4:1 | c5:3 g4:1 | ab4:2 f4:1 db5:1 | c5:4 |"
         "f5:1.5 eb5:.5 db5:1 c5:1 | eb5:2 c5:2 | b4:1.5 d5:.5 ab4:1 g4:1 | c5:3 r:1")
HAL_B = ("eb5:1.5 c5:.5 ab4:2 | g4:1 bb4:1 eb5:2 | f5:1 ab5:1 g5:1 f5:1 | d5:3 b4:1 |"
         "c5:1 eb5:1 ab5:2 | f5:1.5 eb5:.5 db5:2 | d5:1 b4:1 g4:1 b4:1 | c5:3 r:1")
HAL_C = ("c3:4 | eb3:3 c3:1 | db3:2 f3:2 | eb3:4 | f3:2 ab3:2 | g3:4 | b2:2 d3:2 | c3:4")
HORG = (("orgona", "c2"), ("orgona", "g2"), ("orgona", "eb3"), ("orgona", "c4"))
HSTR = (("csellok", "c2"), ("csellok", "g2"), ("bracsak", "eb3"), ("bracsak", "c4"))
HFUL = (("bogo", "c2"), ("csellok", "g2"), ("bracsak", "eb3"), ("hegeduk", "c4"), ("hegeduk", "g4"))
HBR = (("tuba", "c2"), ("harsona", "g2"), ("harsona", "c3"), ("kurt", "eb3"))
PIECES["halls_a"] = Piece("Hamu hull a trónra", 58, 4, [
    Part("Cm Cm Db Cm", [alap("bogo", "c2", gain=.8), alap("remego", "g3", gain=.3),
                         jel("gong", 0, gain=.28), jel("harang", 4, 12, hang="c4", gain=.35)],
         .42, .48),
    Part(HA, [pad(*HORG, gain=.5), alap("bogo", "c2", gain=.55), d("oboa", HAL_A, gain=1.0)], .5),
    Part(HA, [pad(*HSTR, gain=.75), penget("harfa", *SPARSE4, kozep="c2", gain=.8),
              d("oboa", HAL_A, gain=.95), d("csellok", HAL_C, gain=.75),
              jel("harang", 0, 16, hang="c4", gain=.32)], .55, .63),
    Part(HB, [pad(*HFUL, gain=.9), penget("harfa", *LUTE4, kozep="c2", gain=.7),
              d("hegeduk", HAL_B, gain=1.0, terc="bracsak"),
              dob(nagydob="5.......|........", gain=.8)], .64, .78),
    Part("Cm Db Cm Db", [alap("remego", "c4", gain=.38), alap("bogo", "c2", gain=.7),
                         d("vonos_psz", "g4:2 ab4:1 g4:1 | f4:4 | g4:1 c5:1 b4:1 c5:1 | db5:4",
                           gain=.95), jel("gong", 8, gain=.25)], .5, .46),
    Part(HA, [penget("lant", *SPARSE4, kozep="c3", gain=.9), pad(*HORG, gain=.4),
              d("basszusfurulya", HAL_A, gain=1.1, fel=-12)], .47),
    Part(HA, [penget("harfa", *LUTE4, kozep="c2", gain=.75), pad(*HSTR, gain=.8),
              d("hegedu", HAL_A, gain=1.05), d("fagott", HAL_C, gain=.75),
              dob(ostob="5.......|....3...", gain=.8)], .57, .68),
    Part(HB, [pad(*HFUL, gain=.95), pad(*HBR, gain=.45), penget("harfa", *LUTE4, kozep="c2",
                                                                gain=.7),
              d("hegeduk", HAL_B, gain=1.0), d("kurt", HAL_B, gain=.8, fel=-12),
              dob(nagydob="7.......|6.....4."), jel("gong", 0, gain=.3)], .78, .92),
    Part(HA, [pad(*HORG, gain=.5), pad(*HSTR, gain=.6), d("oboa", HAL_A, gain=.95),
              jel("harang", 0, 16, hang="c4", gain=.32)], .64, .5),
    Part("Cm Cm Db Cm Cm Db", [alap("bogo", "c2", gain=.75), alap("remego", "g3", gain=.28),
                               d("csellok", "c3:4 | eb3:4 | db3:2 f3:2 | c3:4 | g3:4 | ab3:4",
                                 gain=.7)], .48, .4),
], 6.0, .74)

HT = "Cm Cm Db Db Cm Cm Ab G"
HAL_FRAG = ("c4:2 db4:1 b3:1 | c4:4 | r:4 | ab3:1 db4:1 ab3:2 | c4:2 db4:1 b3:1 | c4:4 |"
            "eb4:2 c4:2 | b3:4")
HPUL = "X.12.1X.1.12X.3."
PIECES["halls_tense_a"] = Piece("A falak suttognak", 94, 4, [
    Part("Cm Cm Db Cm", [hajt("csello_pizz", "X.....2.", kozep="c2"),
                         alap("remego_cs", "c2", gain=.5), dob(ostob="5.......|......3."),
                         jel("gong", 0, gain=.25)], .42, .5),
    Part(HT, [hajt("csello_spic", HPUL, kozep="c2", gain=.8), alap("remego", "g3", gain=.38),
              dob(ostob="6.....3.", keret_t="....3...")], .52),
    Part(HT, [hajt("csello_spic", HPUL, kozep="c2", gain=.8), pad(*HSTR, gain=.5),
              d("fagott", HAL_FRAG, gain=1.0), dob(ostob="7.....3.", keret_t="..2.3.2.")],
         .57, .64),
    Part("Fm Fm Cm Cm Db Db G G", [
        hajt("csello_spic", HPUL, kozep="c2", gain=.8), hajt("bracsa_spic", "1.8.5.8.",
                                                            kozep="c3", gain=.5),
        pad(*HFUL, gain=.6), d("hegeduk", "ab4:3 g4:1 | f4:4 | g4:3 eb5:1 | c5:4 | f5:3 db5:1 |"
                                          "ab4:4 | b4:2 d5:2 | g5:4", gain=.95),
        dob(ostob="7..3..5.", keret="..3...4.", darb_t="2...2.2.")], .66, .8),
    Part("Cm Db Cm Db", [alap("remego", "c4 g4", gain=.35), alap("bogo", "c2", gain=.8),
                         d("oboa", "c5:2 db5:1 b4:1 | c5:4 | eb5:1 db5:1 c5:2 | ab4:4", gain=.95),
                         jel("harang", 0, 8, hang="c4", gain=.35), dob(ostob="4.......")],
         .45, .45),
    Part(HT, [hajt("csello_spic", HPUL, kozep="c2", gain=.8), hajt("csello_pizz", "X..5..8.",
                                                                  kozep="c2", gain=.55),
              pad(*HSTR, gain=.55), d("kurt", HAL_FRAG, gain=.85, fel=-12),
              dob(ostob="7..3..4.", keret_t="..3.3.3.")], .58, .74),
    Part("Fm Fm Cm Cm Db Db G G", [
        hajt("csello_spic", "X.11X.12X.11X.31", kozep="c2", gain=.8),
        hajt("hegedu_spic", "8.5.3.5.", kozep="c4", gain=.45), pad(*HFUL, gain=.7),
        d("hegeduk", "c5:3 ab4:1 | f5:4 | eb5:2 g5:2 | c6:4 | ab5:3 f5:1 | db5:4 | d5:2 g5:2 |"
                     "b5:4", gain=.95, terc="bracsak"),
        dob(nagydob="8.....5.", keret="..4.5..4", darb_t="2.323.32"), jel("tanyer", 28, gain=.35)],
         .78, .94),
    Part(HT, [hajt("csello_spic", HPUL, kozep="c2", gain=.8), pad(*HSTR, gain=.5),
              d("fagott", HAL_FRAG, gain=.95), dob(ostob="6.....3.", keret_t="....3...")], .62, .52),
    Part("Cm Cm Ab G", [hajt("csello_pizz", "X.....2.", kozep="c2"),
                        alap("remego_cs", "c2", gain=.45), dob(ostob="5.......|......3.")],
         .47, .42),
], 4.0, .50)

YOG_A = ("c3:2 db3:1 c3:1 | g3:2 f3:1 eb3:1 | db3:1 f3:1 ab3:1 g3:1 | c3:3 r:1 |"
         "ab3:1.5 g3:.5 f3:1 ab3:1 | g3:1 eb3:1 c3:2 | d3:1 f3:1 ab3:1 f3:1 | b2:3 r:1")
YOG_B = ("c5:1.5 eb5:.5 g5:2 | ab5:1.5 g5:.5 f5:2 | db5:1 f5:1 ab5:1 f5:1 | eb5:3 r:1 |"
         "f5:1 ab5:1 c6:1 ab5:1 | g5:2 eb5:1 c5:1 | d5:1.5 eb5:.5 f5:1 ab5:1 | g5:3 b4:1")
YH = "Cm Cm Db Cm Fm Cm G G"
YH2 = "Cm Fm Db Cm Fm Cm Db,G G"
ABYSS = "X.1.12X.1.1.X.21"
YDR = dict(nagydob="9.......|8.....6.", ostob="....7...|..5.6.5.", tam_a="..4...4.|....5.55")
PIECES["halls_boss_a"] = Piece("Ezer szem az örvényben", 104, 4, [
    Part("Cm Cm Db Cm", [hajt("csello_spic", ABYSS, kozep="c2"), pad(*HORG, gain=.4),
                         dob(nagydob="8.......|........", ostob="....5...", gain=.9),
                         jel("gong", 0, gain=.42)], .6, .74),
    Part(YH, [hajt("csello_spic", ABYSS, kozep="c2", gain=.8), pad(*HBR, gain=.55),
              d("harsona", YOG_A, gain=1.05), dob(**YDR, gain=.85)], .76),
    Part(YH, [hajt("csello_spic", ABYSS, kozep="c2", gain=.8), pad(*HBR, gain=.5),
              pad(*HFUL, gain=.5), hajt("bracsa_spic", "8.5.3.2.", kozep="c3", gain=.5),
              d("harsona", YOG_A, gain=1.0), d("kurt", YOG_A, gain=.95, fel=12),
              dob(**YDR, gain=.9)], .82, .9),
    Part(YH2, [hajt("csello_spic", "X.8.5.8.X.8.5.21", kozep="c2", gain=.8), pad(*HFUL, gain=.7),
               d("hegeduk", YOG_B, gain=1.05, terc="bracsak"), bas("tuba", kozep="c2", gain=.8),
               pad(*HORG, gain=.35), dob(**YDR, gain=.9)], .86, .95),
    Part("Cm Db Cm Db Ab G", [pad(*HORG, gain=.6), alap("remego", "c4", gain=.45),
                              d("oboa", "c5:2 db5:1 b4:1 | c5:4 | g5:2 eb5:1 c5:1 | db5:4 |"
                                        "eb5:2 c5:2 | b4:4", gain=1.05),
                              dob(ostob="6.......|........"), jel("gong", 0, gain=.3),
                              jel("tanyer", 20, gain=.45)], .55, .72),
    Part(YH, [hajt("csello_spic", ABYSS, kozep="c2", gain=.8), pad(*HBR, gain=.55),
              hajt("harsona_st", "X.....X.", kozep="c3", gain=.45), pad(*HFUL, gain=.55),
              d("kurt", YOG_A, gain=1.05, fel=12, terc="harsona"), dob(**YDR)], .88, .95),
    Part(YH2, [hajt("csello_spic", "X.8.5.8.X.8.5.21", kozep="c2", gain=.8), pad(*HFUL, gain=.8),
               hajt("hegedu_spic", "8.5.3.5.", kozep="c4", gain=.4), pad(*HBR, gain=.5),
               d("hegeduk", YOG_B, gain=1.05), d("kurt", YOG_B, gain=.95, fel=-12),
               pad(*HORG, gain=.4), dob(**YDR), jel("gong", 0, gain=.42)], .96, 1.0),
    Part(YH, [hajt("csello_spic", ABYSS, kozep="c2", gain=.8), pad(*HBR, gain=.6),
              pad(*HFUL, gain=.6), d("harsona", YOG_A, gain=1.05),
              d("hegeduk", YOG_A, gain=.8, fel=24), dob(**YDR)], 1.0, .86),
    Part(YH2, [hajt("csello_spic", ABYSS, kozep="c2", gain=.8), pad(*HSTR, gain=.6),
               d("bracsak", YOG_B, gain=.95, fel=-12), bas("tuba", kozep="c2", gain=.7),
               dob(**YDR, gain=.78)], .8, .72),
    Part(YH, [hajt("csello_spic", ABYSS, kozep="c2", gain=.8), pad(*HBR, gain=.5),
              d("harsona", YOG_A, gain=.95), dob(**YDR, gain=.8)], .76, .7),
    Part("Cm Cm Db G", [hajt("csello_spic", ABYSS, kozep="c2"), pad(*HORG, gain=.4),
                        dob(nagydob="8.......|........", ostob="....5...", gain=.9)], .7, .6),
], 3.4, .46, loud=.135)


def _lengthen(name: str, first: int, last: int, up: int) -> None:
    """Insert the parts ``first..last`` again, ``up`` semitones higher."""
    form = PIECES[name].form
    form[last + 1:last + 1] = again(form[first:last + 1], up)


# The second round of the fast pieces climbs to a new key before it falls back.
_lengthen("sewers_tense_a", 1, 4, 3)
_lengthen("prison_tense_a", 1, 6, 2)
_lengthen("caves_tense_a", 1, 6, 3)
_lengthen("city_tense_a", 2, 4, -2)
_lengthen("halls_tense_a", 2, 4, 2)
_lengthen("sewers_boss_a", 1, 6, 3)
_lengthen("prison_boss_a", 1, 7, 2)
_lengthen("caves_boss_a", 1, 7, 3)
_lengthen("city_boss_a", 1, 3, 2)
_lengthen("halls_boss_a", 1, 3, 1)
# The calm pieces take a second walk through their first themes.
_lengthen("caves_a", 2, 3, -2)
_lengthen("prison_a", 1, 3, 5)

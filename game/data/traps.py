"""The 31 traps: which region uses them, what they do and how they look.

The region tables, the hiding rules and the numbers follow the original game
(``*Level.trapClasses`` / ``trapChances`` and the ``*Trap`` classes).  One of
its turns is one second here, and because a hero has about one and a half
times as many hit points, every damage number is multiplied by
:data:`LIFE_SCALE`, so a trap takes the same share of a life.

A trap has no saving throw: what stands on it is hit, armour takes its part
off the blow, and whoever sees it in time can walk around it.
"""

from __future__ import annotations

from dataclasses import dataclass

Color = tuple[int, int, int]
LIFE_SCALE = 1.5


def _hex(value: str) -> Color:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


# ---------------------------------------------------------------------------
# Regions
# ---------------------------------------------------------------------------
#: Relative chances per region.  The very first floor only has worn darts.
REGION_TRAPS: dict[str, dict[str, int]] = {
    "sewers": {"chilling": 4, "shocking": 4, "toxic_gas": 4, "worn_dart": 4,
               "alarm": 2, "ooze": 2,
               "confusion_gas": 1, "flock": 1, "summoning": 1, "teleportation": 1,
               "gateway": 1},
    "prison": {"chilling": 4, "shocking": 4, "toxic_gas": 4, "burning": 4,
               "poison_dart": 4,
               "alarm": 2, "ooze": 2, "gripping": 2,
               "confusion_gas": 1, "flock": 1, "summoning": 1, "teleportation": 1,
               "gateway": 1, "geyser": 1},
    "caves": {"burning": 4, "poison_dart": 4, "frost": 4, "storm": 4,
              "corrosive_gas": 4,
              "gripping": 2, "rockfall": 2, "guardian": 2,
              "confusion_gas": 1, "summoning": 1, "warping": 1, "pitfall": 1,
              "gateway": 1, "geyser": 1},
    "dwarven": {"frost": 4, "storm": 4, "corrosive_gas": 4, "blazing": 4,
                "disintegration": 4,
                "rockfall": 2, "flashing": 2, "guardian": 2, "weakening": 2,
                "disarming": 1, "summoning": 1, "warping": 1, "cursing": 1,
                "pitfall": 1, "distortion": 1, "gateway": 1, "geyser": 1},
    "hell": {"frost": 4, "storm": 4, "corrosive_gas": 4, "blazing": 4,
             "disintegration": 4,
             "rockfall": 2, "flashing": 2, "guardian": 2, "weakening": 2,
             "disarming": 1, "summoning": 1, "warping": 1, "cursing": 1,
             "grim": 1, "pitfall": 1, "distortion": 1, "gateway": 1, "geyser": 1},
}
FIRST_FLOOR = {"worn_dart": 1}
REGION_ORDER = ("sewers", "prison", "caves", "dwarven", "hell")
#: Set by hand in minefields and trap rooms, never by the tables.
SPECIAL_ONLY = {"explosive": 2}

#: What the frame of a trap is made of: (stone or metal, how much of it).
REGION_FRAMES: dict[str, tuple[Color, float]] = {
    "sewers": ((74, 92, 66), 0.45),         # mossy stone
    "prison": ((122, 74, 48), 0.45),        # rusty iron
    "caves": ((128, 98, 62), 0.50),         # raw timber and rock
    "dwarven": ((172, 138, 66), 0.50),      # polished brass
    "hell": ((112, 34, 38), 0.55),          # scorched, blood-red stone
}

#: The one kind of trap that covers a whole trap room, by region.
ROOM_TRAPS: dict[str, tuple[str, ...]] = {
    "sewers": ("gripping", "teleportation", "flock"),
    "prison": ("poison_dart", "gripping", "explosive"),
    "caves": ("poison_dart", "flashing", "explosive"),
    "dwarven": ("warping", "flashing", "disintegration"),
    "hell": ("grim",),
}


def region_of(floor: int) -> str:
    return REGION_ORDER[max(0, min(4, (int(floor) - 1) // 5))]


@dataclass(frozen=True)
class TrapType:
    key: str
    name: str
    #: ``False``: always in plain sight, however careless the hero is.
    hidden: bool
    #: Placed in open rooms only, never where a corridor squeezes the hero.
    open_ground: bool
    #: Springs back and waits for the next victim.
    rearms: bool
    frame: Color
    palette: tuple[Color, ...]
    description: str = ""

    @property
    def effect(self) -> str:
        return self.key

    @property
    def color(self) -> Color:
        """Burst / UI colour: the brightest emblem colour."""
        return self.palette[0] if self.palette else self.frame

    @property
    def regions(self) -> tuple[str, ...]:
        return tuple(zone for zone in REGION_ORDER if self.key in REGION_TRAPS[zone])

    @property
    def min_depth(self) -> int:
        """First floor it can lie on."""
        if self.key in FIRST_FLOOR:
            return 1
        if self.regions:
            return max(2, 5 * REGION_ORDER.index(self.regions[0]) + 1)
        return SPECIAL_ONLY[self.key]

    def weight_at(self, floor: int) -> float:
        """Relative spawn weight on ``floor``."""
        table = FIRST_FLOOR if int(floor) <= 1 else REGION_TRAPS[region_of(floor)]
        return float(table.get(self.key, 0))


# Order of the item viewer and of the per-trap model rotation.
TRAP_ORDER: tuple[str, ...] = (
    "burning", "blazing", "chilling", "frost", "shocking", "storm",
    "confusion_gas", "toxic_gas", "corrosive_gas",
    "flock", "alarm", "guardian", "summoning", "distortion",
    "disarming", "teleportation", "warping",
    "gripping", "flashing", "gateway",
    "worn_dart", "poison_dart", "disintegration", "grim",
    "explosive", "geyser", "ooze", "pitfall", "rockfall",
    "cursing", "weakening",
)

SIGHT = {"worn_dart", "poison_dart", "disintegration", "rockfall", "grim"}
OPEN_GROUND = SIGHT | {"gripping", "flashing", "gateway"}
REARMS = {"gripping", "flashing", "gateway"}


def _trap(key: str, name: str, frame: str, palette: tuple[str, ...],
          description: str) -> TrapType:
    return TrapType(key, name, key not in SIGHT, key in OPEN_GROUND, key in REARMS,
                    _hex(frame), tuple(_hex(value) for value in palette), description)


_TRAPS: tuple[TrapType, ...] = (
    _trap("burning", "Égő csapda", "#2E2A29", ("#FF6A00", "#D92B1E"),
          "Lángba borítja a szomszédos csempéket. A víz eloltja a tüzet."),
    _trap("blazing", "Lángoló csapda", "#231F20", ("#FFC83D", "#FF5E00", "#C81D11"),
          "Két csempén belül mindent elborít a tűz, és hosszan ég."),
    _trap("chilling", "Hűtő csapda", "#36454F", ("#8CE8FF", "#38BDF8"),
          "Dermesztő pára lepi el a szomszédos csempéket. Lassít, és aki benne "
          "marad, megfagy."),
    _trap("frost", "Fagycsapda", "#243447", ("#1D8FE1", "#EAF8FF"),
          "Két csempén belül fagyos köd terjed. Lassít, majd jégbe zár."),
    _trap("shocking", "Villámcsapda", "#3B4252", ("#38B6FF", "#FFE600"),
          "Szikrázó mező a szomszédos csempéken: megbénít és sebez. A vízben "
          "továbbterjed."),
    _trap("storm", "Viharcsapda", "#1F2937", ("#2563EB", "#22D3EE", "#FEF08A"),
          "Villámló mező két csempén belül: hosszan bénít és sebez."),
    _trap("confusion_gas", "Bénító gáz csapda", "#38331F", ("#F2D048", "#FFF0A0"),
          "Bénító gáz tölti meg a termet. Aki belélegzi, három másodpercig "
          "mozdulni sem tud; utána jut egy kis ideje kijutni."),
    _trap("toxic_gas", "Mérgező gáz csapda", "#263028", ("#39B54A", "#7ED957"),
          "Terjedő mérges gáz: másodpercenként sebez mindenkit, aki benne áll."),
    _trap("corrosive_gas", "Maró gáz csapda", "#2B3022",
          ("#A3E635", "#84CC16", "#FACC15"),
          "Maró gáz: minél tovább maradsz benne, annál nagyobbat sebez."),
    _trap("flock", "Nyájcsapda", "#4A443F", ("#F3EFE6", "#C4B59B", "#E6D7C3"),
          "Bárányok teremnek körülötted. Nem bántanak, de hat másodpercig "
          "elállják az utat."),
    _trap("alarm", "Riasztócsapda", "#3D2B24", ("#E11D48", "#F97316", "#C26D3A"),
          "A harangszó a szint minden szörnyét rád uszítja."),
    _trap("guardian", "Őrcsapda", "#27272A", ("#BE185D", "#EAB308", "#3F3F46"),
          "Riadót fúj, és kőőrök indulnak érted. Mélyebben több."),
    _trap("summoning", "Idézőcsapda", "#231F36", ("#6D28D9", "#4338CA"),
          "Egy–három szörnyet idéz melléd a környékről."),
    _trap("distortion", "Torzítócsapda", "#252338", ("#A855F7", "#06B6D4", "#1E3A8A"),
          "Három–öt lényt ránt ide, bármelyik mélységből."),
    _trap("disarming", "Lefegyverző csapda", "#374151", ("#CBD5E1", "#64748B"),
          "A kezedben lévő fegyvert a szint egy távoli pontjára repíti."),
    _trap("teleportation", "Teleportcsapda", "#252942", ("#3B82F6", "#8B5CF6"),
          "Mindenkit a szint egy véletlen pontjára dob, aki a közelében áll."),
    _trap("warping", "Elcsavaró csapda", "#1E243B", ("#1D4ED8", "#9333EA", "#60A5FA"),
          "Messzire dob, és elfeledteti a bejárt térképet."),
    _trap("gripping", "Megragadó csapda", "#2B2625", ("#7C2D12", "#3F3F46", "#991B1B"),
          "Vaskarmok: vérzés és sántulás. Újra meg újra bezárul."),
    _trap("flashing", "Villanócsapda", "#3B3B38", ("#FFFFFF", "#FDE047", "#BAE6FD"),
          "Pengék és vakító fény: vérzés, vakság, sántulás. Többször is működik."),
    _trap("gateway", "Kapu-csapda", "#292536", ("#FACC15", "#7E22CE", "#1F1B2E"),
          "Állandó átjáró: mindig ugyanarra a helyre visz."),
    _trap("worn_dart", "Kopott dárda csapda", "#4B3F35", ("#9CA3AF", "#78553A", "#6B7280"),
          "Rozsdás dárdát lő a legközelebbi célpontba. Mindig jól látszik."),
    _trap("poison_dart", "Mérgezett dárda csapda", "#2B302C", ("#94A3B8", "#22C55E"),
          "Mérgezett dárdát lő: a sebzés után hosszan mérgez. Mindig jól látszik."),
    _trap("disintegration", "Szétzúzó csapda", "#2A1E2E",
          ("#DB2777", "#F472B6", "#581C87"),
          "Pusztító sugár a legközelebbi célpontra. Mindig jól látszik."),
    _trap("grim", "Kaszás csapda", "#141416", ("#991B1B", "#E5E7EB", "#09090B"),
          "Halálos árnyék: szörnyet egy csapással megöl, a hős életének akár "
          "90%-át elviszi. Mindig jól látszik."),
    _trap("explosive", "Robbanó csapda", "#272424", ("#DC2626", "#F97316", "#374151"),
          "Bombaként robban, és felgyújtja a környéket."),
    _trap("geyser", "Gejzír csapda", "#2B3A42", ("#14B8A6", "#0284C7", "#F0FDFA"),
          "Vízsugár lök el két csempényire. A tüzet eloltja, a tüzes lényeket "
          "megsebzi."),
    _trap("ooze", "Nyálkacsapda", "#262B20", ("#166534", "#4D3B24", "#65A30D"),
          "Maró nyálka fröccsen a szomszédos csempékre. Vízben lemosható."),
    _trap("pitfall", "Akna csapda", "#3F3A36", ("#070709", "#272421"),
          "Egy másodperc múlva beszakad alattad a padló. Ha gyors vagy, "
          "kiugorhatsz a széléről."),
    _trap("rockfall", "Kőomlás", "#3E3C3A", ("#78716C", "#57534E", "#6E5D4F"),
          "Az egész terem mennyezete leszakad: sebez és elkábít. Mindig jól látszik."),
    _trap("cursing", "Átokcsapda", "#2E1624", ("#9D174D", "#7E22CE", "#18181B"),
          "Megátkozza a fegyveredet vagy a páncélodat."),
    _trap("weakening", "Gyengítő csapda", "#3B3942", ("#9CA3AF", "#C4B5FD"),
          "Egy percre kiszívja az erődet."),
)

TRAP_TYPES: dict[str, TrapType] = {trap.key: trap for trap in _TRAPS}
TRAP_KEYS: tuple[str, ...] = tuple(trap.key for trap in _TRAPS)
TRAP_COUNT = len(_TRAPS)

# The boss Tengu still lays its own emergency spikes; they are not part of the
# tables and never appear in the item viewer.
LEGACY_TRAP_COLORS: dict[str, Color] = {"spike": (186, 92, 60)}

# A deterministic rotation per trap type, so a room full of the same mechanism
# does not look stamped.
TRAP_YAW: dict[str, float] = {
    key: (index * 1.37) % 6.283 for index, key in enumerate(TRAP_KEYS)
}


def trap_color(key: str) -> Color:
    found = TRAP_TYPES.get(str(key))
    if found is not None:
        return found.color
    return LEGACY_TRAP_COLORS.get(str(key), (226, 138, 66))


# ---------------------------------------------------------------------------
# Numbers (hit points before armour)
# ---------------------------------------------------------------------------
def _life(low: float, high: float) -> tuple[int, int]:
    return max(0, round(low * LIFE_SCALE)), max(1, round(high * LIFE_SCALE))


def trap_damage(key: str, floor: int) -> tuple[int, int] | None:
    """Lowest and highest blow, or damage per second of a field."""
    f = max(1, int(floor))
    return {
        "worn_dart": _life(4, 8),
        "poison_dart": _life(4, 8),
        "disintegration": _life(30 + f, 50 + f),
        "rockfall": _life(5 + f, 10 + 2 * f),
        "explosive": _life(4 + f, 12 + 3 * f),
        "geyser": _life(5 + f, 10 + 2 * f),         # fiery creatures only
        "gripping": _life(2 + f // 2, 2 + f // 2),  # bleeding
        "flashing": _life(4 + f // 2, 4 + f // 2),
        "burning": _life(1, 3 + f // 4),
        "blazing": _life(1, 3 + f // 4),
        "shocking": _life(0, 2 + f / 5),
        "storm": _life(0, 2 + f / 5),
        "toxic_gas": _life(0.5 + f / 9, 0.5 + f / 9),
        "corrosive_gas": _life(0.6 + f / 9, 1 + f / 4),
        "ooze": _life(0.5, 1) if f <= 5 else _life(1 + f // 5, 1 + f // 5),
    }.get(key)


def poison_turns(floor: int) -> int:
    """Length of the poison on a dart, in seconds."""
    return 8 + round(2 * floor / 3)


# ---------------------------------------------------------------------------
# Spawning
# ---------------------------------------------------------------------------
def trap_spawn_table(floor: int) -> list[tuple[str, float]]:
    """Every trap available on ``floor`` with its current relative weight."""
    return [(key, TRAP_TYPES[key].weight_at(floor)) for key in TRAP_KEYS
            if TRAP_TYPES[key].weight_at(floor) > 0]


def trap_total_weight(floor: int) -> float:
    return sum(weight for _key, weight in trap_spawn_table(floor))


def trap_spawn_chance(floor: int, key: str) -> float:
    data = TRAP_TYPES.get(str(key))
    return data.weight_at(floor) / trap_total_weight(floor) if data is not None else 0.0


def weighted_trap_key(rng, floor: int, open_ground: bool = True) -> str:
    """Pick one trap of the region.

    ``open_ground=False`` leaves out those that must not block a passage.
    """
    table = [(key, weight) for key, weight in trap_spawn_table(floor)
             if open_ground or not TRAP_TYPES[key].open_ground] or trap_spawn_table(floor)
    return rng.choices([key for key, _w in table], weights=[w for _k, w in table], k=1)[0]


def room_trap_key(rng, floor: int) -> str:
    """The trap that fills a whole trap room."""
    return rng.choice(ROOM_TRAPS[region_of(floor)])

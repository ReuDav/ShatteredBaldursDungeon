"""The complete Shattered Pixel Dungeon trap set (31 types).

Source of the roster, starting depths, relative rarity and the exact colour
keys: https://pixeldungeon.fandom.com/wiki/Shattered_Pixel_Dungeon/Traps

Every trap carries:

* ``min_depth``  - first dungeon floor it may spawn on,
* ``weight``     - its relative spawn weight on an eligible floor,
* ``trend``      - how that weight shifts as the dungeon gets deeper,
* ``frame``      - the forged iron/stone frame colour,
* ``palette``    - the emblem's exact colours (hex values from the wiki table).

The spawn chance on a floor is ``weight_at(floor) / sum(weight_at(floor))``
over every trap whose ``min_depth`` has been reached.  No trap is hard-wired
to a single zone: the depth gate and the weight curve make the early floors
lean and the deep halls deadly.
"""

from __future__ import annotations

from dataclasses import dataclass

from game.core.dice_and_rules import Dice

Color = tuple[int, int, int]


def _hex(value: str) -> Color:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


@dataclass(frozen=True)
class TrapType:
    key: str
    name: str
    dice: Dice
    save_dc: int
    damage_type: str
    status_key: str | None
    effect: str
    min_depth: int
    weight: float
    trend: str
    frame: Color
    palette: tuple[Color, ...]
    description: str = ""

    @property
    def color(self) -> Color:
        """Burst / UI colour: the brightest emblem colour."""
        return self.palette[0] if self.palette else self.frame

    def weight_at(self, floor: int) -> float:
        """Relative spawn weight on ``floor`` (0 before ``min_depth``)."""
        floor = max(1, int(floor))
        if floor < self.min_depth:
            return 0.0
        depth = floor - self.min_depth
        if self.trend == "early":
            factor = max(0.42, 1.0 - depth * 0.045)
        elif self.trend == "late":
            factor = 1.0 + depth * 0.055
        elif self.trend == "peak":
            factor = 1.0 + min(depth, 8) * 0.025 - max(0, depth - 8) * 0.04
        else:
            factor = 1.0
        return max(0.5, self.weight * factor)


# The exact order of the wiki page; also used for the item viewer and for the
# per-trap model rotation.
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


def _trap(
    key: str, name: str, dice: Dice, dc: int, damage_type: str,
    status_key: str | None, effect: str, min_depth: int, weight: float,
    trend: str, frame: str, palette: tuple[str, ...], description: str,
) -> TrapType:
    return TrapType(
        key=key, name=name, dice=dice, save_dc=dc,
        damage_type=damage_type, status_key=status_key, effect=effect,
        min_depth=min_depth, weight=weight, trend=trend,
        frame=_hex(frame), palette=tuple(_hex(value) for value in palette),
        description=description,
    )


_TRAPS: tuple[TrapType, ...] = (
    # --- elemental --------------------------------------------------------
    _trap("burning", "Égő csapda", Dice(1, 6), 12, "fire", "burn", "fire_small",
          1, 16.0, "early", "#2E2A29", ("#FF6A00", "#D92B1E"),
          "Sötétkő és vas keret, belső lángnyelv: a rács alatt parázs izzik."),
    _trap("blazing", "Lángoló csapda", Dice(2, 6), 14, "fire", "burn", "fire_big",
          6, 9.0, "late", "#231F20", ("#FFC83D", "#FF5E00", "#C81D11"),
          "Többrétegű lángmotívum arany, narancs és vörös maggal; a tűz hosszan tombol."),
    _trap("chilling", "Hűtő csapda", Dice(1, 8), 13, "cold", "slow", "chill",
          1, 12.0, "flat", "#36454F", ("#8CE8FF", "#38BDF8"),
          "Hűvös kő-acél keret, fagykristály-motívum: jeges pára csap fel."),
    _trap("frost", "Fagycsapda", Dice(2, 6), 14, "cold", "root", "freeze",
          6, 9.0, "late", "#243447", ("#1D8FE1", "#EAF8FF"),
          "Sűrű jégkristályok mély jégkékkel és hófehér tüskékkel; a padlóhoz fagyaszt."),
    _trap("shocking", "Villámcsapda", Dice(2, 6), 13, "lightning", "stun", "shock",
          1, 12.0, "flat", "#3B4252", ("#38B6FF", "#FFE600"),
          "Réz-acél keret, cikkcakkos villám-motívum elektromos kékkel és sárga szikrával."),
    _trap("storm", "Viharcsapda", Dice(2, 8), 15, "lightning", "stun", "storm",
          11, 5.0, "late", "#1F2937", ("#2563EB", "#22D3EE", "#FEF08A"),
          "Nehézfém foglalat, összetett vihar-motívum; a villám körös-körül csap le."),
    # --- gas --------------------------------------------------------------
    _trap("confusion_gas", "Bódító gáz csapda", Dice(1, 4), 13, "poison", None,
          "confusion", 1, 11.0, "flat", "#2D2638", ("#9B5DE5", "#E056FD"),
          "Örvényes lila-mályva szimbólum; illatos gáz keveri össze az irányokat."),
    _trap("toxic_gas", "Mérgező gáz csapda", Dice(1, 6), 14, "poison", "poison",
          "toxic_cloud", 1, 11.0, "flat", "#263028", ("#39B54A", "#7ED957"),
          "Gáz- és szellőzőmotívum mérgező zölddel; a felhő marja a tüdőt."),
    _trap("corrosive_gas", "Maró gáz csapda", Dice(1, 8), 15, "acid", "corrosion",
          "acid_cloud", 11, 8.0, "late", "#2B3022", ("#A3E635", "#84CC16", "#FACC15"),
          "Maratott sav-motívum sárgászöld és limonádézöld színekkel; a pára mar."),
    # --- alarm / summoning ------------------------------------------------
    _trap("flock", "Nyájcsapda", Dice(1, 4), 12, "physical", None, "flock",
          1, 7.0, "flat", "#4A443F", ("#F3EFE6", "#C4B59B", "#E6D7C3"),
          "Kő-fém keret, gyapjú- és bárány-motívum; denevérek röppennek elő."),
    _trap("alarm", "Riasztócsapda", Dice(1, 4), 11, "physical", None, "alarm",
          1, 7.0, "flat", "#3D2B24", ("#E11D48", "#F97316", "#C26D3A"),
          "Vas-réz keret, harang-motívum; a kondulás minden szörnyet a nyomodba állít."),
    _trap("guardian", "Őrcsapda", Dice(1, 6), 13, "physical", None, "guardian",
          11, 4.0, "late", "#27272A", ("#BE185D", "#EAB308", "#3F3F46"),
          "Őrszem- és pajzsmotívum bíborral, arannyal; kőőr lép elő a padlóból."),
    _trap("summoning", "Idézőcsapda", Dice(1, 4), 13, "necrotic", None, "summon",
          6, 7.0, "flat", "#231F36", ("#6D28D9", "#4338CA"),
          "Idézőkör mélylilával és indigóval; a vésett körből lények lépnek ki."),
    _trap("distortion", "Torzítócsapda", Dice(1, 6), 13, "force", "stun", "distort",
          16, 3.0, "late", "#252338", ("#A855F7", "#06B6D4", "#1E3A8A"),
          "Aszimmetrikus fémkeret, megtört rúna; a tér összecsavarodik körülötted."),
    # --- teleportation ----------------------------------------------------
    _trap("disarming", "Lefegyverző csapda", Dice(1, 4), 12, "physical", None,
          "disarm", 11, 6.0, "flat", "#374151", ("#CBD5E1", "#64748B"),
          "Acélszürke keret, fegyvertörő-béklyó; mágneses hurok rántja ki a fegyvert."),
    _trap("teleportation", "Teleportcsapda", Dice(1, 4), 12, "force", None,
          "teleport", 6, 7.0, "flat", "#252942", ("#3B82F6", "#8B5CF6"),
          "Koncentrikus térkapu-gyűrűk; rúna villan, és máshol tűnsz fel."),
    _trap("warping", "Elcsavaró csapda", Dice(2, 6), 14, "force", "confusion",
          "warp", 16, 5.0, "late", "#1E243B", ("#1D4ED8", "#9333EA", "#60A5FA"),
          "Kettős térörvény mélykékkel és lilával; messzire sodródsz."),
    # --- permanent / mechanical ------------------------------------------
    _trap("gripping", "Megragadó csapda", Dice(1, 4), 13, "physical", "root",
          "grip", 6, 11.0, "flat", "#2B2625", ("#7C2D12", "#3F3F46", "#991B1B"),
          "Befelé hajló satukarmok rozsdabarnával; vaskarmok záródnak a bokád köré."),
    _trap("flashing", "Villanócsapda", Dice(1, 4), 14, "radiant", "blind",
          "flash", 11, 5.0, "flat", "#3B3B38", ("#FFFFFF", "#FDE047", "#BAE6FD"),
          "Fénylencse és villanó-csillag; vakító fény villan a szemedbe."),
    _trap("gateway", "Kapu-csapda", Dice(1, 4), 14, "force", None, "gateway",
          21, 3.0, "late", "#292536", ("#FACC15", "#7E22CE", "#1F1B2E"),
          "Sötétkő és aranyozott perem, átjáróív; a szint másik felén tűnsz fel."),
    # --- aimed / projectile / lethal -------------------------------------
    _trap("worn_dart", "Kopott dárda csapda", Dice(1, 4), 11, "physical", None,
          "dart", 1, 15.0, "early", "#4B3F35", ("#9CA3AF", "#78553A", "#6B7280"),
          "Kopott fa-vas keret, egyszerű nyílhegy; rozsdás dárda suhan ki a falból."),
    _trap("poison_dart", "Mérgezett dárda csapda", Dice(1, 6), 13, "poison",
          "poison", "poison_dart", 1, 11.0, "flat", "#2B302C",
          ("#94A3B8", "#22C55E"),
          "Hegyes dárdahegy acélszürkével és méregzöld heggyel."),
    _trap("disintegration", "Szétzúzó csapda", Dice(3, 6), 16, "force", None,
          "disintegrate", 16, 7.0, "late", "#2A1E2E",
          ("#DB2777", "#F472B6", "#581C87"),
          "Fókuszált sugár-motívum bíborral és rózsaszínnel; a test anyaga szétesik."),
    _trap("grim", "Kaszás csapda", Dice(2, 8), 16, "necrotic", None, "grim",
          16, 4.0, "late", "#141416", ("#991B1B", "#E5E7EB", "#09090B"),
          "Koponya- és halálmotívum csontfehérrel, sötétvörössel; a kasza elvágja az életet."),
    # --- other ------------------------------------------------------------
    _trap("explosive", "Robbanó csapda", Dice(3, 6), 14, "fire", "burn",
          "explosive", 6, 8.0, "flat", "#272424",
          ("#DC2626", "#F97316", "#374151"),
          "Robbanó- és szilánkmotívum puskapor-vörössel; a robbanás szétveti a termet."),
    _trap("geyser", "Gejzír csapda", Dice(2, 6), 13, "bludgeoning", None,
          "geyser", 6, 7.0, "flat", "#2B3A42",
          ("#14B8A6", "#0284C7", "#F0FDFA"),
          "Vízsugár- és hullámmotívum türkizzel; a kőcsőből vízoszlop csap fel."),
    _trap("ooze", "Nyálkacsapda", Dice(1, 6), 13, "acid", "corrosion", "ooze",
          1, 11.0, "flat", "#262B20", ("#166534", "#4D3B24", "#65A30D"),
          "Sűrű nyálkacsepp-motívum sötétzölddel és olívazölddel; ragad és mar."),
    _trap("pitfall", "Akna csapda", Dice(2, 6), 14, "bludgeoning", "cripple",
          "pitfall", 11, 6.0, "flat", "#3F3A36", ("#070709", "#272421"),
          "Letört szélű aknakeret mélység-fekete belsővel; a padló beszakad alattad."),
    _trap("rockfall", "Kőomlás", Dice(3, 6), 14, "physical", "stun", "rockfall",
          11, 11.0, "late", "#3E3C3A", ("#78716C", "#57534E", "#6E5D4F"),
          "Repedt kőkeret, leomló szikladarabok; a mennyezet a fejedre szakad."),
    _trap("cursing", "Átokcsapda", Dice(1, 6), 15, "necrotic", "weaken",
          "curse", 11, 4.0, "flat", "#2E1624", ("#9D174D", "#7E22CE", "#18181B"),
          "Átok-rúna és tövismotívum sötétbíborral; a felszerelésedre átok száll."),
    _trap("weakening", "Gyengítő csapda", Dice(1, 6), 13, "necrotic", "weaken",
          "weaken", 6, 8.0, "flat", "#3B3942", ("#9CA3AF", "#C4B5FD"),
          "Megtört, lefelé mutató motívum; szürke pára szívja ki az erőt."),
)

TRAP_TYPES: dict[str, TrapType] = {trap.key: trap for trap in _TRAPS}
TRAP_KEYS: tuple[str, ...] = tuple(trap.key for trap in _TRAPS)
TRAP_COUNT = len(_TRAPS)

# The boss Tengu still lays its own emergency spikes; they are not part of the
# 31-floor spawn table and never appear in the item viewer.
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


def trap_spawn_table(floor: int) -> list[tuple[str, float]]:
    """Every trap available on ``floor`` with its current relative weight."""
    table: list[tuple[str, float]] = []
    for key in TRAP_KEYS:
        weight = TRAP_TYPES[key].weight_at(floor)
        if weight > 0:
            table.append((key, weight))
    return table


def trap_total_weight(floor: int) -> float:
    return sum(weight for _key, weight in trap_spawn_table(floor))


def trap_spawn_chance(floor: int, key: str) -> float:
    total = trap_total_weight(floor)
    if total <= 0:
        return 0.0
    data = TRAP_TYPES.get(str(key))
    return data.weight_at(floor) / total if data is not None else 0.0


def weighted_trap_key(rng, floor: int) -> str:
    """Pick one trap using only the depth-gated weight table."""
    table = trap_spawn_table(floor)
    if not table:
        return "burning"
    keys = [key for key, _weight in table]
    weights = [weight for _key, weight in table]
    return rng.choices(keys, weights=weights, k=1)[0]

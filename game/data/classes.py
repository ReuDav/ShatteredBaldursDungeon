"""Playable hero classes.

All class numbers live here as data so the main menu, the save file and the
player object stay in sync.  The class only changes the starting character:
the AD&D style rules (THAC0, AC, saves, criticals) remain shared.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

#: Every hero starts with the same base Strength and the same cloth armour.
#: The Wizard keeps his travelling robe as an extra piece in the backpack.
STARTING_STR = 10
STARTING_ARMOR = "cloth"


@dataclass(frozen=True)
class HeroClass:
    key: str
    name: str
    title: str
    description: str
    stats: dict[str, int]
    max_hp: int
    thac0: int
    weapon: str
    armor: str
    shield: str | None
    weapons: tuple[str, ...]
    abilities: tuple[str, ...] = ()
    inventory: dict[str, int] = field(default_factory=dict)
    helm: str | None = None
    color: tuple[int, int, int] = (198, 176, 140)
    accent: tuple[int, int, int] = (122, 92, 52)
    portrait: tuple[int, int, int] = (54, 44, 34)
    # A Tengu-maszkból lett alkaszt (Gladiátor / Kensai) a Harcos modelljét,
    # portréját és hangját használja, de saját nevet és képességeket kap.
    parent: str | None = None


HERO_CLASSES: dict[str, HeroClass] = {
    "harcos": HeroClass(
        key="harcos",
        name="Harcos",
        title="A Pajzs Fala",
        description=(
            "Erős közelharcos. Sok életerő, jó THAC0 és sorozatos kardcsapások. "
            "Kezdő felszerelés: kopott rövidkard és vászon ruha - sisak és pajzs "
            "nélkül."
        ),
        stats={"STR": STARTING_STR, "DEX": 13, "CON": 16, "INT": 9, "WIS": 10, "CHA": 10},
        max_hp=48,
        thac0=19,
        weapon="worn_shortsword",
        armor=STARTING_ARMOR,
        shield=None,
        helm=None,
        weapons=("worn_shortsword", "dagger"),
        abilities=("power_strike", "shield_bash", "battle_cry"),
        inventory={"heal_potion": 3, "holy_water": 1},
        color=(205, 186, 148),
        accent=(142, 54, 40),
        portrait=(48, 40, 34),
    ),
    "koborlo": HeroClass(
        key="koborlo",
        name="Kóborló",
        title="A Vadon Vándora",
        description=(
            "Fürge, kitartó felfedező. Kiegyensúlyozott statisztikák, rövid íj "
            "és jó mentődobások. Kezdő felszerelés: rövid íj, tőr, vászon ruha, kis pajzs."
        ),
        stats={"STR": STARTING_STR, "DEX": 17, "CON": 14, "INT": 10, "WIS": 13, "CHA": 11},
        max_hp=38,
        thac0=19,
        weapon="shortbow",
        armor=STARTING_ARMOR,
        shield="buckler",
        weapons=("shortbow", "dagger"),
        abilities=("aimed_shot", "snare_trap", "hunters_mark"),
        inventory={"heal_potion": 3, "antidote": 2, "holy_water": 1},
        color=(158, 178, 132),
        accent=(74, 96, 58),
        portrait=(38, 44, 32),
    ),
    "varazslo": HeroClass(
        key="varazslo",
        name="Varázsló",
        title="A Szem Tanítványa",
        description=(
            "Törékeny, de halálos távoli mágus. Kevés HP, gyenge THAC0, viszont a "
            "szikra-pálca távolról sebez. Kezdő felszerelés: pálca, vászon ruha "
            "és vándorköpeny."
        ),
        stats={"STR": STARTING_STR, "DEX": 14, "CON": 12, "INT": 17, "WIS": 13, "CHA": 11},
        max_hp=26,
        thac0=20,
        weapon="wand",
        # Cloth armour like every hero; the travelling robe stays in the
        # backpack as the Wizard's own cloak (the purple hat and robe are on
        # the mage model itself, so the helmet swap never touches them).
        armor=STARTING_ARMOR,
        shield=None,
        weapons=("wand", "dagger"),
        abilities=("arcane_missile", "frost_nova", "chain_lightning"),
        inventory={"heal_potion": 2, "greater_heal": 1, "ward_draught": 1,
                   "robes": 1},
        color=(168, 146, 206),
        accent=(96, 68, 156),
        portrait=(40, 34, 54),
    ),
    "zsivany": HeroClass(
        key="zsivany",
        name="Zsivány",
        title="Az Árnyak Pengéje",
        description=(
            "Villámgyors, ravasz és törékeny. Kiváló ÜGY, gyors támadások, sok "
            "használati tárgy. Kezdő felszerelés: tőr és vászon ruha."
        ),
        stats={"STR": STARTING_STR, "DEX": 18, "CON": 12, "INT": 12, "WIS": 10, "CHA": 14},
        max_hp=32,
        thac0=20,
        weapon="dagger",
        armor=STARTING_ARMOR,
        shield=None,
        weapons=("dagger",),
        abilities=("backstab", "smoke_bomb", "shadow_step"),
        inventory={"heal_potion": 2, "antidote": 2, "holy_water": 1},
        color=(158, 148, 126),
        accent=(84, 76, 54),
        portrait=(36, 34, 30),
    ),
}

DEFAULT_CLASS = "harcos"
CLASS_ORDER = ("harcos", "koborlo", "varazslo", "zsivany")


def _path(parent: str, key: str, name: str, title: str, description: str,
          abilities: tuple[str, ...], accent: tuple[int, int, int]) -> HeroClass:
    """Egy alkaszt: ugyanaz a hős, új névvel és képességekkel."""
    return replace(HERO_CLASSES[parent], key=key, name=name, title=title,
                   description=description, abilities=abilities, accent=accent,
                   parent=parent)


# A Tengu maszkjával választható alkasztok.  A kasztválasztó menüben
# nem jelennek meg: az alaprendszer pontosan 4 kasztot tart.
SUBCLASSES: dict[str, HeroClass] = {
    "gladiator": HeroClass(
        key="gladiator",
        name="Gladiátor",
        title="Az Aréna Bajnoka",
        description=(
            "A Harcos arénákban edzett útja. Minden találat kombót épít; "
            "3 ütésenként új kombó nyílik (1-7), és 7,5 mp alatt kell újabb "
            "találat, különben a kombó elvész."
        ),
        stats={"STR": STARTING_STR, "DEX": 13, "CON": 16, "INT": 9, "WIS": 10, "CHA": 10},
        max_hp=48,
        thac0=19,
        weapon="worn_shortsword",
        armor=STARTING_ARMOR,
        shield=None,
        helm=None,
        weapons=("worn_shortsword", "dagger"),
        abilities=("power_strike", "shield_bash", "battle_cry"),
        inventory={"heal_potion": 3, "holy_water": 1},
        color=(205, 186, 148),
        accent=(142, 54, 40),
        portrait=(48, 40, 34),
        parent="harcos",
    ),
    "kensai": HeroClass(
        key="kensai",
        name="Kensai",
        title="A Penge Mestere",
        description=(
            "A Harcos penge útja. Nem viselhet páncélt és sisakot (AC 0), "
            "helyette fegyver-járatosságot gyűjt, és a Kai képességgel "
            "vörösen izzó, legnagyobb sebzésű csapásokat mér."
        ),
        stats={"STR": STARTING_STR, "DEX": 13, "CON": 16, "INT": 9, "WIS": 10, "CHA": 10},
        max_hp=48,
        thac0=19,
        weapon="worn_shortsword",
        # A Kensai wears no armour: the starting cloth armour is not given.
        armor="",
        shield=None,
        helm=None,
        weapons=("worn_shortsword", "dagger"),
        abilities=("kai", "shield_bash", "battle_cry"),
        inventory={"heal_potion": 3, "holy_water": 1},
        color=(205, 186, 148),
        accent=(126, 42, 42),
        portrait=(48, 36, 34),
        parent="harcos",
    ),
    "bergyilkos": _path(
        "zsivany", "bergyilkos", "Bérgyilkos", "A Néma Halál",
        "A Zsivány árnyékútja. Láthatatlanul készül fel egyetlen csapásra: minél "
        "tovább vár, annál nagyobbat üt, és a meggyengült ellenfelet kivégzi.",
        ("backstab", "shadow_cloak", "shadow_step"), (70, 56, 96)),
    "szabadfuto": _path(
        "zsivany", "szabadfuto", "Szabadfutó", "A Megállíthatatlan",
        "A Zsivány szélútja. Semmi nem gyökerezteti le és nem lassítja; futás "
        "közben lendületet gyűjt, amelyből szabadfutásra vált.",
        ("backstab", "smoke_bomb", "freerun"), (58, 112, 92)),
    "nekromanta": _path(
        "varazslo", "nekromanta", "Nekromanta", "A Csontok Ura",
        "A Varázsló sötét útja. Az elesettek maradványaiból csontvázsereget emel, "
        "és hátulról irányítja.",
        ("arcane_missile", "raise_skeleton", "chain_lightning"), (84, 78, 112)),
    "warlock": _path(
        "varazslo", "warlock", "Warlock", "A Lelkek Tolvaja",
        "A Varázsló tiltott útja. Varázslatai megjelölik az áldozatok lelkét, és "
        "a jelölt ellenfélre mért fizikai sebzésből életerőt nyer.",
        ("arcane_missile", "frost_nova", "chain_lightning"), (118, 40, 74)),
    "vador": _path(
        "koborlo", "vador", "Vadőr", "Az Erdő Gyermeke",
        "A Kóborló zöld útja. Átlát a magas füvön, füvet növeszt, és a gázok, "
        "lángok nem ártanak neki a fűben.",
        ("aimed_shot", "overgrowth", "hunters_mark"), (62, 116, 52)),
    "mesterlovesz": _path(
        "koborlo", "mesterlovesz", "Mesterlövész", "Egy Lövés, Egy Halott",
        "A Kóborló íjászútja. Csak lőfegyvert és egykezes közelharci fegyvert "
        "visel; lövései átütik a páncélt, a Célzott lövés jelét különleges "
        "lövésre válthatja.",
        ("aimed_shot", "snare_trap", "hunters_mark"), (132, 96, 48)),
}

SUBCLASS_KEYS = tuple(SUBCLASSES)


def hero_class(key: str | None) -> HeroClass:
    """Return a class by key (base class or subclass), else the fighter."""
    if key and key in HERO_CLASSES:
        return HERO_CLASSES[key]
    if key and key in SUBCLASSES:
        return SUBCLASSES[key]
    return HERO_CLASSES[DEFAULT_CLASS]


def subclass_choices(key: str | None) -> tuple[HeroClass, ...]:
    """The two Tengu-mask paths of a base class (empty: none yet)."""
    return tuple(entry for entry in SUBCLASSES.values() if entry.parent == key)


def is_subclass(key: str | None) -> bool:
    return bool(key) and key in SUBCLASSES


def base_class_key(key: str | None) -> str:
    """The base class a subclass came from (or the key itself)."""
    entry = SUBCLASSES.get(key or "")
    if entry is not None:
        return entry.parent or DEFAULT_CLASS
    return key if key in HERO_CLASSES else DEFAULT_CLASS

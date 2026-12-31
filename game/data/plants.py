"""Plants and seeds: names, numbers and drop odds (SPD 3.3.8 ``plants``).

A seed is thrown, or planted under the hero's feet, and grows at once.  The
plant acts on whoever steps onto it next, friend or foe, and is used up.
One SPD turn is one second here.
"""

from __future__ import annotations

from dataclasses import dataclass

SEED_PREFIX = "seed_"
THROW_RANGE = 8.0                   # tiles
PLANT_SECONDS = 1.0                 # SPD TIME_TO_PLANT
GRASS_SEED_CHANCE = 1.0 / 25.0      # SPD HighGrass.trample

# How often a finished floor gets planted corners.  SPD: PlantsRoom is one of
# about fifty equally weighted slots for each of ~6 ordinary rooms; the locked
# garden and the secret garden are far rarer.
PLANT_ROOM_CHANCE = 0.12
GARDEN_CHANCE = 0.05                # one Sungrass
SECRET_GARDEN_CHANCE = 0.03         # Starflower, Seedpod and Dewcatcher

HERB_ARMOR_KEY, HERB_HEAL_KEY, BUBBLE_KEY = "herb_armor", "herb_heal", "time_bubble"
FREEZE_SECONDS, FREEZE_WET_SECONDS = 10.0, 30.0
BLIND_SECONDS = CONFUSION_SECONDS = 10.0
BLESS_SECONDS = 30.0
BUBBLE_SECONDS = 6.0
BURN_SECONDS = 8.0


@dataclass(frozen=True)
class Plant:
    key: str
    name: str
    color: tuple[int, int, int]     # the seed's colour in SPD
    weight: int                     # drop weight; 0 grows only from a wand
    description: str


PLANTS: dict[str, Plant] = {plant.key: plant for plant in (
    Plant("sungrass", "Napfű", (52, 226, 46), 2,
          "Másodpercenként 1 életerőt gyógyít azon, aki rálép és rajta marad, "
          "annyi másodpercig, amennyi akkor a maximális életereje. Ha ellép "
          "róla, a gyógyulás megszűnik; a Vadőrön még 10 mp-ig hat."),
    Plant("fadeleaf", "Illólevél", (150, 160, 158), 2,
          "A szint egy véletlen pontjára teleportálja azt, aki rálép."),
    Plant("icecap", "Jégsüveg", (112, 180, 255), 2,
          "Fagyos virágport pöffent maga körül 1 csempén belül: az ellenfelek "
          "10 mp-re megfagynak, vízben 30-ra, a hős 2 mp dermedés után 4-re. "
          "Ütésre a jég megtörik."),
    Plant("firebloom", "Tűzvirág", (255, 126, 10), 2,
          "Lángra lobbantja azt, aki rálép, és a környező füvet is."),
    Plant("sorrowmoss", "Szomorúmoha", (176, 108, 240), 2,
          "Szirmai megmérgezik azt, aki rálép. Minél mélyebb a szint, annál "
          "tovább hat."),
    Plant("swiftthistle", "Gyorsbogáncs", (224, 214, 30), 2,
          "6 mp-re megállítja az időt a hős körül: szabadon mozoghat, amíg "
          "nem támad. Más lényt rövid időre felgyorsít."),
    Plant("blindweed", "Vakgyom", (238, 238, 240), 2,
          "Vakító villanás: 10 mp vakság és sántulás. Az ellenfél közben "
          "szem elől téveszti a hőst."),
    Plant("stormvine", "Vihartő", (36, 96, 140), 2,
          "Megkavarja a gravitációt: aki rálép, 10 mp-ig zavartan tántorog."),
    Plant("earthroot", "Földgyökér", (122, 100, 62), 2,
          "Gyökérpáncélt növeszt, amely a fizikai ütések egy részét elnyeli. "
          "Aki elmozdul a helyéről, elveszíti."),
    Plant("mageroyal", "Mágusrózsa", (255, 84, 208), 2,
          "Megtisztít a méregtől, vérzéstől, vakságtól, sántulástól, "
          "gyengüléstől, lassulástól és zavartságtól."),
    Plant("starflower", "Csillagvirág", (62, 62, 66), 1,
          "Ritka virág: 30 mp-re megáldja azt, aki rálép."),
    Plant("dewcatcher", "Harmatfogó", (96, 226, 226), 0,
          "Újranövés pálcája növeszti. Rálépve 3–6 harmatcsepp hull köré."),
    Plant("seedpod", "Magtok", (70, 160, 78), 0,
          "Újranövés pálcája növeszti. Rálépve 2–4 véletlen mag hull köré."),
)}
#: Plants that have a seed the hero can find.
SEED_PLANTS: tuple[str, ...] = tuple(k for k, p in PLANTS.items() if p.weight)
SEED_KEYS: tuple[str, ...] = tuple(SEED_PREFIX + key for key in SEED_PLANTS)


def seed_name(plant_key: str) -> str:
    return f"{PLANTS[plant_key].name} magja"


def is_seed(key: str | None) -> bool:
    return key in SEED_KEYS


def plant_of(seed_key: str) -> str:
    return seed_key.removeprefix(SEED_PREFIX)


def random_plant(rng, exclude: tuple[str, ...] = ()) -> str:
    """One plant by the SPD weights (Starflower half as likely)."""
    keys = [key for key in SEED_PLANTS if key not in exclude]
    return rng.choices(keys, weights=[PLANTS[key].weight for key in keys])[0]


def random_seed(rng) -> str:
    return SEED_PREFIX + random_plant(rng)


# --- numbers of the effects ---------------------------------------------------
#: Sungrass heals one point a second, for as many seconds as its owner's
#: maximum life when he stepped on it: a full bar, whoever he is.
HEAL_PER_SECOND = 1.0
#: The Warden may leave the herb's tile this long before it lets go of him.
WARDEN_SECONDS = 10.0


def poison_dose(floor: int) -> tuple[float, int]:
    """Sorrowmoss: seconds, and damage per tick of the poison status.

    SPD's poison starts at (turns/3 + 1) and fades by one every three turns;
    the same total is spread over the same time here.
    """
    turns = 5 + round(2 * floor / 3)
    total = sum(left // 3 + 1 for left in range(1, turns + 1))
    return float(turns), max(1, round(total * 1.5 / turns))


def armor_block(floor: int) -> int:
    """Earthroot: the most it takes off one physical blow."""
    return (floor + 5) // 2


def lotus_preservation(level: int) -> float:
    return min(1.0, 0.40 + 0.04 * level)


def lotus_seconds(level: int) -> float:
    return 25.0 + 3.0 * level

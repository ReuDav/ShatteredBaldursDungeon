"""Brewing at the alchemy pot: three seeds make one potion.

Rules of SPD 3.3.8 ``Potion.SeedToPotion``:

* three of a kind always give that seed's potion, and identify it;
* two kinds give a random potion one time in four, three kinds one time in two;
* otherwise one of the three seeds, picked at random, decides;
* every Potion of Healing brewed makes the next one 10% less likely.
"""

from __future__ import annotations

from collections import Counter

from game.data.plants import SEED_KEYS, is_seed

SEEDS_NEEDED = 3
RECIPES: dict[str, str] = {
    "seed_blindweed": "invisibility", "seed_mageroyal": "purity",
    "seed_earthroot": "paralytic_gas", "seed_fadeleaf": "mind_vision",
    "seed_firebloom": "liquid_flame", "seed_icecap": "frost",
    "seed_sorrowmoss": "toxic_gas", "seed_starflower": "experience",
    "seed_stormvine": "levitation", "seed_sungrass": "heal_potion",
    "seed_swiftthistle": "haste",
}
HEALING = "heal_potion"
#: SPD's two potion decks added up; strength never comes out of a pot.
RANDOM_POTIONS: dict[str, int] = {
    "heal_potion": 6, "mind_vision": 4, "frost": 3, "liquid_flame": 3, "toxic_gas": 3,
    "haste": 2, "invisibility": 2, "levitation": 2, "paralytic_gas": 2, "purity": 2,
    "experience": 1,
}
#: Chance of a random potion by the number of different seeds.
WILD_CHANCE = {1: 0.0, 2: 0.25, 3: 0.50}


def valid(seeds) -> bool:
    return len(seeds) == SEEDS_NEEDED and all(key in RECIPES for key in seeds)


def healing_loss(brewed: int) -> float:
    """Chance that a healing result turns into another roll."""
    return min(1.0, max(0, brewed) / 10.0)


def odds(seeds, brewed: int = 0) -> dict[str, float]:
    """Exact chance of every potion, most likely first."""
    if not valid(seeds):
        return {}
    wild = WILD_CHANCE[len(set(seeds))]
    total = sum(RANDOM_POTIONS.values())
    pool = {key: weight / total for key, weight in RANDOM_POTIONS.items()}
    first = {key: wild * share for key, share in pool.items()}
    for seed, count in Counter(seeds).items():
        potion = RECIPES[seed]
        first[potion] = first.get(potion, 0.0) + (1.0 - wild) * count / SEEDS_NEEDED
    # A lost healing draught is rolled again, and may be lost again.
    loss = healing_loss(brewed)
    lost = first[HEALING] * loss
    again = 1.0 / (1.0 - pool[HEALING] * loss)
    result = {}
    for key, chance in first.items():
        kept = 1.0 - loss if key == HEALING else 1.0
        result[key] = chance * kept + lost * again * pool.get(key, 0.0) * kept
    return dict(sorted(((k, c) for k, c in result.items() if c > 1e-9),
                       key=lambda pair: (-pair[1], pair[0])))


def roll(seeds, rng, brewed: int = 0) -> str:
    """One brew, with the dice in SPD's order."""
    def any_potion() -> str:
        return rng.choices(list(RANDOM_POTIONS), weights=RANDOM_POTIONS.values())[0]

    if rng.random() < WILD_CHANCE[len(set(seeds))]:
        result = any_potion()
    else:
        result = RECIPES[rng.choice(list(seeds))]
    while result == HEALING and rng.random() < healing_loss(brewed):
        result = any_potion()
    return result


def can_afford(player, seeds) -> bool:
    return all(player.item_count(key) >= count for key, count in Counter(seeds).items())


def brew(engine, player, seeds) -> str | None:
    """Spend the three seeds and put the potion into the backpack."""
    if not valid(seeds) or not can_afford(player, seeds) or not player.alive:
        return None
    for key in seeds:
        player.consume(key)
    potion = roll(seeds, engine.rng, player.brewed_healing)
    if potion == HEALING:
        player.brewed_healing += 1
    if len(set(seeds)) == 1:
        player.identify_potion(potion)
    player.add_item(potion, 1)
    return potion


def carried_seeds(player) -> list[str]:
    return [key for key in SEED_KEYS if is_seed(key) and player.item_count(key) > 0]


# ---------------------------------------------------------------------------
# Where the pots stand
# ---------------------------------------------------------------------------
def lab_floor(seed: int, floor: int) -> int:
    """The one floor of this region with a laboratory: its 3rd or 4th (SPD)."""
    import random
    region = (max(1, floor) - 1) // 5
    late = random.Random(seed * 1009 + region * 7919 + 0x1AB).random() < 0.5
    return region * 5 + (4 if late else 3)


def has_lab(seed: int, floor: int) -> bool:
    """Whether a pot stands here; always on the floor before Yog-Dzewa."""
    return floor == 25 or floor == lab_floor(seed, floor)


def pots(level) -> list[tuple[int, int]]:
    return [(p[0], p[1]) for p in level.decor_props if p[3] == "alchemy_pot"]

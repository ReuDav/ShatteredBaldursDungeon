"""Shattered Pixel Dungeon 3.3.8 parity tables (~85% target).

Every constant here is a direct translation of a Shattered Pixel Dungeon
3.3.8 rule, mapped onto the unique Shattered Baldurs' Dungeon rules (4 base
classes, +20 upgrade cap, +1..+3 / -1..-3 roll scale, Succubus, piranha, Tengu
mask, Kai and the other preserved features).

Source references (SPD 3.3.8):
  * ``Dungeon.LimitedDrops``: ``posNeeded`` 2/5 floors, ``souNeeded`` 3/5 floors,
    ``asNeeded`` 1/5 floors, ``enchStoneNeeded`` 1/8, ``intStoneNeeded`` and
    ``trinketCataNeeded`` ``Random.Int(4 - depth) == 0``.
  * ``RegularLevel.createItems``: ``nItems = 3 + Random.chances({6, 3, 1})``
    (60% / 30% / 10% for 3 / 4 / 5 items), ``Random.Int(20)`` heap type roll,
    base Mimic chance 1/20, Golden Mimic chance 1/10 x multiplier.
  * ``items/weapon/Weapon.random`` and ``items/armor/Armor.random``:
    +0 75%, +1 20%, +2 5%; 30% cursed; 10% weapon / 15% armour enchanted.
  * ``actors/mobs/MobSpawner.standardMobRotation``: depth-specific rotas.
  * ``levels/rooms/special`` and ``SecretRoom``: solver potions and keys.
"""

from __future__ import annotations

from game.core.map_profiles import RESPAWN_MULTIPLIER

# ---------------------------------------------------------------------------
# Regional limited drops (SPD LimitedDrops mapped onto 5-floor chapters)
# ---------------------------------------------------------------------------
#: Every 5-floor region (sewers 1-5, prison 6-10, caves 11-15, dwarven 16-20,
#: hell 21-25) gets exactly this many guaranteed items.
REGION_QUOTA: dict[str, int] = {
    "upgrade_scroll": 3,   # SPD souNeeded: 3 per 5 floors
    "strength_potion": 2,  # SPD posNeeded: 2 per 5 floors
    "remove_curse": 1,     # SPD asNeeded: 1 per 5 floors
}

#: The final chamber (floor 26) is a single-floor epilogue: one Scroll of
#: Upgrade waits in its locked chest, no strength draught is handed out.
FINAL_QUOTA: dict[str, int] = {
    "upgrade_scroll": 1,
    "strength_potion": 0,
    "remove_curse": 0,
}

#: Quota streams keep the regional picks independent of the floor RNG, so a
#: seed always rebuilds the same quota floors inside each region.
QUOTA_STREAMS: dict[str, int] = {
    "upgrade_scroll": 0x5A17,
    "strength_potion": 0x9051,
    "remove_curse": 0xC0DE,
}

# ---------------------------------------------------------------------------
# Item count, chests and mimics (RegularLevel.createItems)
# ---------------------------------------------------------------------------
#: ``3 + Random.chances({6, 3, 1})`` -> 3 / 4 / 5 items at 60 / 30 / 10%.
SPD_ITEM_COUNT_WEIGHTS: tuple[tuple[int, float], ...] = ((3, 6), (4, 3), (5, 1))
SPD_LARGE_ITEM_BONUS = 2

SPD_MIMIC_CHANCE = 0.05          # 1/20 base chance

#: Category deck of the random floor items (SPD Generator categories folded
#: onto the SBD item tables): potion / scroll / food / gear.  The live
#: generator uses the two decreasing decks below (``CategoryDeck``).

#: SPD ``Generator.Category`` first and second deck values folded onto the
#: four SBD categories:
#:   potion = POTION (8 / 8), scroll = SCROLL (8 / 8),
#:   food   = SEED 1 + STONE 1 (both decks),
#:   gear   = WEAPON 2 + ARMOR 2/1 + MISSILE 1/2 + RING 1 / ARTIFACT 1.
#:   wand   = WAND 1 (both decks), one item in 25 without SPD's gold piles.
#: After folding the two decks have the same totals; the deck still switches
#: on every reset, exactly like SPD's ``usingFirstDeck = !usingFirstDeck``.
CATEGORY_DECK_FIRST: dict[str, float] = {
    "potion": 8.0, "scroll": 8.0, "food": 1.0, "seed": 1.0, "gear": 6.0,
    "wand": 1.0,
}
CATEGORY_DECK_SECOND: dict[str, float] = {
    "potion": 8.0, "scroll": 8.0, "food": 1.0, "seed": 1.0, "gear": 6.0,
    "wand": 1.0,
}


class CategoryDeck:
    """SPD ``Generator.random()`` category deck with real decreasing weights.

    * A draw picks a category by the current weights (``Random.chances``).
    * The picked category loses 1 weight point.
    * When every weight is 0 the deck switches to the other deck and resets.
    The deck state is deterministic for a given RNG, so a floor replays the
    same category order and the category totals match the SPD 8 : 8 : 6 : 2
    distribution over a full deck (24 draws).
    """

    def __init__(self, rng, *, using_first: bool | None = None):
        self.rng = rng
        if using_first is None:
            using_first = rng.random() < 0.5
        self.using_first = bool(using_first)
        self.probs: dict[str, float] = {}
        self.reset()

    def reset(self) -> None:
        source = CATEGORY_DECK_FIRST if self.using_first else CATEGORY_DECK_SECOND
        self.probs = {key: float(value) for key, value in source.items()}

    def total(self) -> float:
        return sum(max(0.0, value) for value in self.probs.values())

    def draw(self) -> str:
        total = self.total()
        if total <= 0.0:
            self.using_first = not self.using_first
            self.reset()
            total = self.total()
        roll = self.rng.random() * total
        cumulative = 0.0
        chosen = "gear"
        for key, value in self.probs.items():
            if value <= 0.0:
                continue
            cumulative += value
            if roll < cumulative:
                chosen = key
                break
        self.probs[chosen] = max(0.0, self.probs[chosen] - 1.0)
        return chosen

    def snapshot(self) -> dict[str, float]:
        return dict(self.probs)


#: Deterministic SPD item-count roll (3 / 4 / 5 at 60 / 30 / 10%).
def weighted_item_count(rng) -> int:
    total = sum(weight for _count, weight in SPD_ITEM_COUNT_WEIGHTS)
    roll = rng.random() * total
    cumulative = 0.0
    for count, weight in SPD_ITEM_COUNT_WEIGHTS:
        cumulative += weight
        if roll < cumulative:
            return count
    return SPD_ITEM_COUNT_WEIGHTS[-1][0]


#: SPD golden-mimic / locked-chest branch (RegularLevel.createItems):
#: an artifact (``Random.Int(2) == 0``) or an upgradable item
#: (``Random.Int(4 - level) == 0``) enters the golden branch.  Inside the
#: branch: depth > 1 and 1/10 chance -> Golden Mimic, otherwise a locked chest
#: with its golden key.  The SBD treasures the same rule with its own unique
#: items standing in for the SPD artifacts.
GOLDEN_BRANCH_UNIQUE_CHANCE = 0.50   # Random.Int(2) == 0
GOLDEN_MIMIC_CHANCE = 0.10            # 1/10 x MimicTooth multiplier

#: SBD-only treasures that act as the SPD artifact analog (no SPD native
#: counterpart).  A chest holding one of these enters the golden branch.
UNIQUE_ITEM_KEYS: frozenset[str] = frozenset({
    "horned_helmet", "force_cube", "war_scythe", "stone_gauntlet",
    "runic_blade", "assassins_blade", "epic_armor", "epic_shield",
    "tengu_mask", "kings_crown", "amulet",
})

def is_unique_item(key: str | None) -> bool:
    """True for an SBD-only unique treasure key (upgrade/enchant/curse ignored)."""
    text = str(key or "")
    text = text.split("!curse")[0].split("~")[0]
    for marker in ("+", "-"):
        if marker in text:
            base, _, tail = text.rpartition(marker)
            if base and tail.isdigit():
                text = base
                break
    return text in UNIQUE_ITEM_KEYS


def upgraded_level(key: str | None) -> int:
    """Upgrade level encoded in an item key (``sword+2`` -> 2)."""
    text = str(key or "").split("!curse")[0].split("~")[0]
    for marker in ("+", "-"):
        if marker in text:
            base, _, tail = text.rpartition(marker)
            if base and tail.isdigit():
                return int(tail)
    return 0


def golden_branch_chance(loot) -> float:
    """Chance that a chest's loot enters the SPD golden-mimic branch.

    * unique treasure: 50% (SPD artifact ``Random.Int(2) == 0``),
    * pre-upgraded gear: 25% for a plain item (SPD ``Int(4 - level) == 0``),
    * anything else: 0.
    """
    chance = 0.0
    for key in loot or ():
        if is_unique_item(key):
            chance = max(chance, GOLDEN_BRANCH_UNIQUE_CHANCE)
            continue
        level = upgraded_level(key)
        if level > 0:
            chance = max(chance, 1.0 / (4 - min(3, level)))
    return chance

# ---------------------------------------------------------------------------
# Pre-upgrade, curse and enchantment rolls (Weapon/Armor.random)
# ---------------------------------------------------------------------------
#: SPD +0 75% / +1 20% / +2 5%, mapped to the SBD +1..+3 drop scale.
SPD_UPGRADE_CHANCES: tuple[tuple[int, float], ...] = (
    (1, 0.20), (2, 0.05), (3, 0.01),
)
#: The difference report gives the cursed branch of ``Weapon.random()`` /
#: ``Armor.random()`` as ``Random.Int(4)==0`` then ``Random.Int(5)==0``:
#: 1/4 * 1/5 = 5%.  Cursed drops stay rare (the SBD -1..-3 scale is unchanged).
SPD_WEAPON_CURSE_CHANCE = 0.05
SPD_ARMOR_CURSE_CHANCE = 0.05
#: SPD: 10% weapon enchant, 15% armour (and shield) inscription.
SPD_WEAPON_ENCHANT_CHANCE = 0.10
SPD_ARMOR_ENCHANT_CHANCE = 0.15
#: SBD curse strength scale -1..-3 (SPD has a boolean curse only).
SPD_CURSE_LEVEL_WEIGHTS: tuple[tuple[int, float], ...] = (
    (1, 0.60), (2, 0.28), (3, 0.12),
)

# ---------------------------------------------------------------------------
# Gear identification, shuffled appearances, stealth and respawn
# ---------------------------------------------------------------------------
#: SPD gear identification is use-based (``USES_TO_ID``); SBD maps it onto
#: 150-300 walked blocks while the piece is worn or held.
GEAR_ID_MIN_STEPS = 150
GEAR_ID_MAX_STEPS = 300
#: Fixed potion looks that never take part in the per-run shuffle.
SHUFFLE_FIXED_POTIONS: frozenset[str] = frozenset({
    "small_heal", "heal_potion", "greater_heal", "antidote",
})
#: SPD high grass: standing in it halves sight and hides the hero.
GRASS_VISION_FACTOR = 0.5
HIGH_GRASS_CONCEALMENT = 0.55
HIGH_GRASS_AGGRO_FACTOR = 0.60
#: SPD Level.respawnCooldown = TIME_TO_RESPAWN = 50 turns, and MobSpawner
#: calls spawnMob(12) (at least 12 path steps away).  Respawn stops when the
#: hero reaches the region boss level + 3 (sewers 8, prison 13, caves 18,
#: dwarven 23, hell 28).
SPD_RESPAWN_COOLDOWN = 50.0
#: The game brings creatures back 1.5 times as fast.
RESPAWN_COOLDOWN = SPD_RESPAWN_COOLDOWN / RESPAWN_MULTIPLIER
SPD_RESPAWN_MIN_DISTANCE = 12
SPD_RESPAWN_MIN_ROOM_HOPS = 2
SPD_MOB_LIMIT_BASE = 3


def respawn_max_hero_level(floor: int) -> int:
    """Hero level at which respawn stops: region boss level + 3."""
    floor = int(floor)
    if floor >= 26:
        return 0
    boss_floor = ((max(1, min(25, floor)) - 1) // 5 + 1) * 5
    return boss_floor + 3


def spd_mob_limit(floor: int, roll: int = 0) -> int:
    """SPD ``mobLimit()``: ``3 + depth % 5 + Random.Int(3)``."""
    return SPD_MOB_LIMIT_BASE + int(floor) % 5 + int(roll % 3)

# ---------------------------------------------------------------------------
# Food, potion and scroll deck weights (SPD Generator.potionProbs etc.)
# ---------------------------------------------------------------------------
#: SPD food weights folded onto the four SBD foods.
FOOD_SPAWN_WEIGHTS: dict[str, int] = {
    "ration": 4, "bread": 2, "meat": 2, "fruit": 1,
}
#: SPD potion deck pattern (Healing 3, Experience 2, the rest 1) folded onto
#: the SBD potion shelf.  Strength is kept out of the random pool (limited drop).
POTION_DECK_WEIGHTS: dict[str, int] = {
    "small_heal": 2, "heal_potion": 3, "greater_heal": 2,
    "experience": 2, "frost": 1, "haste": 1, "invisibility": 1,
    "levitation": 1, "liquid_flame": 1, "mind_vision": 1,
    "paralytic_gas": 1, "purity": 1, "toxic_gas": 1, "corrosive_gas": 1,
    "might": 2, "antidote": 1, "holy_water": 1, "ward_draught": 1,
    "ring_ward": 1, "strength_potion": 1,
}
#: SPD scroll deck pattern folded onto the SBD scroll shelf.  The Scroll of
#: Upgrade is a limited drop and never enters the random scroll batch.
SCROLL_DECK_WEIGHTS: dict[str, int] = {
    "identify": 2, "terror": 1, "magic_mapping": 1, "remove_curse": 2,
    "recharging": 1, "challenge": 1, "teleportation": 2,
    "psionic_blast": 1, "lullaby": 1, "mirror_image": 1, "rage": 1,
    "enchantment": 2, "wipe_out": 1, "healing_scroll": 1,
}

# ---------------------------------------------------------------------------
# Special-room solver potions (SPD SpecialRoom / SecretRoom guarantee)
# ---------------------------------------------------------------------------
#: When a floor holds one of these special rooms, the solver draught is
#: guaranteed on the same floor.
SPECIAL_ROOM_SOLVER: dict[str, str] = {
    "storage": "liquid_flame",   # wooden barricade -> Liquid Flame
    "summoning": "purity",       # trap ring -> Purity
    "pool": "invisibility",      # piranhas -> Invisibility
    "weak_floor": "levitation",  # broken floor over the abyss -> Levitation
    "trap_run": "levitation",    # carpet of plates -> Levitation
    "sentry": "haste",           # turret -> Haste
    "hoard": "levitation",       # chasm guarded vault -> Levitation
}

#: SPD-style special-room weights per region; the third special room on an
#: ordinary floor is drawn from this table instead of the plain rotation.
SPECIAL_ROOM_REGION_WEIGHTS: dict[str, dict[str, float]] = {
    "sewers": {
        "storage": 4, "wells": 3, "garden": 3, "larder": 3, "plant": 2,
        "library": 2, "crypt": 2, "grave": 2, "chest_room": 1, "hoard": 1,
        "honeypot": 1, "aquarium": 2, "minefield": 1, "altar": 1,
        "laboratory": 1, "burned": 1, "summoning": 1, "platform": 1,
    },
    "prison": {
        "storage": 3, "library": 3, "crypt": 3, "grave": 3, "burned": 2,
        "minefield": 2, "chest_room": 2, "summoning": 2, "hoard": 1,
        "wells": 2, "garden": 2, "larder": 2, "altar": 1, "laboratory": 1,
        "honeypot": 1, "aquarium": 1, "plant": 1, "platform": 1,
    },
    "caves": {
        "garden": 3, "plant": 3, "aquarium": 3, "minefield": 3, "storage": 2,
        "chest_room": 2, "hoard": 2, "summoning": 2, "platform": 2,
        "library": 2, "crypt": 2, "grave": 1, "burned": 1, "wells": 2,
        "larder": 2, "altar": 1, "laboratory": 1, "honeypot": 1,
    },
    "dwarven": {
        "library": 4, "storage": 3, "laboratory": 3, "chest_room": 3,
        "hoard": 2, "honeypot": 2, "platform": 2, "altar": 2, "wells": 2,
        "crypt": 2, "grave": 2, "burned": 2, "minefield": 2, "larder": 2,
        "summoning": 1, "aquarium": 1, "garden": 1, "plant": 1,
    },
    "hell": {
        "summoning": 4, "burned": 4, "minefield": 3, "platform": 3,
        "hoard": 2, "altar": 2, "crypt": 2, "grave": 2, "storage": 2,
        "chest_room": 2, "library": 1, "laboratory": 1, "honeypot": 1,
        "wells": 1, "larder": 1, "aquarium": 1, "garden": 1, "plant": 1,
    },
}

# ---------------------------------------------------------------------------
# Enemy spawn weights per depth (SPD MobSpawner.standardMobRotation)
# ---------------------------------------------------------------------------
#: SPD rotation counts folded onto the SBD roster.  Alts (albino rat, hermit
#: crab, gnoll exile, caustic slime, armored brute, DM-201, senior monk,
#: acidic scorpio, spectral necromancer, crazy bandit) keep a small share of
#: their base creature's weight, the same way SPD swaps alts with 1/50 chance.
_DEPTH_SPAWN_WEIGHTS: dict[int, dict[str, float]] = {
    # Sewers: 1: 3 rat + 1 snake; 2: 2 rat + snake + 2 gnoll;
    # 3: rat + snake + 3 gnoll + swarm + crab; 4-5: gnoll + swarm + 2 crab + 2 slime
    1: {"rat": 67.5, "albino_rat": 7.5, "sewer_snake": 25.0},
    2: {"rat": 36.0, "albino_rat": 4.0, "sewer_snake": 20.0,
        "gnoll": 34.0, "gnoll_exile": 6.0},
    3: {"rat": 12.9, "albino_rat": 1.4, "sewer_snake": 14.3,
        "gnoll": 36.4, "gnoll_exile": 6.5, "swarm_of_flies": 14.3,
        "crab": 12.1, "hermit_crab": 2.1},
    4: {"gnoll": 14.2, "gnoll_exile": 2.5, "swarm_of_flies": 16.7,
        "crab": 28.3, "hermit_crab": 5.0, "slime": 28.3, "caustic_slime": 5.0},
    5: {"gnoll": 14.2, "gnoll_exile": 2.5, "swarm_of_flies": 16.7,
        "crab": 28.3, "hermit_crab": 5.0, "slime": 28.3, "caustic_slime": 5.0},
    # Prison: 6: 3 skeleton + thief + swarm; 7: 3 skeleton + thief + DM100 + guard;
    # 8: 2 skeleton + thief + 2 DM100 + 2 guard + necro;
    # 9-10: skeleton + thief + 2 DM100 + 2 guard + 2 necro
    # SPD depth 6 also rotates Swarm; the SBD prison roster has no swarm, so
    # that 20% share goes to the prison brute (ghoul_warden).
    6: {"skeleton": 60.0, "crazy_thief": 16.0, "crazy_bandit": 4.0,
        "ghoul_warden": 20.0},
    7: {"skeleton": 50.0, "crazy_thief": 13.3, "crazy_bandit": 3.4,
        "dm100": 16.7, "ghoul_warden": 16.6},
    8: {"skeleton": 25.0, "crazy_thief": 10.0, "crazy_bandit": 2.5,
        "dm100": 25.0, "ghoul_warden": 25.0,
        "necromancer": 10.6, "spectral_necromancer": 1.9},
    9: {"skeleton": 12.5, "crazy_thief": 10.0, "crazy_bandit": 2.5,
        "dm100": 25.0, "ghoul_warden": 25.0,
        "necromancer": 21.3, "spectral_necromancer": 3.7},
    10: {"skeleton": 12.5, "crazy_thief": 10.0, "crazy_bandit": 2.5,
         "dm100": 25.0, "ghoul_warden": 25.0,
         "necromancer": 21.3, "spectral_necromancer": 3.7},
    # Caves: 11: 3 bat + brute + shaman; 12: 2 bat + 2 brute + shaman + spinner;
    # 13: bat + 2 brute + 2 shaman + 2 spinner + DM200;
    # 14-15: bat + brute + 2 shaman + 2 spinner + 2 DM200
    11: {"bat": 60.0, "gnoll_brute": 17.0, "armored_brute": 3.0,
         "gnoll_shaman": 20.0},
    12: {"bat": 33.3, "gnoll_brute": 28.3, "armored_brute": 5.0,
         "gnoll_shaman": 16.7, "cave_spinner": 16.7},
    13: {"bat": 12.5, "gnoll_brute": 21.3, "armored_brute": 3.7,
         "gnoll_shaman": 25.0, "cave_spinner": 25.0,
         "dm200": 10.6, "dm201": 1.9},
    14: {"bat": 12.5, "gnoll_brute": 10.6, "armored_brute": 1.9,
         "gnoll_shaman": 25.0, "cave_spinner": 25.0,
         "dm200": 21.3, "dm201": 3.7},
    15: {"bat": 12.5, "gnoll_brute": 10.6, "armored_brute": 1.9,
         "gnoll_shaman": 25.0, "cave_spinner": 25.0,
         "dm200": 21.3, "dm201": 3.7},
    # City: 16: 3 ghoul + elemental + warlock; 17: ghoul + 2 elemental + warlock + monk;
    # 18: ghoul + elemental + 2 warlock + 2 monk + golem;
    # 19-20: elemental + 2 warlock + 2 monk + 3 golem
    16: {"ghoul_dwarf": 60.0, "elemental_fire": 5.0, "elemental_frost": 5.0,
         "elemental_shock": 5.0, "elemental_chaos": 5.0, "dwarf_warlock": 20.0},
    17: {"ghoul_dwarf": 20.0, "elemental_fire": 10.0, "elemental_frost": 10.0,
         "elemental_shock": 10.0, "elemental_chaos": 10.0,
         "dwarf_warlock": 20.0, "dwarf_monk": 16.0, "senior_monk": 4.0},
    18: {"ghoul_dwarf": 14.3, "elemental_fire": 3.6, "elemental_frost": 3.6,
         "elemental_shock": 3.6, "elemental_chaos": 3.6,
         "dwarf_warlock": 28.6, "dwarf_monk": 22.9, "senior_monk": 5.7,
         "golem": 14.3},
    19: {"elemental_fire": 3.2, "elemental_frost": 3.2, "elemental_shock": 3.2,
         "elemental_chaos": 3.2, "dwarf_warlock": 25.0, "dwarf_monk": 20.0,
         "senior_monk": 5.0, "golem": 37.2},
    20: {"elemental_fire": 3.2, "elemental_frost": 3.2, "elemental_shock": 3.2,
         "elemental_chaos": 3.2, "dwarf_warlock": 25.0, "dwarf_monk": 20.0,
         "senior_monk": 5.0, "golem": 37.2},
    # Halls: 21: 2 succubus + eye; 22: succubus + eye;
    # 23: succubus + 2 eye + scorpio; 24-25: succubus + 2 eye + 3 scorpio
    # The elite succubus is our own: one spawn in a hundred.
    21: {"succubus": 65.7, "elite_succubus": 1.0, "evil_eye": 33.3},
    22: {"succubus": 49.0, "elite_succubus": 1.0, "evil_eye": 50.0},
    23: {"succubus": 24.0, "elite_succubus": 1.0, "evil_eye": 50.0, "scorpio": 21.3, "acidic_scorpio": 3.7},
    24: {"succubus": 15.0, "elite_succubus": 1.0, "evil_eye": 32.0, "scorpio": 40.0,
         "acidic_scorpio": 7.0, "ripper": 5.0},
    25: {"succubus": 15.0, "elite_succubus": 1.0, "evil_eye": 32.0, "scorpio": 40.0,
         "acidic_scorpio": 7.0, "ripper": 5.0},
    # Last floor: the Yog-Dzewa throne room keeps its demon guard.
    26: {"demon": 100.0},
}

#: SPD addRareMobs: 5% chance (`1/20`) on depths 4, 9, 14 and 19.  Kept for
#: the report and future hooks; the SBD rare-variant roll is 2%.
SPD_RARE_MOB_DEPTHS: tuple[int, ...] = (4, 9, 14, 19)
SPD_RARE_MOB_CHANCE = 0.05
SPD_EXOTIC_ALT_CHANCE = 0.02   # swapMobAlts: 1/50


def spawn_weights_for_depth(depth: int) -> dict[str, float]:
    """Monster weights of one depth, already normalised onto the SBD roster."""
    depth = max(1, int(depth))
    if depth in _DEPTH_SPAWN_WEIGHTS:
        return dict(_DEPTH_SPAWN_WEIGHTS[depth])
    # Out-of-range depth: clamp to the nearest table row.
    nearest = min(_DEPTH_SPAWN_WEIGHTS, key=lambda d: abs(d - depth))
    return dict(_DEPTH_SPAWN_WEIGHTS[nearest])


def weighted_monster_key(rng, floor: int) -> str:
    """Pick a monster key using the SPD depth rota weights."""
    table = spawn_weights_for_depth(floor)
    keys = list(table)
    weights = [table[key] for key in keys]
    return rng.choices(keys, weights=weights, k=1)[0]


# ---------------------------------------------------------------------------
# SPD counterparts of SBD-only items (weight class for loot parity)
# ---------------------------------------------------------------------------
#: SPD 3.3.8 weapon / armour classes that do exist there: everything else in
#: the SBD tables is "SBD-only" and borrows the weight and tier of the listed
#: SPD item of the same class.  The loot weights are unchanged because the
#: equivalent has the same tier, so the category totals stay SPD-like.
SPD_NATIVE_ITEMS: frozenset[str] = frozenset({
    "worn_shortsword", "dagger", "cudgel", "mage_staff", "dirk", "sword",
    "mace", "quarterstaff", "spear", "shortsword", "longsword", "battle_axe",
    "flail", "crossbow", "greataxe", "glaive",     "war_hammer", "greatsword", "throwing_knife", "throwing_stone",
    "cloth", "leather", "chain", "scale", "plate", "robes",
})

#: SBD-only equipment -> nearest SPD item class (same role and tier).
SPD_EQUIVALENT: dict[str, str] = {
    # tier 1 weapons
    "poisoned_dagger": "dagger", "rapier": "shortsword", "club": "cudgel",
    "hand_axe": "worn_shortsword", "knuckleduster": "cudgel",
    "sling": "shortsword", "dart": "dagger", "throwing_knife": "dagger",
    "throwing_stone": "cudgel",
    # tier 2 weapons
    "wand": "mage_staff", "scimitar": "shortsword", "sickle": "shortsword", "sai": "shortsword",
    "whip": "spear", "pickaxe": "battle_axe", "bastard_sword": "sword",
    "wakizashi": "shortsword", "light_hammer": "mace", "ninjato": "sword",
    "poisoned_throwing_knife": "throwing_knife",
    "morning_star": "mace", "katana": "sword", "broadsword": "sword",
    "bow": "shortsword", "shortbow": "shortsword",
    "light_crossbow": "crossbow", "incendiary_dart": "dagger",
    "curare_dart": "dagger", "tipped_dart": "dagger",
    "shuriken": "throwing_knife", "boomerang": "throwing_stone",
    "fishing_spear": "spear", "throwing_club": "throwing_stone",
    "throwing_spear": "spear",
    # tier 3 weapons
    "runic_blade": "sword", "assassins_blade": "shortsword",
    "longbow": "shortsword", "kunai": "dagger", "bolas": "throwing_stone",
    # tier 4-5 weapons
    "heavy_crossbow": "crossbow", "war_scythe": "greataxe",
    "stone_gauntlet": "cudgel", "composite_longbow": "crossbow",
    "javelin": "spear", "tomahawk": "battle_axe",
    "heavy_boomerang": "throwing_stone", "trident": "glaive",
    "throwing_hammer": "war_hammer", "force_cube": "war_hammer",
    # armour, shields, helm
    "studded": "leather", "hide": "leather", "splint": "scale",
    "full_plate": "plate", "epic_armor": "plate", "horned_helmet": "leather",
    "antler_guard_helm": "leather", "steel_cap": "leather", "open_helm": "leather",
    "crested_helm": "leather", "watch_helm": "leather", "winged_helm": "leather",
    "bat_helm": "leather", "dwarven_helm": "leather", "great_helm": "leather",
    "plumed_helm": "leather", "royal_helm": "leather",
    "buckler": "cloth", "small_shield": "leather", "medium_shield": "leather",
    "round_shield": "leather", "kite": "chain", "large_shield": "scale",
    "greatshield": "plate", "epic_shield": "plate",
}


def spd_equivalent(key: str) -> str:
    """Nearest SPD 3.3.8 item class for any SBD equipment key."""
    base = str(key or "").split("+")[0].split("-")[0].split("~")[0]
    base = base.split("!curse")[0]
    if base in SPD_NATIVE_ITEMS:
        return base
    return SPD_EQUIVALENT.get(base, "cudgel")


# ---------------------------------------------------------------------------
# SPD 3.3.8 room-connectivity and chasm reference (read-only analysis data)
# ---------------------------------------------------------------------------
# Source: spd-3.3.8/spd_analysis_output/deep_exports/room_metrics.csv
# (120 mapped seeds per depth; door = adjacent door tiles of the room).
# Missing depths are fixed boss / final layouts without ordinary room export.
SPD_ROOM_CONNECTIVITY: dict[int, dict[str, float] | None] = {
    1: {"rooms": 13.53, "2plus_pct": 61.7, "avg_doors": 1.87, "dead_pct": 38.3},
    2: {"rooms": 14.81, "2plus_pct": 57.7, "avg_doors": 1.89, "dead_pct": 42.3},
    3: {"rooms": 14.98, "2plus_pct": 57.0, "avg_doors": 1.90, "dead_pct": 43.0},
    4: {"rooms": 15.05, "2plus_pct": 56.9, "avg_doors": 1.87, "dead_pct": 43.1},
    5: {"rooms": 11.36, "2plus_pct": 80.0, "avg_doors": 2.22, "dead_pct": 20.0},
    6: {"rooms": 16.89, "2plus_pct": 52.3, "avg_doors": 1.86, "dead_pct": 47.7},
    7: {"rooms": 16.74, "2plus_pct": 51.9, "avg_doors": 1.80, "dead_pct": 48.1},
    8: {"rooms": 16.87, "2plus_pct": 52.2, "avg_doors": 1.80, "dead_pct": 47.8},
    9: {"rooms": 16.82, "2plus_pct": 53.3, "avg_doors": 1.84, "dead_pct": 46.7},
    10: None,
    11: {"rooms": 17.28, "2plus_pct": 53.3, "avg_doors": 1.84, "dead_pct": 46.7},
    12: {"rooms": 17.31, "2plus_pct": 53.7, "avg_doors": 1.81, "dead_pct": 46.3},
    13: {"rooms": 16.93, "2plus_pct": 54.0, "avg_doors": 1.82, "dead_pct": 46.0},
    14: {"rooms": 17.34, "2plus_pct": 55.4, "avg_doors": 1.84, "dead_pct": 44.6},
    15: None,
    16: {"rooms": 18.65, "2plus_pct": 57.6, "avg_doors": 1.99, "dead_pct": 42.4},
    17: {"rooms": 18.24, "2plus_pct": 58.9, "avg_doors": 1.96, "dead_pct": 41.1},
    18: {"rooms": 18.07, "2plus_pct": 57.5, "avg_doors": 1.95, "dead_pct": 42.5},
    19: {"rooms": 18.04, "2plus_pct": 56.6, "avg_doors": 1.93, "dead_pct": 43.4},
    20: None,
    21: {"rooms": 20.38, "2plus_pct": 51.9, "avg_doors": 1.83, "dead_pct": 48.1},
    22: {"rooms": 20.50, "2plus_pct": 53.4, "avg_doors": 1.84, "dead_pct": 46.6},
    23: {"rooms": 20.27, "2plus_pct": 53.8, "avg_doors": 1.89, "dead_pct": 46.2},
    24: {"rooms": 20.81, "2plus_pct": 53.9, "avg_doors": 1.88, "dead_pct": 46.1},
    25: None,
    26: None,
}

# Source: spd-3.3.8/spd_analysis_output/deep_reports/04_chasms_and_bridges_report.md
# PNG measurement over 120 mapped seeds per depth (12 px grid).
# Tuple order: (chasm_tile_pct, avg_connected_components, avg_bridge_tiles,
#               avg_largest_component_tiles).
SPD_CHASM_REFERENCE: dict[int, tuple[float, float, float, float]] = {
    1: (1.93, 2.86, 3.27, 14.26),
    2: (4.24, 3.76, 5.28, 42.71),
    3: (4.69, 3.67, 5.72, 56.43),
    4: (3.53, 3.61, 4.83, 38.32),
    5: (0.00, 0.00, 0.00, 0.00),
    6: (7.11, 4.54, 4.30, 108.78),
    7: (7.90, 4.54, 4.84, 111.64),
    8: (5.06, 3.67, 3.64, 67.58),
    9: (8.23, 4.68, 5.14, 112.78),
    10: (0.00, 0.00, 0.00, 0.00),
    11: (7.88, 7.22, 5.67, 109.17),
    12: (7.48, 7.99, 6.20, 91.70),
    13: (8.29, 7.70, 6.26, 111.06),
    14: (7.42, 7.28, 5.64, 97.28),
    15: (9.52, 4.00, 10.00, 39.00),
    16: (8.70, 2.84, 2.98, 156.04),
    17: (5.84, 2.87, 2.49, 96.45),
    18: (4.96, 2.58, 2.24, 78.61),
    19: (4.53, 2.31, 1.97, 75.95),
    20: (24.86, 1.00, 0.00, 179.00),
    21: (6.01, 7.62, 6.14, 84.83),
    22: (11.18, 11.21, 10.12, 170.01),
    23: (10.96, 10.86, 10.10, 170.18),
    24: (7.85, 11.06, 10.09, 101.92),
    25: (0.00, 0.00, 0.00, 0.00),
    26: (68.85, 1.00, 0.00, 705.00),
}

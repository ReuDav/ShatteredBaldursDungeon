"""The player character: stats, equipment, inventory, abilities, leveling."""

from __future__ import annotations

import math
import random
import zlib

from game.core.dice_and_rules import (
    BASE_AC,
    BEST_AC,
    Dice,
    DiceRoller,
    LEVEL_XP,
    MAX_LEVEL,
    ability_mod,
    dex_ac_bonus,
    effective_ac,
    level_for_xp,
    soften_ac,
    xp_to_next_level,
)
from game.core.entities import AttackStyle, Entity
from game.core.gladiator import COMBO_TIMEOUT
from game.core import class_talents, jewels
from game.core.talent_state import TalentState
from game.data.abilities import abilities_for_class
from game.data import crown
from game.data.classes import DEFAULT_CLASS, SUBCLASSES, base_class_key, hero_class
from game.data.wands import WANDS, recharge_time
from game.data.talents import (SUBCLASS_TIER, TALENTS, TIER_LEVELS, ability_at_rank,
                               available_talents, earned_points, tuned_ability)
from game.data.items import (
    ARMORS,
    CONSUMABLES,
    DEX_LIMIT,
    MAX_RING_UPGRADE,
    MAX_UPGRADE,
    NO_ARMOR,
    POTION_KEYS,
    PROFICIENCY_CATEGORIES,
    PROFICIENCY_LEVEL_STEPS,
    PROFICIENCY_MAX,
    PROFICIENCY_NAMES,
    proficiency_rank,
    SCROLL_KEYS,
    SHIELDS,
    SHIELD_DRAG,
    STARTER_INVENTORY,
    STARTER_WEAPONS,
    WEAPONS,
    GearRule,
    curse_level,
    enchantment_of,
    gear_bonuses,
    gear_curse_visible,
    is_cursed,
    visible_enchantment,
    with_tag,
    item_is_equipment,
    proficiency_bonuses,
    proficiency_category,
    split_upgrade,
    strength_needed,
    swing_weight,
    thrown_durability,
    upgrade_damage,
    upgraded_key,
    weapon_is_two_handed,
    with_curse,
    with_enchantment,
)
from game.data import weights
from game.data.jewelry import RINGS, is_jewel
from game.data.strength import eased, grip_share
from game.data.spd_parity import GEAR_ID_MAX_STEPS, GEAR_ID_MIN_STEPS


#: Scrolls read one after the other, without the shared wait of two seconds.
NO_WAIT = frozenset({"upgrade_scroll", "mirror_image"})


class Player(Entity):
    is_player = True

    # 5-5-5 hunger clock, measured in seconds of active play (paused time
    # never advances it):
    #   0-300 s    Satiated  - regenerate 1 HP every 10-15 s
    #   300-600 s  Hungry    - regenerate 1 HP every 30-45 s
    #   600 s +    Starving  - lose 1 HP every 15-20 s until the hero eats
    SATIATED_SECONDS = 300.0
    HUNGRY_SECONDS = 300.0
    SATIATED_REGEN = (10.0, 15.0)
    HUNGRY_REGEN = (30.0, 45.0)
    STARVING_DAMAGE_INTERVAL = (15.0, 20.0)
    STARVING_DAMAGE = 1

    # Sprint stamina: every class starts at 50 (the rogue at 75) and gains
    # +10 maximum stamina per level.  Shift runs while the bar holds out; an
    # emptied bar leaves the hero winded until it recovered a little.
    BASE_MAX_STAMINA = 50
    ROGUE_MAX_STAMINA = 75
    STAMINA_PER_LEVEL = 10
    SPRINT_MULTIPLIER = 1.65
    SPRINT_DRAIN = 16.0
    STAMINA_REGEN = 11.0
    STAMINA_REGEN_DELAY = 0.7
    STAMINA_RECOVER = 20.0

    # Effects the healing well washes away.  Buffs (bless, shield, battle cry,
    # poison ward) survive: only the punishment effects are purged.
    DEBUFF_KEYS = ("poison", "bleed", "burn", "corrosion", "slow", "chill", "root",
                   "blind", "weaken", "marked", "stun")

    def __init__(self, x: float, y: float, hero_class_key: str | None = None) -> None:
        chosen = hero_class(hero_class_key or DEFAULT_CLASS)
        super().__init__(
            x, y,
            name="A Mélység Vándora",
            team="player",
            max_hp=chosen.max_hp,
            ac=BASE_AC,
            thac0=chosen.thac0,
            stats=dict(chosen.stats),
            speed=3.25,
            radius=11,
            color=chosen.color,
            sprite="player",
        )
        self.hero_class = chosen.key
        self.class_name = chosen.name
        self.class_title = chosen.title
        self.accent_color = chosen.accent
        # A subclass borrows its parent's rig (player_harcos), so the model,
        # portrait and editor overrides keep working without a new mesh.
        self.sprite = f"player_{chosen.parent or chosen.key}"
        self.level = 1
        self.xp = 0
        # Total enemies defeated across the whole run (survives floor changes
        # and saves).  Every enemy defeat adds exactly one.
        self.total_kills = 0
        self.gold = 0
        self.prof_bonus = 2
        # Skill tree: learned ranks and the running state of the talents (the
        # rules live in game.core.talents).
        self.talents: dict[str, int] = {}
        #: The dwarf king's crown: key of the power it gave (game.data.crown).
        self.crown_power = ""
        # Points beyond those of the level, by tier (only from the command tab).
        self.bonus_points: dict[int, int] = {}
        #: Halls floors whose demon spawner this hero has destroyed.
        self.spawners_destroyed: set[int] = set()
        self.ascent = None          # the climb with the amulet (game.core.amulet)
        # Food still to be found: Eldugott elemózsia (chests) or Természet
        # kincse (berries in the grass).
        self.ration_stock = 0
        self.t = TalentState()          # running state of the class talents
        self.recognised: list[str] = []     # scrolls to announce
        self.barrier = 0.0              # shield points, lost before HP
        self.barrier_hold = 0.0
        self.talent_timers: dict[str, float] = {}
        self.cooldown_rush = 0.0
        self.dodge_timer = 0.0
        self.roll_move: tuple[float, float, float, float] | None = None
        self.shadow_timer = 0.0
        self.mimic_timer = 0.0
        self.blade_count = 0
        self.prep_time = 0.0
        self.cloak_active = False
        self.momentum = 0.0
        self.momentum_idle = 0.0
        self.freerun_left = 0.0
        self.freerun_spent = 0
        # Wands: exact item key -> seconds until it is charged again.
        self.wand_charge: dict[str, float] = {}
        self.brewed_healing = 0         # healing potions from the alchemy pot
        self.wand_boost: tuple[int, float, str] | None = None
        self.stone_armor = 0            # Élő föld: stone gathered so far
        self.zapping: str | None = None
        self.zap_time = -9.0
        # Gladiator combo state: stacks (..X), 7.5 s window, combo use resets.
        self.combo_stacks = 0
        self.combo_timer = 0.0
        # (combo key, engine time) of the last combo, read by the renderer.
        self.combo_move: tuple[str, float] | None = None
        # Kensai weapon proficiency: unspent points and category -> 0..5.
        self.proficiency_points = 0
        self.weapon_proficiency: dict[str, int] = {}
        self.proficiency_pending = False
        # Worn jewellery and the life it lends (see game.core.jewels).
        self.ring_key_1: str | None = None
        self.ring_key_2: str | None = None
        self.necklace_key: str | None = None
        self.jewel_hp = 0
        self.weapons = list(chosen.weapons) or list(STARTER_WEAPONS)
        self.weapon_key = chosen.weapon
        self.armor_key = chosen.armor
        self.shield_key = chosen.shield
        self.helm_key = chosen.helm
        if chosen.key == "kensai":
            # Kensai wears no armour and no helmet: the shared starting cloth
            # armour is never put on (and never lands in the backpack).
            self.armor_key = ""
            self.helm_key = None
        self.inventory: dict[str, int] = dict(chosen.inventory)
        # Every hero carries the reusable Dew Vial (0..20 Dewdrops) and the
        # blessed state of a carried Ankh.
        self.inventory.setdefault("dew_vial", 1)
        self.dew_charge: int = 0
        self._blessed_ankhs: int = 0
        # Hunger clock (seconds since the last meal) and its two tickers.
        self.hunger = 0.0
        self.starving_timer = 0.0
        self.regen_timer = 0.0
        self.regen_interval = random.uniform(*self.SATIATED_REGEN)
        self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)
        self.misc_ac = 0
        # Sprint stamina and the floor keys collected from locked chests.
        self.max_stamina = (self.ROGUE_MAX_STAMINA if base_class_key(chosen.key) == "zsivany"
                            else self.BASE_MAX_STAMINA)
        self.stamina = float(self.max_stamina)
        self.sprinting = False
        self.stamina_exhausted = False
        self.stamina_delay = 0.0
        # Food, potions and scrolls share one 2 second cooldown, whether they
        # are used from a quick slot or from the backpack.
        self.use_cooldown = 0.0
        # Dojo "Nincs cooldown (Képességek)" switch: when True every ability,
        # spell, skill and combat action cooldown is immediately zero.
        self.no_ability_cooldown = False
        # Hits left before a hurled weapon breaks, keyed by its exact item
        # key.  Missing entries start at the weapon's own durability.
        self.thrown_uses: dict[str, int] = {}
        # Typed GODMODE cheat: no damage, endless stamina, 999 damage dealt.
        self.godmode = False
        # NewFloorViewer: absolute invulnerability (even against grim traps
        # and direct take_damage calls) and free movement over chasms.
        self.viewer_invulnerable = False
        # Consumable knowledge is per run.  A potion/scroll stays unidentified
        # (unknown colour / rune name) until its first use reveals it.
        # The plain healing draught is common knowledge: every hero starts the
        # run already knowing what the red bottle does.
        self.identified_potions: set[str] = {"heal_potion"}
        self.identified_scrolls: set[str] = set()
        # Base keys of gear whose enchantment the hero has discovered by
        # equipping it.  Unknown enchantments hide their name in the backpack.
        self.known_enchantments: set[str] = set()
        # Gear identification: starter and shop gear is known; every other
        # weapon/armour stays violet until equipped, then walks 150-300 blocks
        # before its exact identity is revealed.
        self.known_gear: set[str] = set()
        self.equipped_gear_seen: set[str] = set()
        self.identified_gear: set[str] = set()
        # Almanac pages of this run: item -> floor of the first find / the
        # moment of recognition, and the collections already celebrated.
        self.found_on: dict[str, int] = {}
        self.learnt_on: dict[str, int] = {}
        self.almanac_done: set[str] = set()
        # Items whose full sheet (name, description, stats) has been examined
        # in this run, including the debug 'experienced' reveal.
        self.examined_items: set[str] = set()
        self.gear_walk: dict[str, float] = {}
        self.gear_id_thresholds: dict[str, int] = {}
        self.gear_id_events: list[str] = []
        # The gear key most recently improved by an Upgrade scroll (or a freed
        # curse); the backpack shows it first.
        self.last_upgraded_key: str | None = None
        # Per-run potion colour and scroll rune shuffle (set on new game).
        self.potion_colors: dict[str, str] = {}
        self.scroll_runes: dict[str, str] = {}
        # Why the last equip attempt failed (cursed gear clings to the hero).
        self.last_equip_error = ""
        # What the successful equip did on its own (a shield put on the back).
        self.last_equip_note = ""
        # Delayed healing (the small draught's second stage): [delay, amount]
        # pairs, ticked by the combat engine so it survives pausing correctly.
        self.heal_queue: list[list[float]] = []
        # Hunger regeneration reports its healed amounts here so the game can
        # draw the red '+' effect without polling every frame.
        self.regen_heal_events: list[int] = []
        # Floor numbers whose locked chest key the hero is carrying.  A key
        # only ever opens the chest of the floor it was found on.
        self.keys: set[int] = set()
        # Upgraded equipment is stored as its own inventory key (``sword+2``),
        # never folded into the plain ``sword`` pile: a +1/+2 piece always has
        # its own row, its own price and its own 3D model on the floor.
        self.weapon_upgrades: dict[str, int] = {
            key: split_upgrade(key)[1] for key in self.weapons}
        # Armour upgrades use the same suffix scheme (``plate+1``).
        self.armor_upgrades: dict[str, int] = {}
        # Every class owns a distinct kit (names, dice, cooldowns, scaling).
        self.abilities = {ability.key: ability for ability in abilities_for_class(chosen.key)}
        # Super ability panel order (inventory bottom bar) and the six quick
        # slots.  Both are player-editable at runtime.
        self.super_slots: list[str] = list(self.abilities)
        ability_list = list(self.abilities)
        self.quick_slots: list[str] = ["attack"] + ability_list[:2] + [
            "heal_potion"] + ability_list[2:3] + ["holy_water"]
        while len(self.quick_slots) < 6:
            self.quick_slots.append("heal_potion")
        self._apply_path_traits()
        # Weapon copies live in the inventory too, so a second poisoned dagger
        # stacks (x2) instead of vanishing.  ``weapons`` stays unique for the
        # swap/upgrade menus.
        for key in self.weapons:
            self.inventory.setdefault(key, 1)
        if self.armor_key:
            self.inventory.setdefault(self.armor_key, 1)
        if self.shield_key:
            self.inventory.setdefault(self.shield_key, 1)
        if self.helm_key:
            self.inventory.setdefault(self.helm_key, 1)
        # The starting kit and anything the hero already carries at the start
        # of the run is known from the first frame.
        for gear in (self.weapon_key, self.armor_key, self.shield_key,
                     self.helm_key, *self.weapons, *self.inventory):
            if item_is_equipment(gear):
                self.mark_gear_known(gear)

    # ------------------------------------------------------------------ gear
    @staticmethod
    def gear_base(key: str | None) -> str:
        return split_upgrade(key or "")[0]

    def weapon_curse(self, key: str | None = None) -> int:
        """Curse penalty on the wielded weapon: -damage, -hit and -reach."""
        return curse_level(key or self.weapon_key)

    def armor_curse(self, key: str | None = None) -> int:
        """Curse penalty on the worn armour: worse AC (never negative AC)."""
        return curse_level(key or self.armor_key)

    def shield_curse(self, key: str | None = None) -> int:
        return curse_level(key or self.active_shield_key or "")

    def helm_curse(self, key: str | None = None) -> int:
        return curse_level(key or self.helm_key or "")

    @property
    def weapon(self):
        return WEAPONS.get(self.gear_base(self.weapon_key)) or jewels.fists(self)

    @property
    def is_gladiator(self) -> bool:
        return self.hero_class == "gladiator"

    @property
    def is_kensai(self) -> bool:
        return self.hero_class == "kensai"

    @property
    def strength(self) -> int:
        """STR as it counts in play (``stats`` keeps the hero's own)."""
        return class_talents.strength(self)

    def stat_mod(self, key: str) -> int:
        return ability_mod(self.strength) if key == "STR" else super().stat_mod(key)

    @property
    def armor(self):
        return ARMORS.get(self.gear_base(self.armor_key), NO_ARMOR)

    @property
    def two_handed(self) -> bool:
        """The equipped weapon fills both hands, so the shield is stowed."""
        return weapon_is_two_handed(self.weapon_key)

    @property
    def active_shield_key(self) -> str | None:
        """The shield actually in hand: none while a two-handed weapon is worn."""
        return None if self.two_handed else self.shield_key

    @property
    def shield(self):
        key = self.active_shield_key
        return SHIELDS.get(self.gear_base(key)) if key else None

    def ac_parts(self) -> dict[str, int]:
        # Heavy armour worn below its STR requirement shifts AC the wrong way:
        # a plate suit on a STR 10 hero is clumsier than lighter armour.
        armor_mod = self.armor_ac_mod() + self.armor_strength_penalty()
        helm_mod = self.helm_ac_mod() + self.helm_strength_penalty()
        shield_mod = self.shield_ac_mod()
        if self.shield is not None:
            missing = max(0, self.shield_str_req() - self.strength)
            shield_mod += min(3, missing)
        dex_bonus = min(dex_ac_bonus(self.stats["DEX"]),
                        DEX_LIMIT.get(self.gear_base(self.armor_key), 99))
        status_mod = self.statuses.ac_mod
        # The Tempered enchantment is passive: worn armour and a held shield
        # each grant one extra point of protection (descending AC).
        enchant_mod = 0
        for key, base_table in ((self.armor_key, ARMORS),
                                (self.active_shield_key, SHIELDS)):
            base = self.gear_base(key) if key else ""
            enchant = enchantment_of(key)
            if enchant is not None and enchant.key == "tempered" and base in base_table:
                enchant_mod -= 1
        return {
            "base": BASE_AC,
            "armor": armor_mod,
            "helm": helm_mod,
            "shield": shield_mod,
            "dex": -dex_bonus,
            "status": status_mod,
            "misc": self.misc_ac + enchant_mod - class_talents.armour_bonus(self),
            "gear": self.gear_bonus_total("ac"),
            "jewel": jewels.total(self, "ac"),
            "proficiency": -self.proficiency_defense(),
        }

    # --------------------------------------------------------------- stamina
    @property
    def stamina_ratio(self) -> float:
        if self.max_stamina <= 0:
            return 0.0
        return max(0.0, min(1.0, self.stamina / self.max_stamina))

    @property
    def stamina_state(self) -> str:
        if self.stamina_exhausted or self.stamina <= 0.0:
            return "exhausted"
        if self.stamina_ratio <= 0.35:
            return "winded"
        return "ready"

    @property
    def stamina_label(self) -> str:
        return {"ready": "Friss", "winded": "Lélegzetvétel",
                "exhausted": "KIFÁRADT"}[self.stamina_state]

    @property
    def speed_multiplier(self) -> float:
        """Status effects on top of the Shift sprint."""
        base = self.statuses.speed_multiplier
        if self.slow_immune:
            base = max([1.0, *(effect.speed_mult
                               for effect in self.statuses.effects.values())])
        if self.sprinting and base > 0.0 and self.stamina > 0.0:
            base *= self.SPRINT_MULTIPLIER
        if self.freerun_left > 0.0 or (self.talent("speedy_stealth") >= 3
                                       and self.statuses.has("invisible")):
            base = max(base, 2.0)       # the greater speed counts, no product
        if self.t.wall > 0.0:
            base *= 0.6
        return base * (1.5 if self.t.nature > 0.0 else 1.0) * (1.0 + self.t.hunt) * jewels.walk_pace(self) * weights.state_of(self).speed

    def take_damage(self, amount: int) -> int:
        """Viewer mode: the hero never loses HP, whatever the source."""
        if getattr(self, "viewer_invulnerable", False):
            return 0
        return super().take_damage(amount)

    # ---------------------------------------------------------- shield points
    def grant_barrier(self, amount: float) -> None:
        """Temporary shield points; of several sources the largest counts."""
        if amount >= self.barrier:
            self.barrier = float(amount)
            self.barrier_hold = 10.0

    def absorb(self, amount: int) -> int:
        """Take what the shield points can; returns the damage left."""
        soaked = min(int(self.barrier), max(0, int(amount)))
        self.barrier -= soaked
        return int(amount) - soaked

    # ------------------------------------------------------------- skill tree
    @property
    def slow_immune(self) -> bool:
        """Szabadfutó: no slow, root, limp, mire or water holds him back."""
        return self.hero_class == "szabadfuto"

    def talent(self, key: str) -> int:
        """Learned rank of a talent (0: not learned)."""
        return self.talents.get(key, 0)

    def talent_points(self, tier: int) -> int:
        """Unspent points of one tier."""
        spent = sum(rank for key, rank in self.talents.items()
                    if TALENTS[key].tier == tier)
        return max(0, earned_points(self.level, tier) + self.bonus_points.get(tier, 0) - spent)

    def usable_talent_points(self) -> int:
        """Points the hero could spend right now."""
        total = 0
        for tier in (*TIER_LEVELS, SUBCLASS_TIER):
            room = sum(talent.max_rank - self.talent(talent.key)
                       for talent in available_talents(self.hero_class)
                       if talent.tier == tier)
            total += min(room, self.talent_points(tier))
        return total

    def can_learn(self, key: str) -> bool:
        talent = TALENTS.get(key)
        return (talent is not None and talent in available_talents(self.hero_class)
                and self.talent(key) < talent.max_rank
                and self.talent_points(talent.tier) > 0)

    def learn_talent(self, key: str) -> int:
        """Spend one point; returns the new rank (0 when it is not possible)."""
        if not self.can_learn(key):
            return 0
        rank = self.talent(key) + 1
        self.talents[key] = rank
        if key == "cached_rations":
            self.ration_stock += 2 if rank == 1 else 1
        elif key == "natures_bounty":
            self.ration_stock += 4 if rank == 1 else 2
        elif key == "veterans_intuition" and rank == 2:
            for owned in list(self.inventory):
                class_talents.item_added(self, owned)
        self.refresh_abilities()
        if TALENTS[key].active and rank == 1:
            self._seat_ability(key)
        return rank

    def restore_talents(self, ranks: dict[str, int]) -> None:
        """Load saved ranks, never more than the hero's level pays for."""
        self.talents = {}
        for talent in available_talents(self.hero_class):
            rank = min(talent.max_rank, max(0, int(ranks.get(talent.key, 0))),
                       self.talent_points(talent.tier))
            if rank:
                self.talents[talent.key] = rank
        self.refresh_abilities()

    def max_talents(self) -> int:
        """Command tab: every talent at its last rank; returns the ranks learned."""
        learned = 0
        for tier in (*TIER_LEVELS, SUBCLASS_TIER):
            tree = [talent for talent in available_talents(self.hero_class) if talent.tier == tier]
            missing = sum(talent.max_rank for talent in tree) - earned_points(self.level, tier)
            if missing > self.bonus_points.get(tier, 0):
                self.bonus_points[tier] = missing
            for talent in tree:
                while self.learn_talent(talent.key):
                    learned += 1
        return learned

    def _drop_unpaid_talents(self) -> None:
        """Take back the last ranks the hero has no points for any more."""
        for tier in (*TIER_LEVELS, SUBCLASS_TIER):
            most = earned_points(self.level, tier) + self.bonus_points.get(tier, 0)
            owned = [key for key in self.talents if TALENTS[key].tier == tier]
            while owned and sum(self.talents[key] for key in owned) > most:
                self.talents[owned[-1]] -= 1
                if not self.talents[owned[-1]]:
                    del self.talents[owned.pop()]
        self.refresh_abilities()

    def refresh_abilities(self) -> None:
        """Class kit first, then the learned active talents."""
        old = list(self.abilities)
        kit = {ability.key: ability for ability in abilities_for_class(self.hero_class)}
        swapped = dict(zip(old[:len(kit)], kit))    # a path replaces one by one
        kit.update((key, ability_at_rank(key, rank))
                   for key, rank in self.talents.items() if TALENTS[key].active)
        kit = {key: tuned_ability(ability, self.talents) for key, ability in kit.items()}
        if self.crown_power in crown.ALL:
            kit[self.crown_power] = crown.ALL[self.crown_power]
        self.abilities = kit
        for slots in (self.super_slots, self.quick_slots):
            for index, key in enumerate(slots):
                if key in old and key not in kit:
                    slots[index] = swapped.get(key, "attack")
        self.super_slots += [key for key in kit if key not in self.super_slots]
        self.cooldowns = {key: left for key, left in self.cooldowns.items()
                          if key in kit}

    def _seat_ability(self, key: str) -> None:
        """Put a new ability on a quick slot whose item has run out."""
        for index, slot in enumerate(self.quick_slots):
            if slot != "attack" and slot not in self.abilities \
                    and self.item_count(slot) <= 0:
                self.quick_slots[index] = key
                return

    def gain_gold(self, amount: int) -> int:
        """Found gold (never shop money), with the Tolvajösztön's share."""
        amount = int(amount)
        amount += amount * 10 * self.talent("thiefs_intuition") // 100
        amount = int(round(amount * jewels.wealth(self)))
        self.gold += amount
        return amount

    def can_move_to(self, level, px: float, py: float) -> bool:
        """Viewer mode: the hero may walk across chasms without falling."""
        if getattr(self, "viewer_invulnerable", False):
            return level.can_stand(px, py, self.radius, allow_chasm=True)
        return super().can_move_to(level, px, py)

    def can_sprint(self) -> bool:
        if self.godmode:
            return self.alive and not self.statuses.stunned
        return (self.alive and not self.statuses.stunned
                and not self.stamina_exhausted and self.stamina > 0.5
                and not weights.burden(self))

    def tick_stamina(self, dt: float, sprinting: bool = False) -> None:
        """Drain while sprinting, refill while the hero is not running."""
        if self.godmode:
            # God Mode: the bar never empties and the sprint never tires.
            self.stamina = float(self.max_stamina)
            self.stamina_exhausted = False
            self.stamina_delay = 0.0
            self.sprinting = bool(sprinting) and self.moving
            return
        if dt <= 0:
            return
        running = bool(sprinting) and self.moving and self.can_sprint()
        self.sprinting = running
        if running:
            self.stamina = max(0.0, self.stamina - self.SPRINT_DRAIN * dt)
            self.stamina_delay = self.STAMINA_REGEN_DELAY
            if self.stamina <= 0.0:
                self.stamina = 0.0
                self.stamina_exhausted = True
                self.sprinting = False
            return
        self.stamina_delay = max(0.0, self.stamina_delay - dt)
        if self.stamina_delay > 0.0:
            return
        self.stamina = min(self.max_stamina,
                           self.stamina + self.STAMINA_REGEN * jewels.share(self, "stamina") * dt)
        if self.stamina >= min(self.max_stamina, self.STAMINA_RECOVER):
            self.stamina_exhausted = False

    def purge_debuffs(self) -> list[str]:
        """Healing well: drop every punishment effect and the hunger clock."""
        removed: list[str] = []
        for key, effect in list(self.statuses.effects.items()):
            if key in self.DEBUFF_KEYS or "debuff" in effect.tags:
                self.statuses.remove(key)
                if effect.name not in removed:
                    removed.append(effect.name)
        self.hunger = 0.0
        self.starving_timer = 0.0
        self.regen_timer = 0.0
        self.regen_interval = random.uniform(*self.SATIATED_REGEN)
        self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)
        return removed

    @property
    def ac_eff(self) -> int:
        """Armour class in play: below zero more armour helps less and less."""
        if self.is_kensai:              # his skill, not armour, protects him
            return max(BEST_AC, self.ac_raw)
        return soften_ac(self.ac_raw)

    @property
    def ac_raw(self) -> int:
        # A Kensai wears no armour and no helmet: his AC is 0, and only his
        # own talents improve it.
        if self.is_kensai:
            return -class_talents.armour_bonus(self) + jewels.total(self, "ac")
        parts = self.ac_parts()
        return effective_ac(
            parts["base"],
            parts["armor"] + parts["helm"] + parts["shield"]
            + parts["misc"] + parts["gear"] + parts["jewel"] + parts.get("proficiency", 0),
            -parts["dex"],
            parts["status"],
        )

    def ac_breakdown(self) -> str:
        if self.is_kensai:
            return f"AC {self.ac_eff} = Kensai: nem visel páncélt vagy sisakot"
        parts = self.ac_parts()
        text = f"AC {self.ac_eff} = 10 {parts['armor']:+d} páncél "
        if parts.get("helm"):
            text += f"{parts['helm']:+d} sisak "
        text += (
            f"{parts['shield']:+d} pajzs {parts['dex']:+d} ÜGY {parts['status']:+d} státusz"
        )
        if parts.get("gear"):
            text += f" {parts['gear']:+d} összhang"
        if parts.get("jewel"):
            text += f" {parts['jewel']:+d} ékszer"
        if self.ac_eff != self.ac_raw:
            text += f" (nyers {self.ac_raw}, 0 alatt minden második pont számít)"
        return text

    # ------------------------------------------------------ Kensai proficiency
    def proficiency_level(self, key: str | None = None) -> int:
        # Accepts either a proficiency category key or a weapon key.
        raw = key or self.weapon_key
        cat = raw if raw in PROFICIENCY_NAMES else proficiency_category(raw)
        return max(0, min(PROFICIENCY_MAX,
                          int(self.weapon_proficiency.get(cat, 0))))

    def proficiency_bonus(self, key: str | None = None) -> dict[str, int]:
        return proficiency_bonuses(self.proficiency_level(key))

    def proficiency_accuracy_pct(self, key: str | None = None) -> int:
        return self.proficiency_bonus(key)["accuracy_pct"]

    def proficiency_hit_bonus(self, key: str | None = None) -> int:
        """Accuracy converted to d20 bonus (+5% = +1, Grandmaster +10%)."""
        return self.proficiency_bonus(key)["thac0"]

    def proficiency_thac0_bonus(self, key: str | None = None) -> int:
        return self.proficiency_bonus(key)["thac0"]

    def proficiency_crit_chance(self, key: str | None = None) -> float:
        return (self.proficiency_bonus(key)["crit_pct"]
                + 5 * self.talent("keen_eye")) / 100.0

    def proficiency_defense(self, key: str | None = None) -> int:
        return self.proficiency_bonus(key)["defense_ac"]

    def effective_thac0(self, key: str | None = None) -> int:
        return max(1, self.thac0 - self.proficiency_thac0_bonus(key))

    def accuracy_pct(self, target_ac: int = 10) -> float:
        """Live chance to land a melee hit, capped at 95%."""
        str_mod, prof, misc = self.hit_mods()
        need = self.effective_thac0() - int(target_ac) - (str_mod + prof + misc)
        need = max(2, min(20, need))
        chance = (21 - need) / 20.0 * grip_share(self.weapon_missing())
        return max(0.05, min(0.95, chance))

    def spend_proficiency_point(self, category: str) -> int:
        """Put one unspent point into ``category``; returns the new level."""
        if not self.is_kensai or self.proficiency_points <= 0:
            return 0
        if category not in PROFICIENCY_NAMES:
            return 0
        level = int(self.weapon_proficiency.get(category, 0))
        if level >= PROFICIENCY_MAX:
            return 0
        level += 1
        self.weapon_proficiency[category] = level
        self.proficiency_points -= 1
        if self.proficiency_points <= 0:
            self.proficiency_pending = False
        return level

    # ----------------------------------------------------------- combo helpers
    def register_combo_hit(self) -> None:
        """A landed melee hit: grow the combo and refresh its 7.5 s window."""
        if not self.is_gladiator:
            return
        self.combo_stacks = min(99, int(self.combo_stacks) + (2 if self.t.arena > 0.0 else 1))
        self.combo_timer = COMBO_TIMEOUT

    def reset_combo(self) -> None:
        self.combo_stacks = 0
        self.combo_timer = 0.0

    def gear_synergies(self) -> list[GearRule]:
        return gear_bonuses(self.weapon_key, self.armor_key, self.active_shield_key)

    def gear_bonus_total(self, field: str) -> int:
        return sum(int(getattr(rule, field, 0)) for rule in self.gear_synergies())

    # --------------------------------------------------------------- attacks
    def attack_style(self) -> AttackStyle:
        weapon = self.weapon
        upgrade = self.weapon_upgrade()
        curse = self.weapon_curse()
        name = weapon.name + (f" +{upgrade}" if upgrade else "")
        if curse:
            name += f" (átkozott -{curse})"
        pace = 1.0 - 0.05 * self.talent("quick_hands")
        if not weapon.ranged and self.active_shield_key:
            pace *= SHIELD_DRAG.get(self.gear_base(self.active_shield_key), 1.0)
        pace /= jewels.attack_pace(self) * weights.state_of(self).attack * (1.5 if self.t.nature > 0.0 else 1.0)
        return AttackStyle(
            name=name,
            dice=self.upgraded_dice(),
            windup=weapon.windup * pace,
            cooldown=weapon.cooldown * pace,
            # Every curse point shortens the weapon's reach a little; the
            # heroic hand still keeps at least one tile of swing.
            reach=max(1.0, weapon.reach - min(0.2, 0.1 * curse)),
            ranged=weapon.ranged,
            projectile_speed=weapon.projectile_speed,
            hit_bonus=weapon.hit_bonus + upgrade - curse,
            damage_type=weapon.damage_type,
            status_key=weapon.status_key,
            color=weapon.color,
            hit_counted=True,
        )

    # ------------------------------------------------------- weapon upgrades
    def weapon_upgrade(self, key: str | None = None) -> int:
        """Upgrade level of an exact inventory key (``sword+2`` -> 2)."""
        exact = key or self.weapon_key
        level = split_upgrade(exact)[1]
        if level:
            return level
        base = split_upgrade(exact)[0]
        return int(self.weapon_upgrades.get(exact, self.weapon_upgrades.get(base, 0)))

    def upgraded_dice(self, key: str | None = None):
        weapon = WEAPONS.get(self.gear_base(key or self.weapon_key)) or jewels.fists(self)
        bonus = self.weapon_upgrade(key)
        curse = self.weapon_curse(key)
        # A ring of sharpshooting helps arrows, bolts and whatever is thrown.
        aim = jewels.power(self, "sharpshooting") if weapon.ranged and weapon.key != "wand" else 0
        if not bonus and not curse and not aim:
            return weapon.dice
        return Dice(weapon.dice.count, weapon.dice.sides,
                    weapon.dice.bonus + upgrade_damage(weapon, bonus) - curse + aim)

    def upgrade_weapon(self, key: str) -> int:
        """Raise one weapon copy by a level, keeping it a separate item."""
        base, level = split_upgrade(key)
        if base not in WEAPONS:
            return 0
        if level >= MAX_UPGRADE:
            return MAX_UPGRADE
        level = max(0, int(level)) + 1
        new_key = upgraded_key(base, level)
        enchant = enchantment_of(key)
        if enchant is not None:
            new_key = with_enchantment(new_key, enchant.key)
        curse = curse_level(key)
        if curse:
            from game.data.items import with_curse
            new_key = with_curse(new_key, curse)
        new_key = with_tag(new_key, key)
        # The exact copy is the one being upgraded.  A plain ``sword`` and a
        # ``sword+2`` stay separate stacks and separate rows.
        old_key = key if key in self.inventory else base
        self._carry_gear_knowledge(key, new_key)
        self._carry_gear_knowledge(old_key, new_key)
        count = max(1, int(self.inventory.get(old_key, 1)))
        if old_key in self.inventory:
            self.inventory[old_key] = max(0, self.inventory[old_key] - 1)
            if self.inventory[old_key] <= 0:
                self.inventory.pop(old_key, None)
            if old_key in self.weapons and self.inventory.get(old_key, 0) <= 0:
                self.weapons.remove(old_key)
        self.inventory[new_key] = self.inventory.get(new_key, 0) + 1
        if new_key not in self.weapons:
            self.weapons.insert(0, new_key)
        self.weapon_upgrades[new_key] = level
        self.weapon_upgrades[base] = max(self.weapon_upgrades.get(base, 0), level)
        if self.weapon_key == old_key or (old_key == base and self.weapon_key not in self.weapons):
            self.weapon_key = new_key
        self.last_upgraded_key = new_key
        return level

    def set_weapon_upgrade(self, key: str, level: int) -> int:
        """Record a pre-upgraded weapon picked up from the floor."""
        base, existing = split_upgrade(key)
        if base not in WEAPONS:
            return 0
        level = max(max(0, int(level)), existing)
        level = min(MAX_UPGRADE, level)
        exact = upgraded_key(base, level)
        if exact not in self.weapons:
            self.weapons.append(exact)
        self.inventory[exact] = self.inventory.get(exact, 0) + 1
        self.weapon_upgrades[exact] = level
        self.weapon_upgrades[base] = max(self.weapon_upgrades.get(base, 0), level)
        return level

    # ----------------------------------------------------------- armour kits
    def armor_upgrade(self, key: str | None = None) -> int:
        exact = key or self.armor_key
        return split_upgrade(exact)[1]

    def armor_ac_mod(self, key: str | None = None) -> int:
        """Armour AC with the upgrade bonus: every level is one point better."""
        base, level = split_upgrade(key or self.armor_key)
        armor = ARMORS.get(base)
        if armor is None:
            return 0
        # A curse weakens the protection (descending AC grows towards 0);
        # it is never allowed to turn into a negative AC bonus.
        return (int(armor.ac_mod) - min(MAX_UPGRADE, max(0, level))
                + curse_level(key or self.armor_key))

    def armor_str_req(self, key: str | None = None) -> int:
        """Upgrades also ease the strength requirement (see ``strength.eased``)."""
        base, level = split_upgrade(key or self.armor_key)
        armor = ARMORS.get(base)
        if armor is None:
            return 0
        return eased(armor.str_req, level)

    def shield_ac_mod(self, key: str | None = None) -> int:
        """Shield AC including its upgrade level (a +1 shield blocks one more).

        A shield stowed for a two-handed weapon has no AC at all.
        """
        base, level = split_upgrade(key or self.active_shield_key or "")
        shield = SHIELDS.get(base)
        if shield is None:
            return 0
        return (int(shield.ac_mod) - min(MAX_UPGRADE, max(0, level))
                + curse_level(key or self.active_shield_key or ""))

    def shield_str_req(self, key: str | None = None) -> int:
        base, level = split_upgrade(key or self.active_shield_key or "")
        shield = SHIELDS.get(base)
        if shield is None:
            return 0
        return eased(shield.str_req, level)

    def helm_upgrade(self, key: str | None = None) -> int:
        return split_upgrade(key or self.helm_key or "")[1]

    def helm_ac_mod(self, key: str | None = None) -> int:
        """Helmet AC including its upgrade bonus; a curse weakens it."""
        exact = key or self.helm_key or ""
        base, level = split_upgrade(exact)
        helm = ARMORS.get(base)
        if helm is None or helm.slot != "helm":
            return 0
        return (int(helm.ac_mod) - min(MAX_UPGRADE, max(0, level))
                + curse_level(exact))

    def helm_str_req(self, key: str | None = None) -> int:
        base, level = split_upgrade(key or self.helm_key or "")
        helm = ARMORS.get(base)
        if helm is None or helm.slot != "helm":
            return 0
        return eased(helm.str_req, level)

    def helm_strength_penalty(self, key: str | None = None) -> int:
        missing = max(0, self.helm_str_req(key) - self.strength)
        return min(4, missing)

    def upgrade_armor(self, key: str) -> int:
        """Raise one armour/shield copy by a level as its own inventory item."""
        base, level = split_upgrade(key)
        if base not in ARMORS and base not in SHIELDS:
            return 0
        if level >= MAX_UPGRADE:
            return MAX_UPGRADE
        level = max(0, int(level)) + 1
        new_key = upgraded_key(base, level)
        enchant = enchantment_of(key)
        if enchant is not None:
            new_key = with_enchantment(new_key, enchant.key)
        curse = curse_level(key)
        if curse:
            from game.data.items import with_curse
            new_key = with_curse(new_key, curse)
        new_key = with_tag(new_key, key)
        old_key = key if key in self.inventory else base
        self._carry_gear_knowledge(key, new_key)
        self._carry_gear_knowledge(old_key, new_key)
        if old_key in self.inventory:
            self.inventory[old_key] = max(0, self.inventory[old_key] - 1)
            if self.inventory[old_key] <= 0:
                self.inventory.pop(old_key, None)
        self.inventory[new_key] = self.inventory.get(new_key, 0) + 1
        self.armor_upgrades[new_key] = level
        if self.armor_key == old_key:
            self.armor_key = new_key
        if self.helm_key == old_key:
            self.helm_key = new_key
        if self.shield_key == old_key:
            self.shield_key = new_key
        self.last_upgraded_key = new_key
        return level

    # -------------------------------------------------- weapon requirements
    def weapon_strength_penalty(self, key: str | None = None) -> int:
        """Attack penalty for wielding a weapon above the hero's STR.

        Heavy weapons stay usable at low STR, but every missing point costs
        -3 to hit: a STR 10 hero swinging a STR 15 broadsword fights at -15.
        """
        return -3 * self.weapon_missing(key)

    def weapon_missing(self, key: str | None = None) -> int:
        """Points of strength the hero lacks for a weapon (0: a firm grip)."""
        key = key or self.weapon_key
        return max(0, strength_needed(key) - self.strength) if key else 0

    def weapon_meets_strength(self, key: str | None = None) -> bool:
        return not self.weapon_missing(key)

    def armor_strength_penalty(self, key: str | None = None) -> int:
        """AC penalty for wearing armour above the hero's strength."""
        missing = max(0, self.armor_str_req(key) - self.strength)
        return min(4, missing)

    def armor_meets_strength(self, key: str | None = None) -> bool:
        return self.strength >= self.armor_str_req(key)

    def hit_mods(self) -> tuple[int, int, int]:
        return (ability_mod(self.strength), self.prof_bonus,
                self.statuses.hit_bonus + self.weapon.hit_bonus
                + self.weapon_upgrade() - self.weapon_curse()
                + self.weapon_strength_penalty()
                + self.gear_bonus_total("hit") + jewels.total(self, "hit")
                + weights.state_of(self).hit
                + self.proficiency_hit_bonus())

    def damage_bonus(self) -> int:
        enchant = enchantment_of(self.weapon_key)
        tempered = 1 if enchant is not None and enchant.key == "tempered" else 0
        personal = (ability_mod(self.strength) + self.statuses.damage_bonus
                    + jewels.total(self, "damage") + tempered)
        return (math.floor(personal * swing_weight(self.weapon) + 0.5)
                + self.gear_bonus_total("damage") + jewels.fist_bonus(self))

    def crit_multiplier(self, base: int = 2) -> int:
        """Critical hits scale with raw strength (STR 18 -> x3)."""
        return max(1, int(base) + max(0, ability_mod(self.strength)) // 4)

    def empty_hands(self) -> str | None:
        """Put the weapon away and fight with bare fists; None when it clings."""
        key = self.weapon_key
        self.last_equip_error = ""
        if key and is_cursed(key):
            self.last_equip_error = f"{self.weapon.name}: átok - nem tehető le."
            return None
        self.weapon_key = None
        return key

    # ------------------------------------------------------------- inventory
    # ------------------------------------------------------------ blessed Ankh
    @property
    def blessed_ankhs(self) -> int:
        """How many Ankhs of the carried stack are blessed."""
        return max(0, min(self._blessed_ankhs, self.inventory.get("ankh", 0)))

    @blessed_ankhs.setter
    def blessed_ankhs(self, value: int) -> None:
        self._blessed_ankhs = max(0, int(value))

    @property
    def ankh_blessed(self) -> bool:
        """True while at least one carried Ankh is blessed."""
        return self.blessed_ankhs > 0

    @ankh_blessed.setter
    def ankh_blessed(self, value: bool) -> None:
        self._blessed_ankhs = max(1, self._blessed_ankhs) if value else 0

    @property
    def ankhs_all_blessed(self) -> bool:
        return 0 < self.inventory.get("ankh", 0) <= self._blessed_ankhs

    def add_item(self, key: str, count: int = 1) -> None:
        """Add copies of an item.  Upgraded gear keeps its own suffix key."""
        class_talents.item_added(self, key)
        base, upgrade = split_upgrade(key)
        if key == "ankh":
            # A blessed Ankh that left the bag never blesses a new one.
            self._blessed_ankhs = self.blessed_ankhs
        if base in WEAPONS:
            if key not in self.weapons:
                self.weapons.append(key)
            self.weapon_upgrades[key] = upgrade
            if upgrade:
                self.weapon_upgrades[base] = max(self.weapon_upgrades.get(base, 0), upgrade)
            self.inventory[key] = self.inventory.get(key, 0) + max(1, int(count))
            return
        if base in ARMORS or base in SHIELDS:
            # Armour only ever lands in the backpack: equipping is an explicit
            # player choice, so a drop never replaces the worn kit.
            if upgrade:
                self.armor_upgrades[key] = upgrade
            self.inventory[key] = self.inventory.get(key, 0) + max(1, int(count))
            return
        self.inventory[key] = self.inventory.get(key, 0) + count

    def item_count(self, key: str) -> int:
        return self.inventory.get(key, 0)

    def remove_item(self, key: str, count: int = 1) -> bool:
        """Remove ``count`` copies from the backpack (used when dropping)."""
        have = self.inventory.get(key, 0)
        count = max(1, int(count))
        if have < count:
            return False
        remaining = have - count
        if remaining:
            self.inventory[key] = remaining
        else:
            self.inventory.pop(key, None)
            if key in self.weapons and key != self.weapon_key:
                self.weapons.remove(key)
                self.weapon_upgrades.pop(key, None)
        if is_jewel(key):
            jewels.settle(self)
        return True

    # ----------------------------------------------------------------- hunger
    @property
    def hunger_state(self) -> str:
        if self.hunger < self.SATIATED_SECONDS:
            return "satiated"
        if self.hunger < self.SATIATED_SECONDS + self.HUNGRY_SECONDS:
            return "hungry"
        return "starving"

    @property
    def hunger_label(self) -> str:
        return {"satiated": "Jóllakott", "hungry": "Éhes",
                "starving": "ÉHEZŐ"}[self.hunger_state]

    def hunger_clock_text(self) -> str:
        """Time left in the current phase as m:ss (counts up when starving)."""
        if self.hunger_state == "satiated":
            seconds = max(0.0, self.SATIATED_SECONDS - self.hunger)
        elif self.hunger_state == "hungry":
            seconds = max(0.0, self.SATIATED_SECONDS + self.HUNGRY_SECONDS - self.hunger)
        else:
            seconds = self.hunger
        minutes, seconds = divmod(int(seconds), 60)
        return f"{minutes}:{seconds:02d}"

    def tick_hunger(self, dt: float) -> int:
        """Advance the clock; return starvation damage dealt by this tick.

        God Mode suspends the clock entirely: no hunger, no starvation and no
        satiety bookkeeping while the cheat is on.  Eating well also heals:
        the satiated phase regenerates 1 HP every 10-15 s and the hungry phase
        every 30-45 s.  Starving reverses it and drains 1 HP every 15-20 s.
        Regeneration never raises HP past max.
        """
        if self.godmode:
            self.hunger = 0.0
            self.starving_timer = 0.0
            self.regen_timer = 0.0
            return 0
        if dt <= 0:
            return 0
        self.hunger += dt * jewels.share(self, "hunger")
        state = self.hunger_state
        damage = 0
        if state == "starving":
            self.regen_timer = 0.0
            self.starving_timer += dt
            while self.starving_timer >= self.starving_interval:
                self.starving_timer -= self.starving_interval
                damage += self.STARVING_DAMAGE
                self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)
            return damage
        self.starving_timer = 0.0
        self.regen_timer += dt * jewels.share(self, "regen")
        window = self.SATIATED_REGEN if state == "satiated" else self.HUNGRY_REGEN
        while self.regen_timer >= self.regen_interval:
                self.regen_timer -= self.regen_interval
                if self.alive and self.hp < self.max_hp:
                    before = self.hp
                    self.hp = min(self.max_hp, self.hp + 1)
                    if self.hp > before:
                        self.regen_heal_events.append(self.hp - before)
                self.regen_interval = random.uniform(*window)
        return 0

    def feed(self, satiety: float = 300.0) -> None:
        """Eat: subtract ``satiety`` seconds from the hunger clock.

        Meals stack instead of resetting: ten loaves (10 x 30 s) roll the
        clock back the full five minutes, meat is worth 120 s and berries
        60 s.  The clock can never drop below 0, which is exactly the 5:00
        (300 s) satiety cap, and a meal always clears starvation.
        """
        satiety = max(0.0, float(satiety))
        self.hunger = max(0.0, self.hunger - satiety)
        self.starving_timer = 0.0
        self.regen_timer = 0.0
        self.regen_interval = random.uniform(*self.SATIATED_REGEN)
        self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)

    def consume(self, key: str) -> bool:
        if self.inventory.get(key, 0) <= 0:
            return False
        self.inventory[key] -= 1
        if self.inventory[key] <= 0:
            del self.inventory[key]
        return True

    def consume_thrown_weapon(self, key: str) -> bool:
        """Remove one hurled weapon from the pack at the moment of the throw.

        If that was the last copy of the currently held weapon the hero
        switches to another carried weapon (or to bare hands), so the item
        really leaves the hand and nothing ends up wielding a phantom copy.
        """
        if not self.consume(key):
            return False
        if self.weapon_key == key and self.item_count(key) <= 0:
            replacement = next(
                (candidate for candidate in self.weapons
                 if candidate != key and self.item_count(candidate) > 0),
                "",
            )
            self.weapon_key = replacement
        if key in self.weapons and self.item_count(key) <= 0:
            self.weapons.remove(key)
            self.weapon_upgrades.pop(key, None)
        return True

    def heal(self, amount: int) -> int:
        before = self.hp
        self.hp = min(self.max_hp, self.hp + max(0, int(amount)))
        return self.hp - before

    # ------------------------------------------------------- delayed healing
    def queue_heal(self, delay: float, amount: int) -> None:
        """Schedule ``amount`` HP to be restored after ``delay`` seconds."""
        if amount > 0:
            self.heal_queue.append([max(0.0, float(delay)), int(amount)])

    def tick_heal_queue(self, dt: float) -> list[int]:
        """Advance pending heals; return the amounts that landed this tick."""
        landed: list[int] = []
        for entry in list(self.heal_queue):
            entry[0] -= dt
            if entry[0] <= 0:
                self.heal_queue.remove(entry)
                healed = self.heal(int(entry[1]))
                if healed:
                    landed.append(healed)
        return landed

    def cure(self, keys=("poison", "corrosion")) -> list[str]:
        removed = []
        for key in keys:
            if self.statuses.remove(key) is not None:
                removed.append(key)
        return removed

    # ------------------------------------------------------ identification
    def identify_potion(self, key: str) -> bool:
        """Remember a potion type for the rest of the run (False if known)."""
        base = split_upgrade(key)[0]
        if base in self.identified_potions:
            return False
        self.identified_potions.add(base)
        return True

    def identify_scroll(self, key: str) -> bool:
        base = split_upgrade(key)[0]
        if base in self.identified_scrolls:
            return False
        self.identified_scrolls.add(base)
        return True

    def knows_item(self, key: str) -> bool:
        base = split_upgrade(key)[0]
        if base in POTION_KEYS:
            return base in self.identified_potions
        if base in SCROLL_KEYS:
            return base in self.identified_scrolls
        return True

    def knows_enchantment(self, key: str | None) -> bool:
        """True when the gear has no enchantment or it has been discovered."""
        return enchantment_of(key) is None or visible_enchantment(key, self) is not None

    def reveal_enchantment(self, key: str) -> bool:
        """Equipping a piece uncovers its enchantment for the rest of the run."""
        if enchantment_of(key) is None:
            return False
        base = split_upgrade(key)[0]
        if base in self.known_enchantments:
            return False
        self.known_enchantments.add(base)
        return True

    def equip_block_reason(self, key: str) -> str:
        """Cursed gear cannot be swapped out until its curse is broken.

        A two-handed weapon fills both hands, so it can never share the hero
        with a shield: the shield must be put away first, and a shield cannot
        be taken up while a two-handed weapon is held.
        """
        base, _level = split_upgrade(key)
        if self.is_kensai and base in ARMORS:
            return "A Kensai nem hordhat páncélt vagy sisakot."
        if not self._path_allows(key):
            return ("A Mesterlövész csak lőfegyvert és egykezes közelharci "
                    "fegyvert viselhet.")
        if base in SHIELDS and weapon_is_two_handed(self.weapon_key) \
                and key != self.shield_key:
            return "Kétkezes fegyver - előbb tedd le a pajzsot."
        if base in WEAPONS and weapon_is_two_handed(key) and self.shield_key \
                and is_cursed(self.shield_key):
            # A clean shield goes onto the back by itself (see ``equip``); only
            # the curse can keep the second hand shut.
            return (f"{SHIELDS[self.gear_base(self.shield_key)].name}: átok - "
                    "kétkezes fegyver nem vehető fel.")
        if base in WEAPONS and key != self.weapon_key \
                and is_cursed(self.weapon_key):
            return f"{WEAPONS[self.gear_base(self.weapon_key)].name}: átok - nem cserélhető."
        if base in ARMORS and ARMORS[base].slot == "helm":
            if key != self.helm_key and self.helm_key \
                    and is_cursed(self.helm_key):
                return f"{ARMORS[self.gear_base(self.helm_key)].name}: átok - nem vehető le."
        elif base in ARMORS and key != self.armor_key \
                and is_cursed(self.armor_key):
            return f"{ARMORS[self.gear_base(self.armor_key)].name}: átok - nem vehető le."
        if base in SHIELDS and key != self.shield_key \
                and is_cursed(self.shield_key):
            return f"{SHIELDS[self.gear_base(self.shield_key)].name}: átok - nem vehető le."
        return ""

    def _path_allows(self, key: str) -> bool:
        return self.hero_class != "mesterlovesz" or class_talents.sniper_allows(key)

    def thrown_max(self, key: str) -> int:
        """Hits a fresh copy of this throwing weapon can take."""
        weapon = WEAPONS.get(split_upgrade(key)[0])
        whole = max(1, int(getattr(weapon, "durability", 1) or 1))
        return int(whole * class_talents.durability_factor(self, key))

    def stow_shield(self) -> str | None:
        """Put the worn shield on the back; returns the stowed key.

        A cursed shield clings to the arm: it cannot be stowed until the curse
        is broken, so ``None`` is returned and ``last_equip_error`` explains
        why.
        """
        key = self.shield_key
        if key and is_cursed(key):
            self.last_equip_error = (
                f"{SHIELDS[self.gear_base(key)].name}: átok - nem vehető le.")
            return None
        if key:
            self.shield_key = None
        return key

    def consume_guard(self, key: str) -> str:
        """Reason the hero cannot use this consumable right now (or "")."""
        item = CONSUMABLES.get(split_upgrade(key)[0])
        if item is None:
            return ""
        if getattr(self, "no_ability_cooldown", False):
            return ""
        if self.use_cooldown > 0.0 and split_upgrade(key)[0] not in NO_WAIT:
            return f"Használat: még {self.use_cooldown:.1f} mp."
        # The same food, potion or scroll may be used again and again: only the
        # shared 2 second wait keeps the hero from eating a whole loaf at once.
        return ""

    def note_consumed(self, key: str = "") -> None:
        """Start the 2 second cooldown after a consumable was used."""
        if key in NO_WAIT:
            return
        self.use_cooldown = 0.0 if getattr(self, "no_ability_cooldown", False) else 2.0

    # --------------------------------------------------- gear identification
    def init_run_appearances(self, seed) -> None:
        """Shuffle potion colours and scroll runes for this run."""
        from game.data.items import build_run_appearances
        self.potion_colors, self.scroll_runes = build_run_appearances(seed)

    def mark_gear_known(self, key: str) -> None:
        """Mark a piece as known (starter kit, shop ware or full identification)."""
        if item_is_equipment(key):
            self.known_gear.add(key)

    def item_metadata_complete(self, key: str | None) -> bool:
        """True when every hidden field of this item key is already revealed."""
        key = str(key or "")
        if not key:
            return True
        base = split_upgrade(key)[0]
        if base in POTION_KEYS:
            return base in self.identified_potions
        if base in SCROLL_KEYS:
            return base in self.identified_scrolls
        if not item_is_equipment(key):
            return True
        if not gear_curse_visible(key, self):
            return False
        if not self.gear_fully_identified(key):
            return False
        if enchantment_of(key) is not None and base not in self.known_enchantments:
            return False
        return True

    def reveal_gear_metadata(self, key: str) -> bool:
        """Reveal the name, upgrade, curse, enchantment and durability state."""
        if not item_is_equipment(key):
            return False
        changed = False
        for bucket in (self.known_gear, self.identified_gear,
                       self.equipped_gear_seen):
            if key not in bucket:
                bucket.add(key)
                changed = True
        base = split_upgrade(key)[0]
        if enchantment_of(key) is not None and base not in self.known_enchantments:
            self.known_enchantments.add(base)
            changed = True
        threshold = float(self.gear_id_threshold(key))
        if self.gear_walk.get(key, 0.0) < threshold:
            self.gear_walk[key] = threshold
            changed = True
        # Surface the remaining uses of thrown weapons as known durability.
        left, maximum = thrown_durability(key, self)
        if maximum > 0 and key not in self.thrown_uses:
            self.thrown_uses[key] = max(0, min(int(left), int(maximum)))
            changed = True
        return changed

    def reveal_item_metadata(self, key: str) -> bool:
        """Reveal every hidden field of one item key.

        Returns True when the item was not fully known before the call, so
        the debug 'experienced' command can report the newly identified
        count.  Works for potions, scrolls and all equipment suffixes
        (``+N``, ``!curseN`` and ``~enchant``).
        """
        key = str(key or "")
        if not key:
            return False
        was_hidden = not self.item_metadata_complete(key)
        base = split_upgrade(key)[0]
        if base in POTION_KEYS:
            self.identified_potions.add(base)
        elif base in SCROLL_KEYS:
            self.identified_scrolls.add(base)
        elif item_is_equipment(key):
            self.reveal_gear_metadata(key)
        self.examined_items.add(key)
        self.examined_items.add(base)
        return was_hidden

    def gear_fully_identified(self, key: str | None) -> bool:
        if not item_is_equipment(key or ""):
            return True
        return key in self.identified_gear or key in self.known_gear

    def gear_id_threshold(self, key: str) -> int:
        """Stable walked-block threshold for one piece of gear."""
        if key not in self.gear_id_thresholds:
            span = GEAR_ID_MAX_STEPS - GEAR_ID_MIN_STEPS + 1
            h = zlib.crc32(f"{self.hero_class}:{key}".encode("utf-8"))
            self.gear_id_thresholds[key] = GEAR_ID_MIN_STEPS + int(h % span)
        return self.gear_id_thresholds[key]

    def reveal_gear_on_equip(self, key: str) -> None:
        """Equipping a piece reveals its curse (red/blue) and starts its walk."""
        if not item_is_equipment(key):
            return
        self.equipped_gear_seen.add(key)
        self.gear_walk.setdefault(key, 0.0)

    def _carry_gear_knowledge(self, old_key: str, new_key: str) -> None:
        """Keep identification state when a piece gets a new exact key.

        A Scroll of Upgrade (or a curse change) rewrites ``sword+1`` into
        ``sword+2``.  The new key must inherit the old key's known/identified
        flags, the walked-block progress and the stable threshold, or the
        backpack would forget every detail right after the upgrade.
        """
        if not old_key or not new_key or old_key == new_key:
            return
        if not item_is_equipment(new_key):
            return
        for bucket in (self.known_gear, self.identified_gear,
                       self.equipped_gear_seen):
            if old_key in bucket:
                bucket.add(new_key)
        if old_key in self.gear_walk:
            self.gear_walk[new_key] = max(self.gear_walk.get(new_key, 0.0),
                                          float(self.gear_walk[old_key]))
        if old_key in self.gear_id_thresholds:
            self.gear_id_thresholds.setdefault(
                new_key, self.gear_id_thresholds[old_key])

    def tick_gear_identification(self, blocks: float) -> None:
        """Count walked blocks for worn/held gear; identify at the threshold."""
        if blocks <= 0.0:
            return
        for key in {self.weapon_key, self.armor_key, self.helm_key,
                    self.shield_key, self.ring_key_1, self.ring_key_2}:
            if not key or not item_is_equipment(key):
                continue
            if self.gear_fully_identified(key):
                continue
            self.gear_walk[key] = self.gear_walk.get(key, 0.0) \
                + float(blocks) * class_talents.gear_id_rate(self, key)
            if self.gear_walk[key] >= self.gear_id_threshold(key):
                self.identify_gear(key)

    def identify_gear(self, key: str) -> None:
        """The hero now knows everything about this piece."""
        self.identified_gear.add(key)
        self.reveal_enchantment(key)
        self.gear_id_events.append(key)

    def take_gear_id_events(self) -> list[str]:
        events = list(self.gear_id_events)
        self.gear_id_events.clear()
        return events

    def equip(self, key: str) -> str:
        """Equip a piece; returns the equipped key or ``""`` when blocked."""
        self.last_equip_error = self.equip_block_reason(key)
        self.last_equip_note = ""
        if self.last_equip_error:
            return ""
        base, _level = split_upgrade(key)
        if is_jewel(key):
            return key if jewels.put_on(self, key) else ""
        if base in WEAPONS:
            if key not in self.weapons:
                self.weapons.append(key)
            self.inventory.setdefault(key, 1)
            if weapon_is_two_handed(key) and self.shield_key:
                # The second hand is needed, so a clean shield goes onto the
                # back without a click.  A cursed one never gets here: the
                # block reason above stops the attempt.
                stowed = self.stow_shield()
                if stowed:
                    self.last_equip_note = (
                        f"Pajzs levenve: {SHIELDS[self.gear_base(stowed)].name} "
                        "(kétkezes fegyver).")
            self.weapon_key = key
            self.reveal_enchantment(key)
            self.reveal_gear_on_equip(key)
        elif base in ARMORS:
            if ARMORS[base].slot == "helm":
                self.helm_key = key
            else:
                self.armor_key = key
            self.inventory.setdefault(key, 1)
            self.reveal_enchantment(key)
            self.reveal_gear_on_equip(key)
        elif base in SHIELDS:
            self.shield_key = key
            self.inventory.setdefault(key, 1)
            self.reveal_enchantment(key)
            self.reveal_gear_on_equip(key)
        return key

    def upgrade_wand(self, key: str) -> int:
        """Raise one wand by a level; it keeps its own rolled recharge time."""
        base, level = split_upgrade(key)
        if base not in WANDS or self.item_count(key) <= 0 or level >= MAX_UPGRADE:
            return 0
        new_key = upgraded_key(key, level + 1)
        self.consume(key)
        self.inventory[new_key] = self.inventory.get(new_key, 0) + 1
        left = self.wand_charge.pop(key, 0.0)
        if left > 0.0:
            self.wand_charge[new_key] = min(left, recharge_time(new_key))
        self.quick_slots = [new_key if slot == key and self.item_count(key) <= 0
                            else slot for slot in self.quick_slots]
        self.last_upgraded_key = new_key
        return level + 1

    def upgrade_ring(self, key: str) -> int:
        """Raise one ring by a level; a worn one stays on the finger."""
        base, level = split_upgrade(key)
        if base not in RINGS or self.item_count(key) <= 0 or level >= MAX_RING_UPGRADE:
            return 0
        new_key = with_tag(upgraded_key(key, level + 1), key)
        jewels.rekey(self, key, new_key)
        self.last_upgraded_key = new_key
        return level + 1

    def break_curse(self, key: str) -> tuple[str, int, int] | None:
        """Lift a curse: the -N penalty turns into a permanent +N upgrade.

        The freed piece is always taken off the hero and put back in the
        backpack, exactly as the scroll describes.  Returns
        ``(new_key, curse_level, upgrade_level)`` or ``None``.
        """
        base, upgrade = split_upgrade(key)
        curse = curse_level(key)
        if not curse:
            return None
        level = max(int(upgrade), int(curse))
        new_key = upgraded_key(base, level)
        enchant = enchantment_of(key)
        if enchant is not None:
            new_key = with_enchantment(new_key, enchant.key)
        new_key = with_tag(new_key, key)
        self._carry_gear_knowledge(key, new_key)
        # Move one copy: out of the cursed stack, into the cleansed stack.
        if self.inventory.get(key, 0) > 0:
            self.inventory[key] -= 1
            if self.inventory[key] <= 0:
                self.inventory.pop(key, None)
        self.inventory[new_key] = self.inventory.get(new_key, 0) + 1
        if base in WEAPONS:
            if key in self.weapons:
                self.weapons.remove(key)
            if new_key not in self.weapons:
                self.weapons.insert(0, new_key)
            self.weapon_upgrades[new_key] = level
            if self.weapon_key == key:
                fallback = next(
                    (candidate for candidate in self.weapons
                     if candidate != new_key and self.inventory.get(candidate, 0) > 0
                     and not is_cursed(candidate)), None)
                if fallback is None:
                    fallback = hero_class(self.hero_class).weapon
                    self.inventory[fallback] = self.inventory.get(fallback, 0) + 1
                    if fallback not in self.weapons:
                        self.weapons.append(fallback)
                self.weapon_key = fallback
        elif base in ARMORS:
            if ARMORS[base].slot == "helm":
                if self.helm_key == key:
                    self.helm_key = None
            elif self.armor_key == key:
                fallback = hero_class(self.hero_class).armor
                self.inventory[fallback] = max(1, self.inventory.get(fallback, 0))
                self.armor_key = fallback
        elif base in SHIELDS and self.shield_key == key:
            self.shield_key = None
        elif base in RINGS:
            for field in ("ring_key_1", "ring_key_2"):
                if getattr(self, field) == key:
                    setattr(self, field, None)
            jewels.settle(self)
        self.last_upgraded_key = new_key
        return new_key, curse, level

    def curse_worn_piece(self, level: int = 1) -> str:
        """Curse one worn or carried gear copy (Cursing Trap).

        The cursed copy replaces the clean stack key, so the penalty applies
        immediately and breaking the curse later restores it as a positive
        upgrade.  Returns the new key, or ``""`` when there is no gear left.
        """
        for attr in ("weapon_key", "armor_key", "shield_key", "helm_key"):
            key = getattr(self, attr, None)
            if not key or is_cursed(key) or self.item_count(key) <= 0:
                continue
            cursed = with_curse(key, max(1, level))
            if self.inventory.get(key, 0) > 0:
                self.inventory[key] -= 1
                if self.inventory[key] <= 0:
                    self.inventory.pop(key, None)
            self.inventory[cursed] = self.inventory.get(cursed, 0) + 1
            self._carry_gear_knowledge(key, cursed)
            if attr == "weapon_key":
                if key in self.weapons:
                    self.weapons.remove(key)
                if cursed not in self.weapons:
                    self.weapons.append(cursed)
                self.weapon_upgrades[cursed] = self.weapon_upgrades.get(
                    key, self.weapon_upgrade(key))
            setattr(self, attr, cursed)
            # The curse just clamped onto worn gear, so its -1/-2/-3 value is
            # visible at once (worn state, not a backpack pickup).
            self.reveal_gear_on_equip(cursed)
            return cursed
        for ring in (self.ring_key_1, self.ring_key_2):
            if ring and not is_cursed(ring):
                cursed = with_curse(ring, max(1, level))
                jewels.rekey(self, ring, cursed)
                self.reveal_gear_on_equip(cursed)
                return cursed
        # Nothing worn: the trap finds the first weapon or armour in the pack.
        for key in list(self.inventory):
            base = split_upgrade(key)[0]
            if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
                continue
            if is_cursed(key):
                continue
            cursed = with_curse(key, max(1, level))
            count = self.inventory.pop(key)
            self.inventory[cursed] = self.inventory.get(cursed, 0) + count
            self._carry_gear_knowledge(key, cursed)
            if key in self.weapons:
                self.weapons.remove(key)
                if cursed not in self.weapons:
                    self.weapons.append(cursed)
            if self.weapon_key == key:
                self.weapon_key = cursed
            if self.armor_key == key:
                self.armor_key = cursed
            if self.shield_key == key:
                self.shield_key = cursed
            if self.helm_key == key:
                self.helm_key = cursed
            return cursed
        return ""

    def swap_super_slots(self, first: int, second: int) -> bool:
        """Reorder two super ability slots and keep the quick bar in sync."""
        if first == second or not (0 <= first < len(self.super_slots)) \
                or not (0 <= second < len(self.super_slots)):
            return False
        a, b = self.super_slots[first], self.super_slots[second]
        self.super_slots[first], self.super_slots[second] = b, a
        for index, key in enumerate(self.quick_slots):
            if key == a:
                self.quick_slots[index] = b
            elif key == b:
                self.quick_slots[index] = a
        return True

    def set_quick_slot(self, index: int, key: str) -> bool:
        if not (0 <= index < len(self.quick_slots)):
            return False
        if key != "attack" and key not in self.abilities \
                and self.item_count(key) <= 0:
            return False
        self.quick_slots[index] = key
        return True

    # -------------------------------------------------------------- leveling
    def gain_xp(self, amount: int, roller: DiceRoller, log=None) -> bool:
        self.xp += max(0, int(amount))
        new_level = level_for_xp(self.xp)
        leveled = False
        while self.level < new_level:
            self.level += 1
            hp_gain = max(1, roller.roll(1, 10).total + self.stat_mod("CON"))
            self.max_hp += hp_gain
            self.hp += hp_gain
            self.max_stamina += self.STAMINA_PER_LEVEL
            self.stamina = min(self.max_stamina,
                               self.stamina + self.STAMINA_PER_LEVEL)
            self.thac0 = max(2, self.thac0 - 1)
            if self.level % 3 == 0:
                self.prof_bonus += 1
            # Kensai: levels 10, 15, 20, 25 and 30 grant one proficiency
            # point each (the mask itself already gave two points).
            if self.is_kensai and self.level in PROFICIENCY_LEVEL_STEPS:
                self.proficiency_points += 1
                self.proficiency_pending = True
                if log:
                    log.add(
                        f"Fegyver-járatosság: +1 pont ({self.level}. szint, {self.proficiency_points} szabad).",
                        "system",
                    )
            leveled = True
            if log:
                log.add(
                    f"Szintlépés: {self.level}. szint, +{hp_gain} HP, +{self.STAMINA_PER_LEVEL} stamina, THAC0 {self.thac0}.",
                    "system",
                )
        return leveled

    def set_level(self, level: int, roller: DiceRoller | None = None, log=None) -> None:
        """Command tab: any level from 1 to 30, up or down."""
        level = max(1, min(MAX_LEVEL, int(level)))
        if level > self.level:
            self.gain_xp(max(0, LEVEL_XP[level - 1] - self.xp), roller or DiceRoller(None), log)
            return
        self.xp = LEVEL_XP[level - 1]
        if level == self.level:
            return
        lost, base = self.level - level, hero_class(self.hero_class)
        # Nobody remembers the single rolls: life shrinks in proportion.
        grown = max(0, self.max_hp - self.jewel_hp - base.max_hp)
        self.max_hp -= round(grown * lost / (self.level - 1))
        self.hp = min(self.hp, self.max_hp)
        self.max_stamina -= self.STAMINA_PER_LEVEL * lost
        self.stamina = min(self.stamina, float(self.max_stamina))
        self.thac0 = max(2, base.thac0 - (level - 1))
        self.prof_bonus -= self.level // 3 - level // 3
        if self.is_kensai:
            unpaid = sum(level < step <= self.level for step in PROFICIENCY_LEVEL_STEPS)
            free = min(unpaid, self.proficiency_points)
            self.proficiency_points -= free
            for _ in range(unpaid - free):
                best = max(self.weapon_proficiency, key=self.weapon_proficiency.get, default=None)
                if best is None:
                    break
                self.weapon_proficiency[best] -= 1
                if self.weapon_proficiency[best] <= 0:
                    del self.weapon_proficiency[best]
            self.proficiency_pending = self.proficiency_points > 0
        self.level = level
        self._drop_unpaid_talents()

    # ---------------------------------------------------------- subclass path
    def switch_path(self, key: str) -> bool:
        """Command tab: the other path of the same class, as if chosen first."""
        parent = base_class_key(self.hero_class)
        if key not in SUBCLASSES or SUBCLASSES[key].parent != parent or key == self.hero_class:
            return False
        for talent in [name for name in self.talents if TALENTS[name].tier == SUBCLASS_TIER]:
            del self.talents[talent]
        # Undo what the old path has laid on the hero.
        self.proficiency_points, self.proficiency_pending = 0, False
        self.weapon_proficiency.clear()
        self.statuses.immune = frozenset()
        for effect in ("kai", "invisible"):
            self.statuses.remove(effect)
        self.t = TalentState()
        self.prep_time = self.momentum = self.momentum_idle = self.freerun_left = 0.0
        self.freerun_spent, self.cloak_active = 0, False
        self.pending = None
        self.hero_class = parent
        self.become_subclass(key)
        if self.is_kensai:
            # The points of the levels he already has.
            self.proficiency_points += sum(step <= self.level for step in PROFICIENCY_LEVEL_STEPS)
        return True

    def become_subclass(self, key: str) -> bool:
        """Take one of the class's two Tengu-mask paths (no way back)."""
        if key not in SUBCLASSES or SUBCLASSES[key].parent != self.hero_class:
            return False
        chosen = SUBCLASSES[key]
        self.hero_class = chosen.key
        self.class_name = chosen.name
        self.class_title = chosen.title
        self.accent_color = chosen.accent
        self.sprite = f"player_{chosen.parent or chosen.key}"
        # One ability gives way to the path's own; the bar stays as it is.
        self.refresh_abilities()
        self._apply_path_traits()
        if chosen.key == "mesterlovesz" and not self._path_allows(self.weapon_key):
            # What he may no longer hold goes to the backpack.
            self.weapon_key = next((key for key in self.weapons if self._path_allows(key)
                                    and self.item_count(key) > 0), "")
        if chosen.key == "kensai":
            # No armour, no helmet: both come off at once and stay in the bag.
            self.armor_key = ""
            self.helm_key = None
            self.proficiency_points += 2
            self.proficiency_pending = True
        self.reset_combo()
        return True

    def _apply_path_traits(self) -> None:
        if self.slow_immune:
            self.statuses.immune = frozenset(("slow", "chill", "root", "cripple"))
            for key in self.statuses.immune:
                self.statuses.remove(key)

    def next_level_xp(self) -> int | None:
        return xp_to_next_level(self.xp, self.level)

    # ------------------------------------------------------------- abilities
    def ability_ready(self, key: str) -> bool:
        if getattr(self, "no_ability_cooldown", False) \
                or (key == "aimed_shot" and self.t.special):
            return True
        return self.cooldowns.get(key, 0.0) <= 0.0

    def tick_cooldowns(self, dt: float) -> None:
        if getattr(self, "no_ability_cooldown", False):
            self.cooldowns.clear()
            self.wand_charge.clear()
            self.attack_cooldown = 0.0
            self.use_cooldown = 0.0
        else:
            rate = (2.0 if self.cooldown_rush > 0.0 else 1.0) * jewels.recharge_pace(self)
            self.wand_charge = {key: left - dt * rate for key, left in
                                self.wand_charge.items() if left > dt * rate}
            for key in list(self.cooldowns):
                self.cooldowns[key] = max(0.0, self.cooldowns[key] - dt * rate)
                if self.cooldowns[key] == 0.0:
                    del self.cooldowns[key]
            self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
            self.tick_use_cooldown(dt)
        if self.is_gladiator and self.combo_stacks > 0:
            self.combo_timer = max(0.0, self.combo_timer
                                   - dt * class_talents.decay_rate(self))
            if self.combo_timer <= 0.0:
                self.combo_stacks = 0

    def tick_use_cooldown(self, dt: float) -> None:
        """Count down the shared consumable wait.

        The wait is an anti-spam rule, not game time: it must keep running
        while a panel holds the world paused, otherwise using two scrolls
        would require closing and reopening the backpack.
        """
        self.use_cooldown = (0.0 if getattr(self, "no_ability_cooldown", False)
                             else max(0.0, self.use_cooldown - dt))

    def ability_remaining(self, key: str) -> float:
        if getattr(self, "no_ability_cooldown", False) \
                or (key == "aimed_shot" and self.t.special):
            return 0.0
        return self.cooldowns.get(key, 0.0)

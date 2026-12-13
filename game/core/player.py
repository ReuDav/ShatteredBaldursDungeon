"""The player character: stats, equipment, inventory, abilities, leveling."""

from __future__ import annotations

import random

from game.core.dice_and_rules import (
    BASE_AC,
    Dice,
    DiceRoller,
    ability_mod,
    dex_ac_bonus,
    effective_ac,
    level_for_xp,
    xp_to_next_level,
)
from game.core.entities import AttackStyle, Entity
from game.data.abilities import abilities_for_class
from game.data.classes import DEFAULT_CLASS, hero_class
from game.data.items import (
    ARMORS,
    CONSUMABLES,
    MAX_UPGRADE,
    POTION_KEYS,
    SCROLL_KEYS,
    SHIELDS,
    STARTER_INVENTORY,
    STARTER_WEAPONS,
    UNARMED,
    WEAPONS,
    GearRule,
    curse_level,
    enchantment_of,
    gear_bonuses,
    is_cursed,
    split_upgrade,
    upgraded_key,
    weapon_is_two_handed,
    with_curse,
    with_enchantment,
)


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
    DEBUFF_KEYS = ("poison", "bleed", "burn", "corrosion", "slow", "root",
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
        self.sprite = f"player_{chosen.key}"
        self.level = 1
        self.xp = 0
        self.gold = 0
        self.prof_bonus = 2
        self.weapons = list(chosen.weapons) or list(STARTER_WEAPONS)
        self.weapon_key = chosen.weapon
        self.armor_key = chosen.armor
        self.shield_key = chosen.shield
        self.inventory: dict[str, int] = dict(chosen.inventory)
        # Hunger clock (seconds since the last meal) and its two tickers.
        self.hunger = 0.0
        self.starving_timer = 0.0
        self.regen_timer = 0.0
        self.regen_interval = random.uniform(*self.SATIATED_REGEN)
        self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)
        self.misc_ac = 0
        # Sprint stamina and the floor keys collected from locked chests.
        self.max_stamina = (self.ROGUE_MAX_STAMINA if chosen.key == "zsivany"
                            else self.BASE_MAX_STAMINA)
        self.stamina = float(self.max_stamina)
        self.sprinting = False
        self.stamina_exhausted = False
        self.stamina_delay = 0.0
        # Food, potions and scrolls share one 2 second cooldown, whether they
        # are used from a quick slot or from the backpack.
        self.use_cooldown = 0.0
        # Hits left before a hurled weapon breaks, keyed by its exact item
        # key.  Missing entries start at the weapon's own durability.
        self.thrown_uses: dict[str, int] = {}
        # Typed GODMODE cheat: no damage, endless stamina, 999 damage dealt.
        self.godmode = False
        # Consumable knowledge is per run.  A potion/scroll stays unidentified
        # (unknown colour / rune name) until its first use reveals it.
        # The plain healing draught is common knowledge: every hero starts the
        # run already knowing what the red bottle does.
        self.identified_potions: set[str] = {"heal_potion"}
        self.identified_scrolls: set[str] = set()
        # Base keys of gear whose enchantment the hero has discovered by
        # equipping it.  Unknown enchantments hide their name in the backpack.
        self.known_enchantments: set[str] = set()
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
        # Weapon copies live in the inventory too, so a second poisoned dagger
        # stacks (x2) instead of vanishing.  ``weapons`` stays unique for the
        # swap/upgrade menus.
        for key in self.weapons:
            self.inventory.setdefault(key, 1)
        if self.armor_key:
            self.inventory.setdefault(self.armor_key, 1)
        if self.shield_key:
            self.inventory.setdefault(self.shield_key, 1)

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

    @property
    def weapon(self):
        return WEAPONS.get(self.gear_base(self.weapon_key), UNARMED)

    @property
    def armor(self):
        return ARMORS[self.gear_base(self.armor_key)]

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
        shield_mod = self.shield_ac_mod()
        if self.shield is not None:
            missing = max(0, self.shield_str_req() - int(self.stats.get("STR", 10)))
            shield_mod += min(3, missing)
        dex_bonus = dex_ac_bonus(self.stats["DEX"])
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
            "shield": shield_mod,
            "dex": -dex_bonus,
            "status": status_mod,
            "misc": self.misc_ac + enchant_mod,
            "gear": self.gear_bonus_total("ac"),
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
        if self.sprinting and base > 0.0 and self.stamina > 0.0:
            return base * self.SPRINT_MULTIPLIER
        return base

    def can_sprint(self) -> bool:
        if self.godmode:
            return self.alive and not self.statuses.stunned
        return (self.alive and not self.statuses.stunned
                and not self.stamina_exhausted and self.stamina > 0.5)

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
                           self.stamina + self.STAMINA_REGEN * dt)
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
        parts = self.ac_parts()
        return effective_ac(
            parts["base"],
            parts["armor"] + parts["shield"] + parts["misc"] + parts["gear"],
            -parts["dex"],
            parts["status"],
        )

    def ac_breakdown(self) -> str:
        parts = self.ac_parts()
        text = (
            f"AC {self.ac_eff} = 10 {parts['armor']:+d} páncél "
            f"{parts['shield']:+d} pajzs {parts['dex']:+d} ÜGY {parts['status']:+d} státusz"
        )
        if parts.get("gear"):
            text += f" {parts['gear']:+d} összhang"
        return text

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
        return AttackStyle(
            name=name,
            dice=self.upgraded_dice(),
            windup=weapon.windup,
            cooldown=weapon.cooldown,
            # Every curse point shortens the weapon's reach a little; the
            # heroic hand still keeps at least one tile of swing.
            reach=max(1.0, weapon.reach - min(0.2, 0.1 * curse)),
            ranged=weapon.ranged,
            projectile_speed=weapon.projectile_speed,
            hit_bonus=weapon.hit_bonus + upgrade - curse,
            damage_type=weapon.damage_type,
            status_key=weapon.status_key,
            color=weapon.color,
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
        weapon = WEAPONS.get(self.gear_base(key or self.weapon_key), UNARMED)
        bonus = self.weapon_upgrade(key)
        curse = self.weapon_curse(key)
        if not bonus and not curse:
            return weapon.dice
        return Dice(weapon.dice.count, weapon.dice.sides,
                    weapon.dice.bonus + bonus - curse)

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
        # The exact copy is the one being upgraded.  A plain ``sword`` and a
        # ``sword+2`` stay separate stacks and separate rows.
        old_key = key if key in self.inventory else base
        count = max(1, int(self.inventory.get(old_key, 1)))
        if old_key in self.inventory:
            self.inventory[old_key] = max(0, self.inventory[old_key] - 1)
            if self.inventory[old_key] <= 0:
                self.inventory.pop(old_key, None)
            if old_key in self.weapons and self.inventory.get(old_key, 0) <= 0:
                self.weapons.remove(old_key)
        self.inventory[new_key] = self.inventory.get(new_key, 0) + 1
        if new_key not in self.weapons:
            self.weapons.append(new_key)
        self.weapon_upgrades[new_key] = level
        self.weapon_upgrades[base] = max(self.weapon_upgrades.get(base, 0), level)
        if self.weapon_key == old_key or (old_key == base and self.weapon_key not in self.weapons):
            self.weapon_key = new_key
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
        """Upgrades also ease the strength requirement (one per two levels)."""
        base, level = split_upgrade(key or self.armor_key)
        armor = ARMORS.get(base)
        if armor is None:
            return 0
        return max(0, int(armor.str_req) - min(MAX_UPGRADE, max(0, level)) // 2)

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
        return max(0, int(shield.str_req) - min(MAX_UPGRADE, max(0, level)) // 2)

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
        old_key = key if key in self.inventory else base
        if old_key in self.inventory:
            self.inventory[old_key] = max(0, self.inventory[old_key] - 1)
            if self.inventory[old_key] <= 0:
                self.inventory.pop(old_key, None)
        self.inventory[new_key] = self.inventory.get(new_key, 0) + 1
        self.armor_upgrades[new_key] = level
        if self.armor_key == old_key:
            self.armor_key = new_key
        if self.shield_key == old_key:
            self.shield_key = new_key
        return level

    # -------------------------------------------------- weapon requirements
    def weapon_strength_penalty(self, key: str | None = None) -> int:
        """Attack penalty for wielding a weapon above the hero's STR.

        Heavy weapons stay usable at low STR, but every missing point costs
        -3 to hit: a STR 10 hero swinging a STR 15 broadsword fights at -15.
        """
        weapon = WEAPONS.get(self.gear_base(key or self.weapon_key))
        if weapon is None or not weapon.str_req:
            return 0
        missing = max(0, int(weapon.str_req) - int(self.stats.get("STR", 10)))
        return -3 * missing

    def weapon_meets_strength(self, key: str | None = None) -> bool:
        weapon = WEAPONS.get(self.gear_base(key or self.weapon_key))
        return weapon is None or int(self.stats.get("STR", 10)) >= int(weapon.str_req)

    def armor_strength_penalty(self, key: str | None = None) -> int:
        """AC penalty for wearing armour above the hero's strength."""
        missing = max(0, self.armor_str_req(key) - int(self.stats.get("STR", 10)))
        return min(4, missing)

    def armor_meets_strength(self, key: str | None = None) -> bool:
        return int(self.stats.get("STR", 10)) >= self.armor_str_req(key)

    def hit_mods(self) -> tuple[int, int, int]:
        return (ability_mod(self.stats["STR"]), self.prof_bonus,
                self.statuses.hit_bonus + self.weapon.hit_bonus
                + self.weapon_upgrade() - self.weapon_curse()
                + self.weapon_strength_penalty()
                + self.gear_bonus_total("hit"))

    def damage_bonus(self) -> int:
        enchant = enchantment_of(self.weapon_key)
        tempered = 1 if enchant is not None and enchant.key == "tempered" else 0
        return (ability_mod(self.stats["STR"]) + self.statuses.damage_bonus
                + self.gear_bonus_total("damage") + tempered)

    def crit_multiplier(self, base: int = 2) -> int:
        """Critical hits scale with raw strength (STR 18 -> x3)."""
        return max(1, int(base) + max(0, ability_mod(self.stats["STR"])) // 4)

    def swap_weapon(self) -> str:
        if is_cursed(self.weapon_key):
            # The cursed blade clings to the hand: break the curse first.
            self.last_equip_error = (f"{self.weapon.name} peng\u00e9j\u00e9re tapadt "
                                     "\u00e1tok nem engedi el\u0151h\u00fazni a m\u00e1sik fegyvert.")
            return self.weapon.name
        if len(self.weapons) < 2:
            return self.weapon.name
        index = self.weapons.index(self.weapon_key) if self.weapon_key in self.weapons else 0
        self.weapon_key = self.weapons[(index + 1) % len(self.weapons)]
        return self.weapon.name

    # ------------------------------------------------------------- inventory
    def add_item(self, key: str, count: int = 1) -> None:
        """Add copies of an item.  Upgraded gear keeps its own suffix key."""
        base, upgrade = split_upgrade(key)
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
        self.hunger += dt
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
        self.regen_timer += dt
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
        enchant = enchantment_of(key)
        if enchant is None:
            return True
        return split_upgrade(key or "")[0] in self.known_enchantments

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
        if base in SHIELDS and weapon_is_two_handed(self.weapon_key) \
                and key != self.shield_key:
            return ("Kétkezes fegyver van a kezedben - a pajzs nem fér el "
                    "mellette. Előbb válts egykezes fegyverre.")
        if base in WEAPONS and weapon_is_two_handed(key) and self.shield_key \
                and is_cursed(self.shield_key):
            # A clean shield goes onto the back by itself (see ``equip``); only
            # the curse can keep the second hand shut.
            return (f"{SHIELDS[self.gear_base(self.shield_key)].name} a kezedhez "
                    "nőtt - az átok nem engedi letenni, ezért a kétkezes fegyvert "
                    "sem tudod felvenni. Előbb törd meg a pajzs átkát.")
        if base in WEAPONS and key != self.weapon_key \
                and is_cursed(self.weapon_key):
            return (f"{WEAPONS[self.gear_base(self.weapon_key)].name} peng\u00e9j\u00e9re "
                    "tapadt \u00e1tok nem engedi elereszteni \u2013 el\u0151bb t\u00f6rd meg az \u00e1tkot.")
        if base in ARMORS and key != self.armor_key \
                and is_cursed(self.armor_key):
            return (f"{ARMORS[self.gear_base(self.armor_key)].name} r\u00e1d fesz\u00fclt \u2013 "
                    "az \u00e1tok nem engedi levenni.")
        if base in SHIELDS and key != self.shield_key \
                and is_cursed(self.shield_key):
            return (f"{SHIELDS[self.gear_base(self.shield_key)].name} a kezedhez "
                    "n\u0151tt \u2013 el\u0151bb t\u00f6rd meg az \u00e1tkot.")
        return ""

    def stow_shield(self) -> str | None:
        """Put the worn shield on the back; returns the stowed key."""
        key = self.shield_key
        if key:
            self.shield_key = None
        return key

    def consume_guard(self, key: str) -> str:
        """Reason the hero cannot use this consumable right now (or "")."""
        item = CONSUMABLES.get(split_upgrade(key)[0])
        if item is None:
            return ""
        if self.use_cooldown > 0.0:
            return (f"Még {self.use_cooldown:.1f} mp, mire újra "
                    "fogyaszthatsz valamit.")
        # The same food, potion or scroll may be used again and again: only the
        # shared 2 second wait keeps the hero from eating a whole loaf at once.
        return ""

    def note_consumed(self) -> None:
        """Start the 2 second cooldown after a consumable was used."""
        self.use_cooldown = 2.0

    def equip(self, key: str) -> str:
        """Equip a piece; returns the equipped key or ``""`` when blocked."""
        self.last_equip_error = self.equip_block_reason(key)
        self.last_equip_note = ""
        if self.last_equip_error:
            return ""
        base, _level = split_upgrade(key)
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
                        "A pajzs lekerült a kétkezes fegyver miatt: "
                        f"{SHIELDS[self.gear_base(stowed)].name}.")
            self.weapon_key = key
            self.reveal_enchantment(key)
        elif base in ARMORS:
            self.armor_key = key
            self.inventory.setdefault(key, 1)
            self.reveal_enchantment(key)
        elif base in SHIELDS:
            self.shield_key = key
            self.inventory.setdefault(key, 1)
            self.reveal_enchantment(key)
        return key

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
                self.weapons.append(new_key)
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
            if self.armor_key == key:
                fallback = hero_class(self.hero_class).armor
                self.inventory[fallback] = max(1, self.inventory.get(fallback, 0))
                self.armor_key = fallback
        elif base in SHIELDS and self.shield_key == key:
            self.shield_key = None
        return new_key, curse, level

    def curse_worn_piece(self, level: int = 1) -> str:
        """Curse one worn or carried gear copy (Cursing Trap).

        The cursed copy replaces the clean stack key, so the penalty applies
        immediately and breaking the curse later restores it as a positive
        upgrade.  Returns the new key, or ``""`` when there is no gear left.
        """
        for attr in ("weapon_key", "armor_key", "shield_key"):
            key = getattr(self, attr, None)
            if not key or is_cursed(key) or self.item_count(key) <= 0:
                continue
            cursed = with_curse(key, max(1, min(3, curse_level(key) + level)))
            if self.inventory.get(key, 0) > 0:
                self.inventory[key] -= 1
                if self.inventory[key] <= 0:
                    self.inventory.pop(key, None)
            self.inventory[cursed] = self.inventory.get(cursed, 0) + 1
            if attr == "weapon_key":
                if key in self.weapons:
                    self.weapons.remove(key)
                if cursed not in self.weapons:
                    self.weapons.append(cursed)
                self.weapon_upgrades[cursed] = self.weapon_upgrades.get(
                    key, self.weapon_upgrade(key))
            setattr(self, attr, cursed)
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
            leveled = True
            if log:
                log.add(
                    f"Szintlépés! {self.level}. szint: +{hp_gain} HP, "
                    f"+{self.STAMINA_PER_LEVEL} max stamina, THAC0 {self.thac0}, "
                    f"támadóbónusz {self.prof_bonus}.",
                    "system",
                )
        return leveled

    def next_level_xp(self) -> int | None:
        return xp_to_next_level(self.xp, self.level)

    # ------------------------------------------------------------- abilities
    def ability_ready(self, key: str) -> bool:
        return self.cooldowns.get(key, 0.0) <= 0.0

    def tick_cooldowns(self, dt: float) -> None:
        for key in list(self.cooldowns):
            self.cooldowns[key] = max(0.0, self.cooldowns[key] - dt)
            if self.cooldowns[key] == 0.0:
                del self.cooldowns[key]
        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
        self.tick_use_cooldown(dt)

    def tick_use_cooldown(self, dt: float) -> None:
        """Count down the shared consumable wait.

        The wait is an anti-spam rule, not game time: it must keep running
        while a panel holds the world paused, otherwise using two scrolls
        would require closing and reopening the backpack.
        """
        self.use_cooldown = max(0.0, self.use_cooldown - dt)

    def ability_remaining(self, key: str) -> float:
        return self.cooldowns.get(key, 0.0)

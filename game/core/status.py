"""Status effects (burning, acid corrosion, poison, stun, slow, root, ...).

Effects are plain data objects attached to entities.  The combat engine ticks
them and applies their damage; movement/AC/attack modifiers are queried by the
entity and the rules layer.
"""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass
class StatusEffect:
    key: str
    name: str
    duration: float
    ac_mod: int = 0               # + makes AC worse (descending AC)
    speed_mult: float = 1.0
    stunned: bool = False
    tick_damage: int = 0          # fixed hit points per tick
    tick_interval: float = 1.0
    damage_type: str = "necrotic"
    tags: frozenset[str] = frozenset()
    potency: int = 0
    color: tuple[int, int, int] = (200, 60, 60)
    remaining: float = 0.0
    tick_timer: float = 0.0

    def __post_init__(self) -> None:
        if self.remaining <= 0:
            self.remaining = self.duration
        if self.tags is None:
            self.tags = frozenset()

    def clone(self) -> "StatusEffect":
        return replace(self, remaining=self.duration, tick_timer=0.0)

    @property
    def expired(self) -> bool:
        return self.remaining <= 0

    @property
    def washable(self) -> bool:
        return "washable" in self.tags


# ---------------------------------------------------------------------------
# Effect factories.  Each call returns an independent instance.
# ---------------------------------------------------------------------------

def burning(duration: float = 4.0, damage: int = 2) -> StatusEffect:
    # Water puts the flames out: the washable tag is what lets a pool tile
    # extinguish a burning hero before the ten-second timer runs out.
    return StatusEffect("burn", "Égés", duration, tick_damage=damage, tick_interval=1.0,
                        damage_type="fire", tags=frozenset({"washable", "fire"}),
                        color=(232, 120, 40))


def corrosion(duration: float = 7.0, damage: int = 1) -> StatusEffect:
    # Goo's acid: damages and worsens AC.  Washing in water removes it.
    return StatusEffect("corrosion", "Maró nyálka", duration, ac_mod=2,
                        tick_damage=damage, tick_interval=1.0, damage_type="acid",
                        tags=frozenset({"washable", "acid"}), color=(130, 190, 60))


def poison(duration: float = 8.0, damage: int = 2) -> StatusEffect:
    return StatusEffect("poison", "Méreg", duration, tick_damage=damage, tick_interval=1.5,
                        damage_type="poison", tags=frozenset({"poison"}), color=(120, 160, 60))


def bleeding(duration: float = 4.0, damage: int = 2) -> StatusEffect:
    return StatusEffect("bleed", "Vérzés", duration, tick_damage=damage, tick_interval=1.0,
                        damage_type="bleed", color=(170, 30, 30))


def stunned(duration: float = 1.0) -> StatusEffect:
    return StatusEffect("stun", "Kábultság", duration, stunned=True, color=(230, 210, 120))


def slowed(duration: float = 4.0, multiplier: float = 0.5) -> StatusEffect:
    return StatusEffect("slow", "Lassulás", duration, speed_mult=multiplier, color=(110, 150, 200))


def crippled(duration: float = 12.0, multiplier: float = 0.45) -> StatusEffect:
    """Falling injury: the hero limps, moving at a fraction of the speed."""
    return StatusEffect("cripple", "Sántulás", duration, speed_mult=multiplier,
                        tags=frozenset({"debuff"}), color=(190, 130, 90))


def rooted(duration: float = 2.5) -> StatusEffect:
    return StatusEffect("root", "Legyökerezve", duration, speed_mult=0.0, color=(120, 90, 50))


def confused(duration: float = 7.0) -> StatusEffect:
    """Gas confusion: the world tilts, aim and footing suffer."""
    return StatusEffect("confusion", "Zavartság", duration, ac_mod=1,
                        speed_mult=0.72, tags=frozenset({"debuff"}),
                        color=(186, 154, 230))


def blinded(duration: float = 4.0) -> StatusEffect:
    return StatusEffect("blind", "Vakság", duration, ac_mod=3, color=(90, 90, 110))


#: The hero is never shut in ice for longer than this, and the cold always
#: announces itself first.
CHILL_SECONDS, HERO_FREEZE_SECONDS, THAW_SECONDS = 2.0, 4.0, 4.0
HERO_FREEZE_LIMIT = 5.0


def chilled(duration: float = CHILL_SECONDS, potency: int = 0) -> StatusEffect:
    """Numb with cold under falling snow; with ``potency`` it ends in ice."""
    return StatusEffect("chill", "Dermedés", duration, potency=potency, speed_mult=0.5,
                        tags=frozenset({"debuff"}), color=(176, 220, 246))


def frozen(duration: float = HERO_FREEZE_LIMIT) -> StatusEffect:
    """Icy paralysis: the hero turns glassy blue until the next blow lands."""
    return StatusEffect("freeze", "Fagyás", duration, stunned=True,
                        speed_mult=0.0, tags=frozenset({"freeze"}),
                        color=(150, 210, 240))


def shielded(duration: float = 8.0, ac_bonus: int = 2) -> StatusEffect:
    return StatusEffect("shield", "Hit pajzsa", duration, ac_mod=-ac_bonus, color=(110, 180, 210))


def blessed(duration: float = 10.0) -> StatusEffect:
    return StatusEffect("bless", "Áldás", duration, potency=1,
                        tags=frozenset({"buff"}), color=(220, 200, 120))


def weakened(duration: float = 6.0, potency: int = 1) -> StatusEffect:
    return StatusEffect("weaken", "Gyengülés", duration, potency=potency,
                        tags=frozenset({"debuff"}), color=(160, 130, 160))


def kai(duration: float = 10.0) -> StatusEffect:
    """Kensai Kai: the weapon burns red and deals its maximum damage."""
    return StatusEffect("kai", "Kai", duration, tags=frozenset({"buff"}),
                        color=(224, 48, 44))


def battle_cry(duration: float = 12.0, potency: int = 2) -> StatusEffect:
    """Fighter shout: +2 attack/damage and a small AC bonus."""
    return StatusEffect("battle_cry", "Csatakiáltás", duration, ac_mod=-1, potency=potency,
                        tags=frozenset({"buff"}), color=(232, 186, 104))


def marked(duration: float = 15.0, potency: int = 4) -> StatusEffect:
    """Hunter's Mark: easier to hit and takes extra damage from every hit."""
    return StatusEffect("marked", "Vadászjel", duration, ac_mod=3, potency=potency,
                        tags=frozenset({"debuff"}), color=(238, 158, 84))


def hasted(duration: float = 20.0, multiplier: float = 1.6) -> StatusEffect:
    """Potion of Haste: move faster for a while."""
    return StatusEffect("haste", "Sietés", duration, speed_mult=multiplier,
                        tags=frozenset({"buff"}), color=(238, 158, 76))


def invisible(duration: float = 15.0) -> StatusEffect:
    """Potion of Invisibility: monsters cannot track the hero."""
    return StatusEffect("invisible", "Láthatatlanság", duration,
                        tags=frozenset({"buff"}), color=(206, 222, 232))


def terrified(duration: float = 8.0) -> StatusEffect:
    """Scroll of Terror: the creature runs from the hero and cannot attack."""
    return StatusEffect("terror", "Rettegés", duration,
                        tags=frozenset({"debuff"}), color=(196, 120, 210))


def levitating(duration: float = 20.0) -> StatusEffect:
    """Potion of Levitation: walk over chasms and water."""
    return StatusEffect("levitate", "Levitáció", duration,
                        tags=frozenset({"buff"}), color=(196, 174, 232))


def mind_vision(duration: float = 20.0) -> StatusEffect:
    """Potion of Mind Vision: every living enemy is revealed."""
    return StatusEffect("mind_vision", "Elmevízió", duration,
                        tags=frozenset({"buff"}), color=(118, 216, 214))


def enchanted(duration: float = 20.0, potency: int = 3) -> StatusEffect:
    """Scroll of Enchantment: temporary weapon damage bonus."""
    return StatusEffect("enchant", "Bűbáj", duration, potency=potency,
                        tags=frozenset({"buff"}), color=(220, 176, 108))


def charmed(duration: float = 10.0) -> StatusEffect:
    """Succubus charm: the hero cannot land a melee blow on that demoness."""
    return StatusEffect("charm", "Elcsábítva", duration,
                        tags=frozenset({"debuff"}), color=(236, 120, 186))


def death_mark(duration: float = 6.0, potency: int = 25) -> StatusEffect:
    """Rogue talent: everything hurts this creature ``potency`` % more."""
    return StatusEffect("death_mark", "Halál jele", duration, potency=potency,
                        tags=frozenset({"debuff"}), color=(206, 62, 92))


def armor_break(duration: float = 6.0, stacks: int = 1) -> StatusEffect:
    """Harcos talent: every blow leaves the armour a little more dented."""
    return StatusEffect("armor_break", "Páncéltörés", duration, ac_mod=stacks,
                        tags=frozenset({"debuff"}), color=(214, 150, 92))


def bark(duration: float = 3.0, ac_bonus: int = 1) -> StatusEffect:
    """Kóborló talent: bark grows on the hero who treads down grass."""
    return StatusEffect("bark", "Kéregpáncél", duration, ac_mod=-ac_bonus,
                        tags=frozenset({"buff"}), color=(150, 116, 70))


def soul_mark(duration: float = 10.0) -> StatusEffect:
    """Warlock: whatever wounds this creature feeds its hunter."""
    return StatusEffect("soul_mark", "Lélekjel", duration,
                        tags=frozenset({"debuff"}), color=(178, 78, 206))


def hexed(duration: float = 8.0, potency: int = 15) -> StatusEffect:
    """Warlock: the creature hits ``potency`` % weaker."""
    return StatusEffect("hex", "Rontás", duration, potency=potency,
                        tags=frozenset({"debuff"}), color=(150, 74, 190))


def sniper_mark(duration: float = 4.0) -> StatusEffect:
    """Mesterlövész: may be spent on one special shot."""
    return StatusEffect("sniper_mark", "Mesterlövészjel", duration,
                        tags=frozenset({"debuff"}), color=(236, 92, 76))


def poison_ward(duration: float = 30.0) -> StatusEffect:
    """Antidote protection: poison saves are easier and poison damage is halved."""
    return StatusEffect("poison_ward", "Ellenméreg-védelem", duration,
                        tags=frozenset({"buff", "poison_ward"}),
                        color=(120, 200, 110))


def herb_healing(duration: float = 60.0) -> StatusEffect:
    """Sungrass: slow healing while standing still (game.core.plants)."""
    return StatusEffect("herb_heal", "Növényi gyógyulás", duration,
                        tags=frozenset({"buff"}), color=(96, 220, 90))


def herb_armor(duration: float = 30.0) -> StatusEffect:
    """Earthroot: ``remaining`` counts the armour points that are left."""
    return StatusEffect("herb_armor", "Gyökérpáncél", duration,
                        tags=frozenset({"buff"}), color=(170, 140, 92))


def time_bubble(duration: float = 6.0) -> StatusEffect:
    """Swiftthistle: the world stands still around the hero."""
    return StatusEffect("time_bubble", "Időbuborék", duration,
                        tags=frozenset({"buff"}), color=(240, 226, 70))


EFFECT_FACTORIES = {
    "herb_heal": herb_healing,
    "herb_armor": herb_armor,
    "time_bubble": time_bubble,
    "burn": burning,
    "corrosion": corrosion,
    "poison": poison,
    "bleed": bleeding,
    "stun": stunned,
    "slow": slowed,
    "root": rooted,
    "cripple": crippled,
    "blind": blinded,
    "chill": chilled,
    "freeze": frozen,
    "confusion": confused,
    "shield": shielded,
    "bless": blessed,
    "weaken": weakened,
    "battle_cry": battle_cry,
    "kai": kai,
    "marked": marked,
    "death_mark": death_mark,
    "armor_break": armor_break,
    "bark": bark,
    "soul_mark": soul_mark,
    "hex": hexed,
    "sniper_mark": sniper_mark,
    "poison_ward": poison_ward,
    "charm": charmed,
    "haste": hasted,
    "invisible": invisible,
    "terror": terrified,
    "levitate": levitating,
    "mind_vision": mind_vision,
    "enchant": enchanted,
}


def make_effect(key: str, **kwargs) -> StatusEffect:
    factory = EFFECT_FACTORIES.get(key)
    if factory is None:
        raise KeyError(f"unknown status effect: {key}")
    return factory(**kwargs)


class StatusSet:
    """Active effects on one entity, keyed by effect id (non-stacking)."""

    def __init__(self) -> None:
        self.effects: dict[str, StatusEffect] = {}
        # Keys that never take hold (the Freerunner cannot be slowed).
        self.immune: frozenset[str] = frozenset()

    def add(self, effect: StatusEffect) -> StatusEffect:
        clone = effect.clone()
        if clone.key in self.immune:
            return clone
        existing = self.effects.get(clone.key)
        if existing is not None:
            clone.remaining = max(existing.remaining, clone.remaining)
            clone.potency = max(existing.potency, clone.potency)
            clone.tick_timer = existing.tick_timer
        self.effects[clone.key] = clone
        return clone

    def remove(self, key: str) -> StatusEffect | None:
        return self.effects.pop(key, None)

    def has(self, key: str) -> bool:
        return key in self.effects

    def has_tag(self, tag: str) -> bool:
        return any(tag in effect.tags for effect in self.effects.values())

    def get(self, key: str) -> StatusEffect | None:
        return self.effects.get(key)

    def clear_washable(self) -> list[str]:
        removed = [key for key, effect in self.effects.items() if effect.washable]
        for key in removed:
            del self.effects[key]
        return removed

    def clear_all(self) -> None:
        self.effects.clear()

    def tick(self, dt: float) -> list[tuple[StatusEffect, int]]:
        """Advance all effects.  Returns ``(effect, damage)`` events."""
        events: list[tuple[StatusEffect, int]] = []
        expired: list[str] = []
        for key, effect in self.effects.items():
            effect.remaining -= dt
            if effect.tick_damage > 0:
                effect.tick_timer += dt
                while effect.tick_timer >= effect.tick_interval and effect.remaining > -1e-6:
                    events.append((effect, effect.tick_damage))
                    effect.tick_timer -= effect.tick_interval
            if effect.remaining <= 0:
                expired.append(key)
        for key in expired:
            del self.effects[key]
        return events

    # --- aggregate modifiers -------------------------------------------------
    @property
    def speed_multiplier(self) -> float:
        """Strongest slow times strongest boost (a haste used to be lost)."""
        factors = [effect.speed_mult for effect in self.effects.values()]
        return max(0.0, min([1.0, *factors]) * max([1.0, *factors]))

    @property
    def stunned(self) -> bool:
        return any(effect.stunned for effect in self.effects.values())

    @property
    def ac_mod(self) -> int:
        return sum(effect.ac_mod for effect in self.effects.values())

    @property
    def hit_bonus(self) -> int:
        return sum(effect.potency for effect in self.effects.values() if "buff" in effect.tags)

    @property
    def damage_bonus(self) -> int:
        return sum(effect.potency for effect in self.effects.values() if "buff" in effect.tags)

    def describe(self) -> list[str]:
        return [effect.name for effect in self.effects.values()]

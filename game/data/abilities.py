"""Class-specific abilities.

Every hero class has its own three abilities with their own names, cooldowns,
dice, stat scaling and combat effects.  The combat engine only reads the data
here (``Ability.kind`` decides the resolution), so adding a class ability never
touches the input, HUD or save code.

Kinds
-----
``strike``      melee strike, stat-scaled damage (optionally guaranteed crit)
``projectile``  ranged projectile, stat-scaled damage
``nova``        area burst around the caster
``chain``       jumps between up to ``max_targets`` nearby enemies
``trap``        delayed snare circle at the aimed point
``mark``        debuff on one visible target
``buff``        self buff (attack/damage/AC)
``smoke``       blind nearby enemies, short self evasion buff
``dash``        short teleport towards the aimed point

Rogue talents and subclasses (resolved in :mod:`game.core.talents`):
``roll``, ``knives``, ``decoy``, ``death_mark``, ``rush``, ``cloak``, ``freerun``
"""

from __future__ import annotations

from dataclasses import dataclass

from game.core.dice_and_rules import ability_mod


@dataclass(frozen=True)
class Ability:
    key: str
    name: str
    icon: str
    description: str
    kind: str
    cooldown: float
    windup: float = 0.3
    dice: tuple[int, int, int] = (1, 4, 0)
    reach: float = 1.9
    radius: float = 2.4
    scale: str = "STR"
    scale_mult: int = 1
    status_key: str | None = None
    status_duration: float = 1.2
    secondary_status: str | None = None
    secondary_duration: float = 1.0
    duration: float = 0.0
    ac_bonus: int = 0
    hit_bonus: int = 0
    crit: bool = False
    projectile_speed: float = 560.0
    damage_type: str = "physical"
    color: tuple[int, int, int] = (226, 200, 140)
    max_targets: int = 1
    power: float = 1.0              # weapon damage share or bonus of a talent


ABILITIES: dict[str, Ability] = {
    # ------------------------------------------------------------- Harcos
    "power_strike": Ability(
        key="power_strike", name="Erőteljes csapás", icon="strike", kind="strike",
        description=("Nagy, erőtől függő csapás, +2 találat, és minden találat "
                     "kritikus. 6 mp cooldown."),
        cooldown=6.0, windup=0.38, dice=(2, 8, 0), reach=2.0,
        scale="STR", scale_mult=2, hit_bonus=2, crit=True,
        color=(234, 198, 118),
    ),
    "shield_bash": Ability(
        key="shield_bash", name="Pajzslökés", icon="bash", kind="strike",
        description=("Pajzzsal előrelökés: 1,2 mp kábítás, és 6 mp-re -2 AC. "
                     "12 mp cooldown."),
        cooldown=12.0, windup=0.30, dice=(1, 6, 2), reach=1.9,
        scale="STR", scale_mult=1, hit_bonus=3, status_key="stun",
        status_duration=1.2, duration=6.0, ac_bonus=2,
        color=(188, 206, 224),
    ),
    "battle_cry": Ability(
        key="battle_cry", name="Csatakiáltás", icon="cry", kind="buff",
        description="Csatakiáltás: +2 támadás és sebzés, -1 AC 12 mp-re. 18 mp cooldown.",
        cooldown=18.0, windup=0.25, status_key="battle_cry",
        status_duration=12.0, ac_bonus=1, color=(232, 186, 104),
    ),
    "kai": Ability(
        key="kai", name="Kai", icon="kai", kind="buff",
        description=("Kai: 10 mp-ig a fegyvered vörösen izzik, és minden találat "
                     "a fegyvered sebzésének felső határát adja le. 75 mp cooldown."),
        cooldown=75.0, windup=0.10, status_key="kai",
        status_duration=10.0, color=(222, 44, 44),
    ),
    # ------------------------------------------------------------ Kóborló
    "aimed_shot": Ability(
        key="aimed_shot", name="Célzott lövés", icon="shot", kind="projectile",
        description=("Pontos távoli lövés (ügyességtől függő sebzés), +3 találat, "
                     "10 csempe. 5 mp cooldown."),
        cooldown=5.0, windup=0.35, dice=(2, 6, 2), reach=10.0,
        scale="DEX", scale_mult=1, hit_bonus=3, projectile_speed=760.0,
        damage_type="physical", color=(176, 210, 138),
    ),
    "snare_trap": Ability(
        key="snare_trap", name="Csapda", icon="trap", kind="trap",
        description=("Csapdát raksz a kijelölt pontra: 1 mp után sebzés és "
                     "2,5 mp gyökér a körben. 10 mp cooldown."),
        cooldown=10.0, windup=0.25, dice=(1, 4, 0), reach=9.0, radius=1.6,
        duration=1.0, status_key="root", status_duration=2.5,
        damage_type="physical", color=(176, 138, 78),
    ),
    "hunters_mark": Ability(
        key="hunters_mark", name="Vadászjel", icon="mark", kind="mark",
        description=("Megjelöl egy látott célpontot 15 mp-re: AC-ja +3 (könnyebb "
                     "eltalálni) és minden találat +4 sebzést kap. 14 mp cooldown."),
        cooldown=14.0, windup=0.30, reach=10.0, status_key="marked",
        status_duration=15.0, color=(238, 158, 84),
    ),
    # ------------------------------------------------------------ Varázsló
    "arcane_missile": Ability(
        key="arcane_missile", name="Varázslövedék", icon="missile", kind="projectile",
        description=("Mágikus lövedék (intelligenciától függő sebzés), +3 találat, "
                     "11 csempe, soha nem téveszt. 3,5 mp cooldown."),
        cooldown=3.5, windup=0.40, dice=(2, 6, 2), reach=11.0,
        scale="INT", scale_mult=2, hit_bonus=3, projectile_speed=540.0,
        damage_type="arcane", color=(178, 138, 238),
    ),
    "frost_nova": Ability(
        key="frost_nova", name="Fagyhullám", icon="frost", kind="nova",
        description=("Jeges robbanás a varázsló körül: hideg sebzés, 4 mp lassulás "
                     "és 1,2 mp gyökér. 9 mp cooldown."),
        cooldown=9.0, windup=0.45, dice=(2, 6, 2), radius=3.4,
        scale="INT", scale_mult=1, status_key="slow", status_duration=4.0,
        secondary_status="root", secondary_duration=1.2,
        damage_type="cold", color=(142, 204, 240),
    ),
    "chain_lightning": Ability(
        key="chain_lightning", name="Láncvillám", icon="chain", kind="chain",
        description=("Villám 3 közeli ellenfél között; az ügyesség-mentődobás "
                     "sikerével fél sebzés. 11 mp cooldown."),
        cooldown=11.0, windup=0.50, dice=(2, 6, 2), reach=9.5, radius=5.0,
        scale="INT", scale_mult=1, max_targets=3,
        damage_type="lightning", color=(146, 188, 250),
    ),
    # ------------------------------------------------------------- Zsivány
    "backstab": Ability(
        key="backstab", name="Orvtámadás", icon="backstab", kind="strike",
        description=("Orvtámadás: +4 találat, garantált kritikus és 4 mp vérzés. "
                     "7 mp cooldown."),
        cooldown=7.0, windup=0.20, dice=(3, 6, 0), reach=1.7,
        scale="DEX", scale_mult=1, hit_bonus=4, crit=True,
        status_key="bleed", status_duration=4.0, color=(206, 176, 150),
    ),
    "smoke_bomb": Ability(
        key="smoke_bomb", name="Füstbomba", icon="smoke", kind="smoke",
        description=("Füstbomba: 3,2 csempén belül 5 mp vakság (AC +3, megszakított "
                     "támadás), a zsivány 5 mp-re -2 AC. 14 mp cooldown."),
        cooldown=14.0, windup=0.20, radius=3.2, status_key="blind",
        status_duration=5.0, duration=5.0, ac_bonus=2, color=(150, 150, 158),
    ),
    "shadow_step": Ability(
        key="shadow_step", name="Árnyéklépés", icon="step", kind="dash",
        description="Árnyéklépés: legfeljebb 6 csempét lép át a kijelölt irányba. 9 mp cooldown.",
        cooldown=9.0, windup=0.12, reach=6.0, color=(132, 108, 168),
    ),
    # ---------------------------------------- Zsivány talents (skill tree)
    "roll": Ability(
        key="roll", name="Gurulás", icon="roll", kind="roll",
        description="Gurulás a mozgás irányába, közben nem sebezhető.",
        cooldown=9.0, windup=0.02, reach=2.5, duration=0.35,
        color=(170, 196, 214),
    ),
    "knife_fan": Ability(
        key="knife_fan", name="Késlegyező", icon="knives", kind="knives",
        description="Pengét dob több ellenfélre.",
        cooldown=12.0, windup=0.22, reach=6.0, scale="DEX", projectile_speed=720.0,
        max_targets=2, power=0.8, color=(210, 214, 226),
    ),
    "decoy": Ability(
        key="decoy", name="Hasonmás", icon="decoy", kind="decoy",
        description="Tükörképet idéz.",
        cooldown=40.0, windup=0.15, duration=10.0, color=(196, 212, 236),
    ),
    "death_mark": Ability(
        key="death_mark", name="Halál jele", icon="mark", kind="death_mark",
        description="A megjelölt ellenfél több sebzést kap.",
        cooldown=35.0, windup=0.15, reach=8.0, status_key="death_mark",
        status_duration=6.0, power=0.25, color=(206, 62, 92),
    ),
    # --------------------------------------------- Bérgyilkos / Szabadfutó
    "shadow_cloak": Ability(
        key="shadow_cloak", name="Árnyékköpeny", icon="cloak", kind="cloak",
        description=("Árnyékköpeny: legfeljebb 10 mp láthatatlanság, támadásra "
                     "megszakad. Közben készülsz a halálos csapásra. "
                     "30 mp várakozás a végétől."),
        cooldown=30.0, windup=0.10, duration=10.0, color=(110, 96, 150),
    ),
    "freerun": Ability(
        key="freerun", name="Szabadfutás", icon="freerun", kind="freerun",
        description=("Szabadfutás: elkölti a lendületet, pontonként 2 mp-ig 2x "
                     "sebesség és kitérés. Utána 10 + 4 x lendület mp várakozás."),
        cooldown=50.0, windup=0.02, color=(126, 206, 170),
    ),
    "blade_rush": Ability(
        key="blade_rush", name="Átsuhanás", icon="rush", kind="rush",
        description="Átfut az ellenfeleken, és megvágja őket.",
        cooldown=12.0, windup=0.10, reach=3.0, power=0.6, color=(226, 206, 150),
    ),
}

CLASS_ABILITIES: dict[str, tuple[str, ...]] = {
    "harcos": ("power_strike", "shield_bash", "battle_cry"),
    "koborlo": ("aimed_shot", "snare_trap", "hunters_mark"),
    "varazslo": ("arcane_missile", "frost_nova", "chain_lightning"),
    "zsivany": ("backstab", "smoke_bomb", "shadow_step"),
    # Tengu-maszkból lett Harcos utak (a 4 alapkaszt változatlan marad).
    "gladiator": ("power_strike", "shield_bash", "battle_cry"),
    "kensai": ("kai", "shield_bash", "battle_cry"),
    # Tengu-maszkból lett Zsivány utak.
    "bergyilkos": ("backstab", "shadow_cloak", "shadow_step"),
    "szabadfuto": ("backstab", "smoke_bomb", "freerun"),
}


def ability_damage_range(ability: Ability, stats: dict[str, int]) -> tuple[int, int]:
    """The actual damage band of an ability for the hero's current stats."""
    count, sides, bonus = ability.dice
    extra = ability_mod(int(stats.get(ability.scale, 10))) * ability.scale_mult
    low = max(1, count + bonus + extra)
    high = max(low, count * sides + bonus + extra)
    return low, high


def ability_damage_text(ability: Ability, stats: dict[str, int]) -> str:
    if ability.kind in ("buff", "smoke", "dash", "mark", "roll", "knives", "decoy",
                        "death_mark", "rush", "cloak", "freerun"):
        return ""
    low, high = ability_damage_range(ability, stats)
    return f"Sebzés: {low}–{high}"


def abilities_for_class(class_key: str | None) -> tuple[Ability, ...]:
    keys = CLASS_ABILITIES.get(class_key or "", CLASS_ABILITIES["harcos"])
    return tuple(ABILITIES[key] for key in keys)

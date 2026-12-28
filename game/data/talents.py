"""Skill tree data: talents, tiers and the point budget.

A hero earns one talent point on every level-up (levels 2-30).  The points of
levels 12, 15, ... 30 belong to the Tengu-mask subclass, all others to the
class tree, split into four tiers.  Earned points follow from the level alone,
so only the learned ranks are stored: older saves get their points too.

The numbers are described in ``docs/kepessegek``.  Classes without an entry in
``CLASS_TREES`` have no tree yet; their points simply wait.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from game.data.abilities import ABILITIES, Ability

SUBCLASS_LEVELS = (12, 15, 18, 21, 24, 27, 30)
TIER_LEVELS: dict[int, tuple[int, ...]] = {
    1: (2, 3, 4, 5, 6),
    2: (7, 8, 9, 10, 11),
    3: (13, 14, 16, 17, 19, 20),
    4: (22, 23, 25, 26, 28, 29),
}
SUBCLASS_TIER = 5


@dataclass(frozen=True)
class Talent:
    key: str
    name: str
    tier: int
    description: str
    ranks: tuple[str, ...]          # what each rank gives, for the panel
    active: bool = False            # also an entry of ``ABILITIES``
    cooldown: str = ""

    @property
    def max_rank(self) -> int:
        return len(self.ranks)


ZSIVANY_TREE: tuple[Talent, ...] = (
    Talent("cached_rations", "Eldugott elemózsia", 1,
           "A következő ládákban az eredeti zsákmány mellett úti élelmet is talál.",
           ("2 ládában úti élelem", "3 ládában úti élelem")),
    Talent("thiefs_intuition", "Tolvajösztön", 1,
           "Észreveszi a Mimicet a láda képében, és több aranyat talál.",
           ("Mimic 3 csempéről, +10% arany", "Mimic 6 csempéről, +20% arany")),
    Talent("sucker_punch", "Orvul ütés", 1,
           "Az első meglepetésszerű közelharci találat minden ellenfélen erősebb.",
           ("+1-2 sebzés", "+2 sebzés")),
    Talent("roll", "Gurulás", 1,
           "A mozgás irányába gurul, közben nem sebezhető. 15 állóképesség.",
           ("2,5 csempe, 0,35 mp védettség", "3 csempe, 0,5 mp védettség"),
           True, "9 / 7 mp"),
    Talent("protective_shadows", "Óvó árnyak", 2,
           "Láthatatlanul pajzspontot gyűjt.",
           ("2 mp-enként 1, legfeljebb 3", "1 mp-enként 1, legfeljebb 5")),
    Talent("mystical_meal", "Titokzatos étkezés", 2,
           "Evés után a képességek várakozása kétszer gyorsabban telik.",
           ("3 mp-ig", "5 mp-ig")),
    Talent("inscribed_stealth", "Beírt lopakodás", 2,
           "Tekercs olvasása után láthatatlanná válik; Fejlesztési tekercsnél "
           "kétszer annyi ideig.", ("3 mp", "5 mp")),
    Talent("silent_steps", "Nesztelen léptek", 2,
           "A még nem harcoló ellenfelek később veszik észre.",
           ("-30% észlelési táv", "-50% észlelési táv")),
    Talent("knife_fan", "Késlegyező", 2,
           "Több ellenfélre dob egyszerre pengét, 6 csempén belül.",
           ("2 célpont, 80% fegyversebzés", "3 célpont, 90% fegyversebzés"),
           True, "12 / 10 mp"),
    Talent("poisoner", "Méregkeverő", 3,
           "Közelharci találata eséllyel mérgez (10 sebzés 8 mp alatt).",
           ("20% esély", "30% esély", "40% esély")),
    Talent("quick_hands", "Gyors kezek", 3,
           "Rövidebb a fegyver várakozása és előkészülete.",
           ("-5% támadási idő", "-10% támadási idő", "-15% támadási idő")),
    Talent("keen_eye", "Kritikus szem", 3,
           "Nagyobb esély kritikus közelharci találatra.",
           ("+5% kritikus", "+10% kritikus", "+15% kritikus")),
    Talent("decoy", "Hasonmás", 3,
           "Tükörképet idéz, amely magára vonja az ellenfeleket (1 HP).",
           ("1 hasonmás, 10 mp", "1 hasonmás, 15 mp", "2 hasonmás, 15 mp"),
           True, "40 / 34 / 30 mp"),
    Talent("death_mark", "Halál jele", 4,
           "A megjelölt ellenfél több sebzést kap. Ha a jel alatt meghal, "
           "a várakozás feleződik.",
           ("+25% sebzés, 6 mp", "+35% sebzés, 6 mp", "+45% sebzés, 6 mp"),
           True, "35 / 30 / 25 mp"),
    Talent("ghost_form", "Szellemalak", 4,
           "30% életerő alá esve láthatatlanná válik, a vérzés és a méreg "
           "megszűnik.",
           ("2 mp, 90 mp várakozás", "3 mp, 75 mp várakozás",
            "4 mp, 60 mp várakozás")),
    Talent("thousand_blades", "Ezer penge", 4,
           "Rendszeres találatai megismétlődnek 40% sebzéssel.",
           ("minden 5. találat", "minden 4. találat", "minden 3. találat")),
)

BERGYILKOS_TREE: tuple[Talent, ...] = (
    Talent("enhanced_lethality", "Fokozott halálosság", SUBCLASS_TIER,
           "Magasabb a kivégzés életerő-küszöbe (alap: 3 / 10 / 20 / 50%).",
           ("4 / 13 / 27 / 67%", "5 / 17 / 33 / 83%", "6 / 20 / 40 / 100%")),
    Talent("assassins_reach", "A gyilkos karja", SUBCLASS_TIER,
           "Messzebbről villan a célponthoz (alap: 1 / 2 / 3 / 4 csempe).",
           ("1 / 3 / 4 / 6 csempe", "2 / 4 / 6 / 8 csempe",
            "2 / 5 / 7 / 10 csempe")),
    Talent("bounty_hunter", "Fejvadász", SUBCLASS_TIER,
           "A felkészült csapással megölt ellenfél gyakrabban ejt zsákmányt.",
           ("+2 / 4 / 8 / 16%", "+4 / 8 / 16 / 32%", "+6 / 12 / 24 / 48%")),
    Talent("vanish", "Nyomtalanul", SUBCLASS_TIER,
           "Felkészült csapással ölve rövidül az Árnyékköpeny várakozása.",
           ("-30% várakozás", "-50% várakozás", "-70% várakozás")),
)

SZABADFUTO_TREE: tuple[Talent, ...] = (
    Talent("evasive_armor", "Fürge páncél", SUBCLASS_TIER,
           "Szabadfutás közben a páncél igénye feletti Erő-pontonként nő a "
           "kitérés (legfeljebb 60%).",
           ("+1% / pont", "+2% / pont", "+3% / pont")),
    Talent("projectile_momentum", "Lövedéklendület", SUBCLASS_TIER,
           "Szabadfutás közben erősebbek és könnyebben találnak a dobófegyverek.",
           ("+15% sebzés, 1,5x találati kör", "+30% sebzés, 2x találati kör",
            "+45% sebzés, 2,5x találati kör")),
    Talent("speedy_stealth", "Gyors lopakodás", SUBCLASS_TIER,
           "Láthatatlanul jobban gyűlik a lendület; a fokozatok összeadódnak.",
           ("másodpercenként 2 lendület", "a szabadfutás ideje nem telik",
            "láthatatlanul mindig 2x sebesség")),
    Talent("blade_rush", "Átsuhanás", SUBCLASS_TIER,
           "Egyenesen átfut az ellenfeleken, és mindegyiket megvágja.",
           ("3 csempe, 60% fegyversebzés", "4 csempe, 80% fegyversebzés",
            "5 csempe, 100% fegyversebzés"), True, "12 / 10 / 8 mp"),
)

CLASS_TREES: dict[str, tuple[Talent, ...]] = {"zsivany": ZSIVANY_TREE}
SUBCLASS_TREES: dict[str, tuple[Talent, ...]] = {
    "bergyilkos": BERGYILKOS_TREE, "szabadfuto": SZABADFUTO_TREE}
TALENTS: dict[str, Talent] = {
    talent.key: talent
    for tree in (*CLASS_TREES.values(), *SUBCLASS_TREES.values())
    for talent in tree}

# Rank -> changed ability fields.
_ACTIVE_RANKS: dict[str, tuple[dict, ...]] = {
    "roll": (dict(cooldown=9.0, reach=2.5, duration=0.35),
             dict(cooldown=7.0, reach=3.0, duration=0.50)),
    "knife_fan": (dict(cooldown=12.0, max_targets=2, power=0.80),
                  dict(cooldown=10.0, max_targets=3, power=0.90)),
    "decoy": (dict(cooldown=40.0, max_targets=1, duration=10.0),
              dict(cooldown=34.0, max_targets=1, duration=15.0),
              dict(cooldown=30.0, max_targets=2, duration=15.0)),
    "death_mark": (dict(cooldown=35.0, power=0.25), dict(cooldown=30.0, power=0.35),
                   dict(cooldown=25.0, power=0.45)),
    "blade_rush": (dict(cooldown=12.0, reach=3.0, power=0.60),
                   dict(cooldown=10.0, reach=4.0, power=0.80),
                   dict(cooldown=8.0, reach=5.0, power=1.00)),
}


def class_tree(hero_class: str) -> tuple[Talent, ...]:
    from game.data.classes import base_class_key
    return CLASS_TREES.get(base_class_key(hero_class), ())


def subclass_tree(hero_class: str) -> tuple[Talent, ...]:
    return SUBCLASS_TREES.get(hero_class, ())


def available_talents(hero_class: str) -> tuple[Talent, ...]:
    return class_tree(hero_class) + subclass_tree(hero_class)


def earned_points(level: int, tier: int) -> int:
    """Points a hero of ``level`` has ever received for one tier."""
    levels = SUBCLASS_LEVELS if tier == SUBCLASS_TIER else TIER_LEVELS[tier]
    return sum(1 for step in levels if step <= int(level))


def tier_of_level(level: int) -> int:
    """Which tier the point of a level-up belongs to (0: none)."""
    if level in SUBCLASS_LEVELS:
        return SUBCLASS_TIER
    return next((tier for tier, levels in TIER_LEVELS.items() if level in levels), 0)


def ability_at_rank(key: str, rank: int) -> Ability:
    """The active talent's ability with the numbers of this rank."""
    steps = _ACTIVE_RANKS[key]
    talent = TALENTS[key]
    rank = max(1, min(len(steps), int(rank)))
    return replace(ABILITIES[key], **steps[rank - 1],
                   description=f"{talent.description} +{rank}: "
                               f"{talent.ranks[rank - 1]}.")

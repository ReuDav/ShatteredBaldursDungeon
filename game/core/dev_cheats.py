"""The tester's commands behind the command tab that change more than a number.

Each function takes the running game and answers with a line for the tab.
"""

from __future__ import annotations

import math

from game.config import TILE
from game.core import dev_search
from game.core.status import EFFECT_FACTORIES, make_effect
from game.core.world import CHASM, WALKABLE
from game.data.bestiary import TEMPLATES
from game.core import crown_powers
from game.data import crown
from game.data.classes import SUBCLASSES, base_class_key
from game.data.talents import SUBCLASS_TIER, TIER_LEVELS

PLACES = (("stairs", ("stairs", "lépcső le")), ("up", ("up", "lépcső fel")),
          ("shop", ("shop", "bolt")), ("boss", ("boss", "főellenfél")))
MAX_SPAWN = 20
#: Punishments that carry no "debuff" tag of their own.
BAD_EFFECTS = ("freeze", "chill", "cripple", "confusion", "terror", "charm", "bleed", "marked",
               "death_mark", "armor_break", "soul_mark", "hex", "sniper_mark")


# --- what can be named ---------------------------------------------------------
def monsters() -> list[tuple]:
    return [(key, (template.name, key)) for key, template in TEMPLATES.items()]


def effects() -> list[tuple]:
    return [(key, (make_effect(key).name, key)) for key in EFFECT_FACTORIES]


def paths(player) -> list[tuple]:
    if player is None:
        return []
    base = base_class_key(player.hero_class)
    return [(key, (path.name, key)) for key, path in SUBCLASSES.items() if path.parent == base]


def _unclear(what: str, names) -> str:
    if not names:
        return f"Nincs ilyen: {what}"
    return f"Többre is illik: {', '.join(names[:8])}{' …' if len(names) > 8 else ''}"


def _number(args) -> tuple[list, int | None]:
    if args and args[-1].isdigit():
        return args[:-1], int(args[-1])
    return args, None


# --- the hero ------------------------------------------------------------------
def set_level(game, value: int) -> str:
    player = game.player
    player.set_level(value, getattr(getattr(game, "engine", None), "roller", None),
                     getattr(game, "log", None))
    return (f"Szint: {player.level} · HP {player.hp}/{player.max_hp} · THAC0 {player.thac0} · "
            f"szabad képességpont: {player.usable_talent_points()}")


def points(game, args) -> str:
    usage = "Használat: points <db> [kör 1-5]   (5 = alkaszt)"
    if not args or not all(arg.isdigit() for arg in args) or len(args) > 2:
        return usage
    count, tiers = min(99, int(args[0])), (*TIER_LEVELS, SUBCLASS_TIER)
    if len(args) == 2:
        if int(args[1]) not in tiers:
            return usage
        tiers = (int(args[1]),)
    player = game.player
    for tier in tiers:
        player.bonus_points[tier] = player.bonus_points.get(tier, 0) + count
    free = ", ".join(f"{tier}. kör {player.talent_points(tier)}" for tier in tiers)
    return f"+{count} képességpont. Szabad: {free}"


def maxtree(game) -> str:
    learned = game.player.max_talents()
    answer = f"Kimaxolva: {learned} fokozat került a helyére."
    if game.player.hero_class not in SUBCLASSES:
        answer += " Alkaszt még nincs: subclass <név>"
    return answer


def crown_labels(player) -> list:
    return [(power.key, (power.name, power.key)) for power in crown.choices(player.hero_class)]


def wear_crown(game, args) -> str:
    """Any of the three powers, as often as one likes."""
    player = game.player
    known = crown_labels(player)
    names = ", ".join(labels[0] for _key, labels in known)
    if not args:
        return f"Használat: crown <név>   ({names})"
    key, others = dev_search.pick(" ".join(args), known)
    if key is None:
        return _unclear(" ".join(args), others) + f"   (választható: {names})"
    old, player.crown_power = player.crown_power, ""
    reason = crown_powers.refusal_to_wear(player)
    if reason:
        player.crown_power = old
        return reason
    player.add_item(crown.KEY)
    crown_powers.accept(player, key)
    return f"Korona: {crown.ALL[key].name}. A páncélod hősi páncél lett."


def subclass(game, args) -> str:
    player = game.player
    known = paths(player)
    names = ", ".join(labels[0] for _key, labels in known)
    if not args:
        return f"Használat: subclass <név>   ({names})"
    key, others = dev_search.pick(" ".join(args), known)
    if key is None:
        return _unclear(" ".join(args), others) + f"   (választható: {names})"
    if key == player.hero_class:
        return f"Már {player.class_name} vagy."
    engine = getattr(game, "engine", None)
    if engine is not None:
        # Whoever served the old path does not follow the new one.
        for ally in [e for e in engine.level.entities if getattr(e, "ally_kind", None) == "skeleton"]:
            engine.level.entities.remove(ally)
    player.switch_path(key)
    for name in ("quick_swap_slot", "super_slot_selected"):
        if hasattr(game, name):
            setattr(game, name, None)
    return (f"Alkaszt: {player.class_name}. Szabad alkasztpont: "
            f"{player.talent_points(SUBCLASS_TIER)}")


def heal(game) -> str:
    player = game.player
    removed = player.purge_debuffs()
    for key in BAD_EFFECTS:
        effect = player.statuses.remove(key)
        if effect is not None:
            removed.append(effect.name)
    player.hp, player.stamina = player.max_hp, float(player.max_stamina)
    player.stamina_exhausted, player.stamina_delay = False, 0.0
    return "Teljes gyógyulás." + (f" Elmúlt: {', '.join(dict.fromkeys(removed))}" if removed else "")


def give_amulet(game, args) -> str:
    """The amulet in the bag; a number sets how far its curse has grown."""
    from game.core import amulet
    player = game.player
    if args and not (args[0].isdigit() and int(args[0]) < len(amulet.STAGES)):
        return "Használat: amulet [0-3]   (0 zöld, 1 sárga, 2 narancs, 3 piros)"
    if player.item_count(amulet.KEY) <= 0:
        player.add_item(amulet.KEY)
    ascent = amulet.begin(player)
    if args:
        ascent.stage = int(args[0])
    game.final_boss_defeated = True         # the gate to the surface is open
    amulet.arrive(game.engine)
    return f"Nálad az Amulett, az átka {amulet.STAGES[ascent.stage].name}."


def ending(game) -> str:
    begin = getattr(game, "_begin_ending", None)
    if not callable(begin) or getattr(game, "is_dojo_mode", False):
        return "Itt nem érhető el."
    game.close_console()
    begin()
    return "Záró jelenet."


def effect(game, args) -> str:
    player = game.player
    if not args:
        return "Használat: effect <hatás> [mp]   vagy: effect clear"
    if args[0].lower() == "clear":
        player.statuses.clear_all()
        return "Minden hatás levéve."
    words, seconds = _number(args)
    key, others = dev_search.pick(" ".join(words), effects())
    if key is None:
        return _unclear(" ".join(words), others)
    engine = getattr(game, "engine", None)
    if key in player.statuses.immune:
        return f"{make_effect(key).name}: a hős immunis rá."
    if key == "freeze" and engine is not None:
        engine.freeze_hero(player, *([seconds] if seconds else []))
    else:
        player.statuses.add(make_effect(key, **({"duration": float(seconds)} if seconds else {})))
    laid = player.statuses.get(key)
    return f"{laid.name}: {laid.remaining:.0f} mp"


# --- the floor -----------------------------------------------------------------
def spawn(game, args) -> str:
    words, count = _number(args)
    if not words:
        return "Használat: spawn <ellenfél> [db]"
    key, others = dev_search.pick(" ".join(words), monsters())
    if key is None:
        return _unclear(" ".join(words), others)
    engine, made = getattr(game, "engine", None), 0
    if engine is None:
        return "Idézni csak pályán lehet."
    for _ in range(max(1, min(MAX_SPAWN, count or 1))):
        made += engine.spawn_near(key, game.player.x, game.player.y, 3.0, force_in_fov=True) is not None
    name = TEMPLATES[key].name
    return f"Megjelent: {name} x{made}" if made else f"{name} itt nem idézhető."


def kill(game, args) -> str:
    engine = getattr(game, "engine", None)
    if engine is None or getattr(game, "is_dojo_mode", False):
        return "Itt nincs kit megölni."
    if not args:
        return "Használat: kill <all | ellenfél>"
    player, wanted = game.player, " ".join(args)
    foes = [e for e in engine.level.entities if e.alive and e is not player and e.team == "enemy"
            and getattr(e, "ally_kind", None) is None]
    if dev_search.plain(wanted) not in ("all", "mind", "*"):
        foes = [e for e in foes if any(
            dev_search.rank(wanted, label) is not None
            for label in (e.name, getattr(e, "template_key", "") or e.name))]
        if not foes:
            return f"Nincs ilyen élő ellenfél a szinten: {wanted}"
    dead, left = 0, []
    for foe in foes:
        if getattr(foe, "boss_key", "") == "dm300" and callable(getattr(game, "debug_dm300", None)):
            game.debug_dm300("kill")        # his ending has an order of its own
        # A monk parries, a slime swallows most of it: strike until it falls.
        for _ in range(12):
            if not foe.alive:
                break
            engine.apply_damage(foe, 10 ** 7, "physical", player, show=False)
        if foe.alive and not getattr(foe, "is_boss", False):
            foe.hp, foe.alive = 0, False
            engine._on_death(foe, player)
        if foe.alive:
            left.append(foe.name)
        else:
            dead += 1
    return f"Megölve: {dead}" + (f" · most sebezhetetlen: {', '.join(left)}" if left else "")


def vision(game) -> str:
    """The whole floor on the map: rooms, loot, traps, secret doors, creatures."""
    level, engine = getattr(game, "level", None), getattr(game, "engine", None)
    if level is None:
        return "Nincs pálya."
    if level.secret_doors:
        level.open_secrets(list(level.secret_doors), engine)
    for trap in level.traps:
        trap.revealed = True
    for y in range(level.h):
        for x in range(level.w):
            if level.tile(x, y) in WALKABLE or level.tile(x, y) == CHASM or (x, y) in level.solid_props:
                level.explored.update((x + ox, y + oy) for ox in (-1, 0, 1) for oy in (-1, 0, 1)
                                      if level.in_bounds(x + ox, y + oy))
    level.explored_version += 1
    level.all_seen = True               # the minimap shows every creature here
    return f"A(z) {level.floor}. szint teljesen felfedezve."


def place(game, x: float, y: float) -> bool:
    """Put the hero down at once; False where nobody can stand."""
    level, player = game.level, game.player
    if not level.can_stand(x, y, player.radius):
        return False
    clear = getattr(game, "_clear_path", None)
    if callable(clear):
        clear()
    engine = getattr(game, "engine", None)
    if engine is not None:
        for px, py in ((player.x, player.y), (x, y)):
            engine.add_burst(px, py, (150, 190, 255), life=0.6, radius=1.3)
        engine.hero_moved = True
    player.x, player.y, player.z, player.pending = x, y, 0.0, None
    game._last_player_pos = (x, y)
    level.update_fov(x, y, force=True)
    renderer = getattr(game, "renderer", None)
    if renderer is not None:
        renderer.focus(player)
    return True


def teleport(game, args) -> str:
    level = getattr(game, "level", None)
    if level is None:
        return "Nincs pálya."
    if not args:
        game.teleport_mode = not getattr(game, "teleport_mode", False)
        return ("Teleport: BE - kattints a minimapra" if game.teleport_mode else "Teleport: KI")
    key, others = dev_search.pick(" ".join(args), PLACES)
    if key is None:
        return _unclear(" ".join(args), others) + "   (stairs, up, shop, boss)"
    if key == "shop":
        spot = tuple(level.shop["keeper"]) if getattr(level, "shop", None) else None
    elif key == "boss":
        boss = level.boss
        spot = (boss.x, boss.y) if boss is not None and boss.alive else None
    else:
        spot = level.stairs if key == "stairs" else level.stairs_up
    if spot is None:
        return "Ilyen hely nincs ezen a szinten."
    # Beside it, not on top: the stairs would take the hero away at once.
    rings = sorted(((ox, oy) for ox in range(-4, 5) for oy in range(-4, 5) if max(abs(ox), abs(oy)) >= 2),
                   key=lambda step: math.hypot(*step))
    tx, ty = int(spot[0] // TILE), int(spot[1] // TILE)
    for ox, oy in rings:
        x, y = (tx + ox + 0.5) * TILE, (ty + oy + 0.5) * TILE
        if level.has_los((x, y), spot) and place(game, x, y):
            return f"Odaléptél: {dict(PLACES)[key][1]}"
    return "Ott nincs hely megállni."

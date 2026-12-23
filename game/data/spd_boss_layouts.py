"""SPD 3.3.8 boss-floor reference layouts (100-seed analysis).

The maps are stored as compact coarse masks:
  W = wall, C = chasm (mapped to wall: boss halls never hold a chasm),
  B = bookshelf (solid wall), P = pillar, T = statue, D = door, A = water,
  G = grass/vegetation, S = entrance/exit marker, . = floor.

Depth 10/15/20/25 are the per-tile majority layouts of all 100 seed
maps in spd_analysis_output/maps. Depth 5 has no common grid between
seeds (many dimensions); its reference is the modal 38x31 group and
uses the MKZ-RVK-SCY map as representative. Generated floors match
these masks structurally (floor/water/wall/door/pillar masks).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BossLayoutSpec:
    floor: int
    boss_key: str
    reference: str
    rows: tuple[str, ...]
    start: tuple[int, int]
    stairs: tuple[int, int]
    boss_tile: tuple[int, int]
    arena: tuple[int, int, int, int]
    pylons: tuple[tuple[int, int], ...] = ()
    # DM-300's fixed metal gate (row '=' tiles) and the arena vents.
    gate: tuple[tuple[int, int], ...] = ()
    vents: tuple[tuple[int, int], ...] = ()

    @property
    def width(self) -> int:
        return len(self.rows[0])

    @property
    def height(self) -> int:
        return len(self.rows)


BOSS_LAYOUTS: dict[int, BossLayoutSpec] = {
    5: BossLayoutSpec(
        floor=5,
        boss_key="goo",
        reference="MKZ-RVK-SCY depth_05 (modal 38x31 representative)",
        rows=(
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWAAAAAAAWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWAAWWWAAWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWAAWSWAAWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWAA....AWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWAA....AWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWADAA....AWWWW",
            "WWWW...WWWWWWWWWWWWWWWWWGAWWWWWWWDWWWW",
            "WWWW.A.WWWWWWWWWWWWWWWWWGWWWWWWWW.WWWW",
            "WWWW.A...WWWWWWWWWWWWWWWDWWWWWWWW.WWWW",
            "WWWW.AAA.D....A.D...GG....WWWWWW..WWWW",
            "WWWW.....WWWWWAWWWWGGG.....WWWWW.WWWWW",
            "WWWWWWWWWWWWWWDWWWGGGGAA....WWWW.WWWWW",
            "WWWWWWWWWWWWW...WGGGGAAAAGG..WWWAWWWWW",
            "WWWWWWWWWWWWW.A.W.GGGAAAAGG..WWWDWWWWW",
            "WWWWWWWWWWWWW.AGW.GGGAAAAGGGGW....WWWW",
            "WWWWWWWWWWWWW.AGWWGGGGAAGGGG.D.AA.WWWW",
            "WWWWWWWWWWWWW.AGD..GGG..GGGWWWGA..WWWW",
            "WWWWWWWWWWWWW.AGWWWWGG..GGWWWWGA..WWWW",
            "WWWWWWWWWWWWW.GGWWWWWWWDWWWWWWGAA.WWWW",
            "WWWWWWWWWWWWWWDWWWWWWAAAWWWWWW....WWWW",
            "WWWWWWWWWWWWWWAWWWWADAWWWWWWWWWWDWWWWW",
            "WWWWWWWWWWWWWWAAAAAAWWWWWWWWW.....WWWW",
            "WWWWWWWWWWWWWWAAAS..WWWWWWWWW.....WWWW",
            "WWWWWWWWWWWWWWAAA...WWWWWWWWW.....WWWW",
            "WWWWWWWWWWWWWW......WWWWWWWWW.....WWWW",
            "WWWWWWWWWWWWWWGGGG..WWWWWWWWW.....WWWW",
            "WWWWWWWWWWWWWWGGGG..WWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
        ),
        start=(17, 24),
        stairs=(30, 4),
        boss_tile=(23, 14),
        arena=(18, 11, 15, 15),
    ),
    10: BossLayoutSpec(
        floor=10,
        boss_key="tengu",
        reference="100-seed coarse-majority consensus, 32x32",
        rows=(
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWW...WWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWW.S.WWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWW...WWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWW...WWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWDWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWW.WWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWW.WWWWWWWWWWWWWWWWWWWWW",
            "WWWWWW...W.W...WWWWWWWWWWWWWWWWW",
            "WWWWWW...W.W...WWWWWWWWWWWWWWWWW",
            "WWWWWW...D.D...WWWWWWWWWWWWWWWWW",
            "WWWWWW...W.W...WWWWWWWWWWWWWWWWW",
            "WWWWWW...W.W...WWWWWWWWWWWWWWWWW",
            "WWWWWWWWWW.WWWWWWWWWWWWWWWWWWWWW",
            "WWWWWW...W.W...WWWWWWWWWWWWWWWWW",
            "WWWWWW...W.W...WWWWWWWWWWWWWWWWW",
            "WWWWWW...D.D...WWWWWWWWWWWWWWWWW",
            "WWWWWW...W.W...WWWWWWWWWWWWWWWWW",
            "WWWWWW...W.W...WWWWWWWWWWWWWWWWW",
            "WWWWWWWWWW.WWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWW.WWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWDWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWW.......WWWWWWWWWWWWWWWWWW",
            "WWWWWWW.......WWWWWWWWWWWWWWWWWW",
            "WWWWWWW.......WWWWWWWWWWWWWWWWWW",
            "WWWWWWW.......WWWWWWWWWWWWWWWWWW",
            "WWWWWWW.......WWWWWWWWWWWWWWWWWW",
            "WWWWWWW.......WWWWWWWWWWWWWWWWWW",
            "WWWWWWW.......WWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
        ),
        start=(10, 4),
        stairs=(10, 29),
        boss_tile=(10, 27),
        arena=(3, 17, 15, 15),
    ),
    15: BossLayoutSpec(
        floor=15,
        boss_key="dm300",
        # Full-scale 33x42 CavesBossLevel reference rebuilt from all 100
        # depth_15 samples:
        #   * round 27-wide arena (ellipse Rect(5,14)-(28,37)) on (16,25),
        #   * the descending stairs / hero spawn at the exact geometric arena
        #     centre (16,25), clear sightlines in all four directions,
        #   * four 3x3 corner towers whose centres (4,13), (28,13), (4,37) and
        #     (28,37) anchor the four blue crystals,
        #   * the mirrored entrance cross structure around the centre,
        #   * a 5-wide north corridor (cols 14..18, rows 3..12) behind the
        #     5-wide metal gate row 13, ending in the 3x3 exit chamber,
        #   * the chasm band and the two solid region pilasters beside it.
        # Seeded water blobs, gold ore and exposed wires scatter over valid
        # floor tiles (see DungeonGenerator._dress_dm300_arena).
        reference="100-seed depth_15 majority + CavesBossLevel constants, 33x42",
        rows=(
            "WWWWWWWWWWWWWWW...WWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWW...WWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWW...WWWWWWWWWWWWWWW",
            "CCCCCCCCCWCCCC.....CCCCWCCCCCCCCC",
            "CCCCCCCCCWCCCC.....CCCCWCCCCCCCCC",
            "CCCCCCCCCWCCCC.....CCCCWCCCCCCCCC",
            "CCCCCCCCCWCCCC.....CCCCWCCCCCCCCC",
            "WWWWWWCCCWCCCC.....CCCCWCCCWWWWWW",
            "WWWWWWWWWWCCCC.....CCCCWWWWWWWWWW",
            "WWWWWWWWWWWWCC.....CCWWWWWWWWWWWW",
            "WWWWWWWWWWWWWC.....CWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWW.....WWWWWWWWWWWWWW",
            "WWW......WWWWW.....WWWWW......WWW",
            "WWW...WW..WWWW.....WWWW..WW...WWW",
            "WWW...WWW..WW.......WW..WWW...WWW",
            "WWW.WWWWWW.............WWWWWW.WWW",
            "WWW.WWWWW...............WWWWW.WWW",
            "WWW..WWW.................WWW..WWW",
            "WWWW..W...................W..WWWW",
            "WWWWW.......................WWWWW",
            "WWWWWW.......W.WWW.W.......WWWWWW",
            "WWWWWW......WW.WWW.WW......WWWWWW",
            "WWWWW......WW.......WW......WWWWW",
            "WWWWW.........WW.WW.........WWWWW",
            "WWWWW......WW.W...W.WW......WWWWW",
            "WWWWW......WW.......WW......WWWWW",
            "WWWWW......WW.W...W.WW......WWWWW",
            "WWWWW.........WW.WW.........WWWWW",
            "WWWWW......WW.......WW......WWWWW",
            "WWWWWW......WW.WWW.WW......WWWWWW",
            "WWWWWW.......W.WWW.W.......WWWWWW",
            "WWWWW.......................WWWWW",
            "WWWW..W...................W..WWWW",
            "WWW..WWW.................WWW..WWW",
            "WWW.WWWWW...............WWWWW.WWW",
            "WWW.WWWWWW.............WWWWWW.WWW",
            "WWW...WWW..WW.......WW..WWW...WWW",
            "WWW...WW..WWWWWWWWWWWWW..WW...WWW",
            "WWW......WWWWWWWWWWWWWWW......WWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
        ),
        start=(16, 25),
        stairs=(16, 1),
        boss_tile=(16, 18),
        arena=(3, 12, 27, 27),
        pylons=((4, 13), (28, 13), (4, 37), (28, 37)),
        gate=((14, 13), (15, 13), (16, 13), (17, 13), (18, 13)),
        vents=((16, 15), (16, 35), (7, 25), (25, 25)),
    ),
    20: BossLayoutSpec(
        floor=20,
        boss_key="dwarf_king",
        reference="100-seed coarse-majority consensus, 15x48",
        rows=(
            "CCCCCCCCCCCCCCC",
            "CCCCCCCCCCCCCCC",
            "CWWCCCCCCCCCWWC",
            "CWWCCCCCCCCCWWC",
            "CCCCCCCCCCCCCCC",
            "CCCCSSSSSSSCCCC",
            "CCCCSSSSSSSCCCC",
            "CWWCSSSSSSSCWWC",
            "CWWCSSSSSSSCWWC",
            "CCCC.......CCCC",
            "CCCC.......CCCC",
            "CCCC.......CCCC",
            "CWWC.P...P.CWWC",
            "CWWC.......CWWC",
            "CCCC.......CCCC",
            "CCCC.......CCCC",
            "CCCC.......CCCC",
            "CWWC.......CWWC",
            "CWWC.......CWWC",
            "CCCC.......CCCC",
            "CCCC.......CCCC",
            "CCCC.......CCCC",
            "WWWW.......WWWW",
            "WWWWW.....WWWWW",
            "WWWWWW...WWWWWW",
            "WWWWWWWDWWWWWWW",
            "WWWWWW...WWWWWW",
            "WWWWW.....WWWWW",
            "WWWW.......WWWW",
            "WWW.........WWW",
            "WW...........WW",
            "WW.PP.....PP.WW",
            "WW...........WW",
            "WWW.........WWW",
            "WWWW.......WWWW",
            "WWWWW.....WWWWW",
            "WWWWWW...WWWWWW",
            "WWWWWWWDWWWWWWW",
            "WWBBBB...BBBBWW",
            "WWB.........BWW",
            "WWB.B.P.P.B.BWW",
            "WWB.B.....B.BWW",
            "WWB.B.P.P.B.BWW",
            "WWB.B.....B.BWW",
            "WWB.B.PSP.B.BWW",
            "WWB.........BWW",
            "WWBBBBBBBBBBBWW",
            "WWWWWWWWWWWWWWW",
        ),
        start=(7, 44),
        stairs=(7, 6),
        boss_tile=(7, 32),
        arena=(0, 20, 17, 18),
    ),
    25: BossLayoutSpec(
        floor=25,
        # Final Demon Halls floor before the main boss: rebuilt from the
        # depth_25 HallsBossLevel maps as a normal progression floor. It has
        # no boss entity, no exit lock and no Yog-Dzewa trigger.
        boss_key="halls",
        reference="100-seed coarse-majority consensus, 32x32 (HallsBossLevel)",
        rows=(
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWW.....WWWWWWWWWWWWW",
            "WWWWWWWWW.WW.W.....WWWWWWWWWWWWW",
            "WWWWWWWWW...............WWWWWWWW",
            "WWWWWWWWW...............WWWWWWWW",
            "WWWWWWWWW...WWWWWWWWW...WWWWWWWW",
            "WWWWWWWWW...WWWWWWWWW...WWWWWWWW",
            "WWWW.........................WWW",
            "WWWW.........................WWW",
            "WWWW.........................WWW",
            "WWWW.........................WWW",
            "WWWW.........................WWW",
            "WWWW........WW.....WW........WWW",
            "WWWW........WW.....WW........WWW",
            "WWWW.........................WWW",
            "WWWW.........................WWW",
            "WWWW.........................WWW",
            "WWWW..WWW...............WWWWWWWW",
            "WWWWWWWWW...............WWWWWWWW",
            "WWWWWWWWW...............WWWWWWWW",
            "WWWWWWWWW...............WWWWWWWW",
            "WWWWWWWWWWWWWW.....W...WWWWWWWWW",
            "WWWWWWWWWWWWWW.....WWWWWWWWWWWWW",
            "WWWWWWWWWWWWWW..W..WWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
        ),
        start=(16, 25),
        stairs=(16, 10),
        boss_tile=(16, 15),
        arena=(4, 10, 25, 12),
    ),
}

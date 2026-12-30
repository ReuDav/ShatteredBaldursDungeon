"""Skill tree data: talents, tiers and the point budget.

A hero earns one talent point on every level-up (levels 2-30).  The points of
levels 12, 15, ... 30 belong to the Tengu-mask subclass, all others to the
class tree, split into four tiers.  Earned points follow from the level alone,
so only the learned ranks are stored: older saves get their points too.

The numbers are described in ``docs/kepessegek``.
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

HARCOS_TREE: tuple[Talent, ...] = (
    Talent("hearty_meal", "Kiadós étkezés", 1,
           "Evéskor többet gyógyul, ha az életereje legfeljebb 33%.",
           ("+4 HP", "+6 HP")),
    Talent("veterans_intuition", "Fegyvermester szeme", 1,
           "Gyorsabban azonosítja a viselt felszerelést.",
           ("fegyver 1,75x, páncél 2,5x gyorsabb", "fegyver 2,5x gyorsabb, páncél azonnal")),
    Talent("provoked_anger", "Dühös válasz", 1,
           "Ha a pajzsa kivéd egy csapást, vagy elfogy a pajzspontja, 6 mp-ig a következő találata erősebb.",
           ("+3 sebzés", "+5 sebzés")),
    Talent("charge", "Roham", 1,
           "Egyenes vonalban a célpontnak ront, és azonnal lesújt rá.",
           ("4 csempe, 100% fegyversebzés, 0,6 mp kábítás", "5 csempe, 125% fegyversebzés, 0,9 mp kábítás"),
           True, "14 / 12 mp"),
    Talent("iron_stomach", "Vasgyomor", 2,
           "Evés után 2 mp-ig alig sebezhető.",
           ("-75% elszenvedett sebzés", "sebezhetetlen")),
    Talent("liquid_willpower", "Folyékony akaraterő", 2,
           "Ital ivásakor pajzspontot kap; Erő és Tapasztalat italánál kétszer annyit.",
           ("6,5% max. HP pajzs", "10% max. HP pajzs")),
    Talent("lethal_momentum", "Halálos lendület", 2,
           "Közelharci ölés után eséllyel azonnal újra támadhat.",
           ("67% esély", "100% esély")),
    Talent("improvised_throw", "Rögtönzött dobás", 2,
           "Egy kevésbé értékes tárgyát az ellenfélhez vágja, és megvakítja. A tárgy a földön marad.",
           ("2 mp vakság", "3 mp vakság"),
           True, "50 mp"),
    Talent("ground_slam", "Földrengető csapás", 2,
           "A földre sújt: minden közeli ellenfelet megsebez és lelassít.",
           ("70% fegyversebzés, 1,5 mp lassulás", "90% fegyversebzés, 2 mp lassulás"),
           True, "16 / 14 mp"),
    Talent("hold_fast", "Szilárd állás", 3,
           "1 mp állás után jobb a védelme, és lassabban fogy a kombóideje és a pajzspontja.",
           ("-1 AC, 50%-kal lassabb fogyás", "-2 AC, 75%-kal lassabb fogyás", "-3 AC, nem fogy")),
    Talent("strongman", "Erős ember", 3,
           "Nő az Erő értéke (lefelé kerekítve).",
           ("+8% Erő", "+13% Erő", "+18% Erő")),
    Talent("warlord", "Hadvezér", 3,
           "Erősebb és hosszabb a Csatakiáltás.",
           ("+3 támadás és sebzés, 14 mp", "+3 támadás és sebzés, 16 mp", "+4 támadás és sebzés, 18 mp")),
    Talent("shield_wall", "Pajzsfal", 3,
           "Elölről kevesebb sebzést kap, de 0,6x sebességgel mozog. Pajzs nélkül a hatás fele jár.",
           ("3 mp, -50% sebzés", "4 mp, -60% sebzés", "5 mp, -70% sebzés"),
           True, "28 / 26 / 24 mp"),
    Talent("last_bastion", "Utolsó bástya", 4,
           "A halálos ütés 1 HP-n hagyja, és pajzspontot kap. Az Ankh előtt lép életbe.",
           ("15% max. HP pajzs, 240 mp várakozás", "25% max. HP pajzs, 200 mp várakozás", "35% max. HP pajzs, 160 mp várakozás")),
    Talent("armor_break", "Páncéltörés", 4,
           "Minden közelharci találat 6 mp-re rontja a célpont védelmét.",
           ("találatonként +1 AC, legfeljebb +2", "találatonként +1 AC, legfeljebb +3", "találatonként +1 AC, legfeljebb +4")),
    Talent("heroic_leap", "Hősi ugrás", 4,
           "Ellenfelek és szakadék fölött ugrik; földet éréskor 2,5 csempén belül sebez és kábít.",
           ("5 csempe, 120% fegyversebzés, 1 mp kábítás", "6 csempe, 150% fegyversebzés, 1,5 mp kábítás", "7 csempe, 180% fegyversebzés, 2 mp kábítás"),
           True, "40 / 36 / 32 mp"),
)

GLADIATOR_TREE: tuple[Talent, ...] = (
    Talent("bleeding_momentum", "Vérző lendület", SUBCLASS_TIER,
           "Ölés után hosszabb a kombó ablaka (alap: 7,5 mp).",
           ("15 mp", "22,5 mp", "30 mp")),
    Talent("lethal_defense", "Halálos védelem", SUBCLASS_TIER,
           "Kombóval ölve hamarabb visszatér a Pajzslökés, és pajzspontot kap.",
           ("-50% várakozás, 5% max. HP pajzs", "-75% várakozás, 10% max. HP pajzs", "azonnal kész, 15% max. HP pajzs")),
    Talent("enhanced_combo", "Fejlett kombók", SUBCLASS_TIER,
           "Három kombó új tulajdonságot kap; a fokozatok összeadódnak.",
           ("a Súlyos ütés 3 csempét lök", "a Hárítás -5 AC-t ad", "Földre sújtás, Zúzás, Kivégzés előtt ugrik (kombópont / 3 csempe)")),
    Talent("arena_king", "Aréna királya", SUBCLASS_TIER,
           "Rövid ideig minden találat 2 kombópontot ér.",
           ("8 mp", "10 mp", "12 mp"),
           True, "60 / 55 / 50 mp"),
)

KENSAI_TREE: tuple[Talent, ...] = (
    Talent("glowing_blade", "Izzó penge", SUBCLASS_TIER,
           "A Kai tovább tart, és hamarabb visszatér (alap: 10 / 75 mp).",
           ("12 mp, 68 mp várakozás", "14 mp, 61 mp várakozás", "16 mp, 54 mp várakozás")),
    Talent("sword_wind", "Kardszél", SUBCLASS_TIER,
           "6 csempe hosszú vágáshullám. Kai alatt ez is a legnagyobb sebzést adja.",
           ("80% fegyversebzés", "110% fegyversebzés", "140% fegyversebzés"),
           True, "14 / 12 / 10 mp"),
    Talent("flowing_stance", "Áramló állás", SUBCLASS_TIER,
           "Közelharci fegyverrel, pajzs nélkül jobban kitér.",
           ("-1 AC, 5% teljes kitérés", "-2 AC, 10% teljes kitérés", "-3 AC, 15% teljes kitérés")),
    Talent("first_strike", "Első csapás", SUBCLASS_TIER,
           "Minden ellenfélen az első találat erősebb.",
           ("+25% sebzés", "+50% sebzés", "+75% sebzés, biztos kritikus")),
)

VARAZSLO_TREE: tuple[Talent, ...] = (
    Talent("empowering_meal", "Erőt adó étkezés", 1,
           "Evés után a következő 3 sebző varázslat erősebb.",
           ("+2 sebzés", "+3 sebzés")),
    Talent("scholars_intuition", "Tudós ösztöne", 1,
           "Eséllyel azonnal felismeri a felvett ismeretlen tekercset.",
           ("33% esély", "66% esély")),
    Talent("lingering_magic", "Utózengő varázs", 1,
           "Varázslat után a következő közelharci találat erősebb.",
           ("+1-2 sebzés", "+2 sebzés")),
    Talent("spark_spray", "Szikraszórás", 1,
           "60 fokos kúpban tüzet szór maga elé, 4 csempére.",
           ("2d4 + INT tűz", "2d6 + INT tűz"),
           True, "9 / 8 mp"),
    Talent("backup_barrier", "Tartalék pajzs", 2,
           "Pajzspontot kap, ha mindhárom alapképessége várakozik (15 mp-enként egyszer).",
           ("3 + szint/3 pajzspont", "5 + szint/2 pajzspont")),
    Talent("energizing_meal", "Feltöltő étkezés", 2,
           "Evés után a várakozások kétszer gyorsabban telnek.",
           ("5 mp-ig", "8 mp-ig")),
    Talent("inscribed_power", "Beírt hatalom", 2,
           "Tekercs olvasása után erősebbek a varázslatai; Fejlesztési tekercsnél kétszer annyi.",
           ("2 varázslat, +25% sebzés", "3 varázslat, +25% sebzés")),
    Talent("arcane_vision", "Arkán látás", 2,
           "A varázslattal eltalált ellenfelet falon át is látja.",
           ("10 mp-ig", "15 mp-ig")),
    Talent("blink", "Villanás", 2,
           "Egy látott, szabad csempére teleportál.",
           ("4 csempe", "6 csempe"),
           True, "18 / 14 mp"),
    Talent("mana_shield", "Mana-pajzs", 3,
           "Pajzsponttá alakítja a varázserejét; cserébe az alapképességei legalább 4 mp-ig várakoznak.",
           ("12% max. HP pajzs", "18% max. HP pajzs", "24% max. HP pajzs"),
           True, "30 mp"),
    Talent("desperate_power", "Végső erő", 3,
           "30% életerő alatt erősebbek a varázslatai.",
           ("+15% varázssebzés", "+30% varázssebzés", "+45% varázssebzés")),
    Talent("elemental_master", "Elemi mester", 3,
           "A Varázslövedék, a Fagyhullám és a Láncvillám több kockával sebez.",
           ("+1d6 sebzés", "+2d6 sebzés", "+3d6 sebzés")),
    Talent("gravity_well", "Gravitációs örvény", 3,
           "Egy pontra húzza a környező ellenfeleket. Főellenfelet nem mozdít, csak sebez.",
           ("3 csempe, 1d6, 1 mp gyökér", "3,5 csempe, 2d6, 1,5 mp gyökér", "4 csempe, 3d6, 2 mp gyökér"),
           True, "24 / 22 / 20 mp"),
    Talent("spell_echo", "Varázsvisszhang", 4,
           "A sebző varázslat eséllyel ingyen megismétlődik fél erővel.",
           ("15% esély", "25% esély", "35% esély")),
    Talent("meteor", "Meteor", 4,
           "1,2 mp jelzés után 2,5 csempés körben becsapódik.",
           ("4d8 + 2x INT tűz", "6d8 + 2x INT tűz", "8d8 + 2x INT tűz"),
           True, "45 / 40 / 35 mp"),
    Talent("arcane_body", "Arkán test", 4,
           "Testét átjárja a mágia: erősebb varázslat, kevesebb elszenvedett sebzés.",
           ("+1 INT-módosító, -5% sebzés", "+2 INT-módosító, -10% sebzés", "+3 INT-módosító, -15% sebzés")),
)

NEKROMANTA_TREE: tuple[Talent, ...] = (
    Talent("bone_army", "Csonthad", SUBCLASS_TIER,
           "Nagyobb és szívósabb sereg (alap: 2 csontváz).",
           ("legfeljebb 3 csontváz", "legfeljebb 3 csontváz, +20% HP", "legfeljebb 4 csontváz, +20% HP")),
    Talent("soul_servants", "Lélekszolgák", SUBCLASS_TIER,
           "A hős vagy a csontvázai által megölt ellenfélből szellem kelhet: 20 mp-ig harcol, egyszerre legfeljebb 2.",
           ("13% esély", "27% esély", "40% esély")),
    Talent("dark_bond", "Sötét kötelék", SUBCLASS_TIER,
           "Minden csontvázat a hőshöz teleportál és meggyógyít.",
           ("25% max. HP gyógyítás", "35% max. HP gyógyítás", "45% max. HP gyógyítás"),
           True, "14 / 12 / 10 mp"),
    Talent("bone_blast", "Csontrobbanás", SUBCLASS_TIER,
           "Felrobbantja a célponthoz legközelebbi csontvázat: 2,5 csempén belül mindenkit sebez.",
           ("a csontváz max. HP-jának 30%-a", "a csontváz max. HP-jának 40%-a", "a csontváz max. HP-jának 50%-a"),
           True, "12 / 11 / 10 mp"),
)

WARLOCK_TREE: tuple[Talent, ...] = (
    Talent("soul_siphon", "Lélekszívó", SUBCLASS_TIER,
           "A saját varázslatai és a társai is életet szívnak a jelölt ellenfélből.",
           ("13% hatékonyság", "27% hatékonyság", "40% hatékonyság")),
    Talent("soul_eater", "Lélekfaló", SUBCLASS_TIER,
           "A jelölt ellenfél fizikai sebzése jóllakottságot ad; halálakor eséllyel működnek az evéshez kötött képességek.",
           ("0,33 mp/sebzés, 10% esély", "0,67 mp/sebzés, 20% esély", "1 mp/sebzés, 30% esély")),
    Talent("blood_pact", "Vérpaktum", SUBCLASS_TIER,
           "A jelenlegi életerejéből fizetve erősíti a következő 3 sebző varázslatát.",
           ("12% HP, +30% sebzés", "10% HP, +45% sebzés", "8% HP, +60% sebzés"),
           True, "25 / 22 / 20 mp"),
    Talent("hex", "Rontás", SUBCLASS_TIER,
           "8 mp-re elátkoz egy ellenfelet: gyengébben üt, 2 mp-enként sebződik, és lélekjelet kap.",
           ("-15% sebzés, 4x 1d4", "-25% sebzés, 4x 2d4", "-35% sebzés, 4x 3d4"),
           True, "18 / 16 / 14 mp"),
)

KOBORLO_TREE: tuple[Talent, ...] = (
    Talent("natures_bounty", "Természet kincse", 1,
           "A magas fűben erdei gyümölcsöt talál.",
           ("4 gyümölcs", "6 gyümölcs")),
    Talent("survivalists_intuition", "Túlélő ösztöne", 1,
           "Gyorsabban azonosítja a távolsági fegyvereket.",
           ("3x gyorsabb azonosítás", "azonosítás az első találatkor")),
    Talent("followup_strike", "Követő csapás", 1,
           "Távolsági találat után ugyanazon ellenfélen a következő közelharci csapás erősebb.",
           ("+2 sebzés", "+3 sebzés")),
    Talent("evasive_hop", "Kitérő szökkenés", 1,
           "Hátraugrik, és közben rálő a legközelebbi ellenfélre.",
           ("3 csempe, 60% fegyversebzés", "4 csempe, 80% fegyversebzés"),
           True, "12 / 10 mp"),
    Talent("natures_aid", "Természet segítsége", 2,
           "Fű letaposásakor kéregpáncélt kap.",
           ("-1 AC 3 mp-ig", "-2 AC 5 mp-ig")),
    Talent("invigorating_meal", "Élénkítő étkezés", 2,
           "Evés után sietést kap (1,6x sebesség).",
           ("3 mp", "5 mp")),
    Talent("durable_projectiles", "Tartós lövedék", 2,
           "A dobófegyverek tovább bírják.",
           ("+50% tartósság", "+75% tartósság")),
    Talent("heightened_senses", "Fokozott érzékek", 2,
           "Falon át is érzékeli a közeli ellenfeleket.",
           ("2 csempe", "3 csempe")),
    Talent("triple_shot", "Hármas lövés", 2,
           "Három lövedéket lő 20 fokos legyezőben.",
           ("lövedékenként 55% fegyversebzés", "lövedékenként 70% fegyversebzés"),
           True, "10 / 9 mp"),
    Talent("seer_shot", "Látó lövés", 3,
           "A földre lőtt nyíl belátást ad egy 3x3-as területre, a csapdákkal együtt.",
           ("5 mp", "10 mp", "15 mp"),
           True, "20 mp"),
    Talent("strong_string", "Erős húr", 3,
           "Íj, számszeríj és parittya nagyobbat sebez.",
           ("+8% sebzés", "+16% sebzés", "+24% sebzés")),
    Talent("born_hunter", "Született vadász", 3,
           "Erősebb a Vadászjel (alap: +4 sebzés), és a jelölt célpont halála csökkenti a várakozását.",
           ("+5 sebzés, -30% várakozás", "+6 sebzés, -60% várakozás", "+7 sebzés, azonnal újra használható")),
    Talent("thorn_net", "Tüskeháló", 3,
           "Tüskés csapdamező: sebez, gyökereztet, és 4 mp-ig véreztet.",
           ("2 csempe, 1d6, 2,5 mp gyökér", "2,4 csempe, 2d6, 3 mp gyökér", "2,8 csempe, 3d6, 3,5 mp gyökér"),
           True, "20 / 18 / 16 mp"),
    Talent("arrow_rain", "Nyílzápor", 4,
           "3 csempés körre 3 mp-ig nyilak hullanak (6 hullám).",
           ("hullámonként 45% fegyversebzés", "hullámonként 55% fegyversebzés", "hullámonként 65% fegyversebzés"),
           True, "45 / 40 / 36 mp"),
    Talent("piercing_shot", "Átütő lövés", 4,
           "Rendszeresen olyan lövést ad le, amely több, egy vonalban álló ellenfélen megy át.",
           ("minden 5. lövés, 2 ellenfél", "minden 4. lövés, 3 ellenfél", "minden 3. lövés, 4 ellenfél")),
    Talent("predator", "Ragadozó", 4,
           "35% életerő alatti ellenfél ellen erősebb, és feléjük gyorsabban mozog.",
           ("+15% sebzés, +10% sebesség", "+25% sebzés, +15% sebesség", "+35% sebzés, +20% sebesség")),
)

VADOR_TREE: tuple[Talent, ...] = (
    Talent("barkskin", "Kéregbőr", SUBCLASS_TIER,
           "Fűre lépve kéregpáncélt kap: minden fizikai találatból levon, és másodpercenként 1-gyel fogy.",
           ("0 - szint 10%-a", "0 - szint 20%-a", "0 - szint 30%-a")),
    Talent("shielding_dew", "Harmatpajzs", SUBCLASS_TIER,
           "Teljes életerőnél a harmatcsepp pajzspontot is ad.",
           ("legfeljebb 20% max. HP", "legfeljebb 40% max. HP", "legfeljebb 60% max. HP")),
    Talent("durable_tips", "Tartós hegyek", SUBCLASS_TIER,
           "A bevont, a gyújtó- és a curare dárdák tovább bírják.",
           ("2x tartósság", "3x tartósság", "4x tartósság")),
    Talent("forest_wrath", "Erdő haragja", SUBCLASS_TIER,
           "Fűben állva a távolsági találatai eséllyel gyökereztetnek és mérgeznek.",
           ("8 mp, 25% esély", "10 mp, 35% esély", "12 mp, 45% esély"),
           True, "45 / 40 / 35 mp"),
)

MESTERLOVESZ_TREE: tuple[Talent, ...] = (
    Talent("farsight", "Sasszem", SUBCLASS_TIER,
           "Messzebbre lát.",
           ("+25% látótáv", "+50% látótáv", "+75% látótáv")),
    Talent("shared_enchantment", "Közös bűbáj", SUBCLASS_TIER,
           "Az egykezes fegyver eséllyel a lőfegyver bűbáját is használja.",
           ("33% esély", "67% esély", "100% esély")),
    Talent("steady_breath", "Egyenletes légzés", SUBCLASS_TIER,
           "1 mp mozdulatlanság után pontosabb és erősebb a lövése.",
           ("+1 találat, +10% sebzés", "+2 találat, +20% sebzés", "+3 találat, +30% sebzés")),
    Talent("headshot", "Fejlövés", SUBCLASS_TIER,
           "1,5 mp célzás után biztosan találó lövés. Sebzéskor a célzás megszakad.",
           ("12 csempe, 250% fegyversebzés", "14 csempe, 300% fegyversebzés", "16 csempe, 350% fegyversebzés"),
           True, "40 / 35 / 30 mp"),
)

CLASS_TREES: dict[str, tuple[Talent, ...]] = {
    "harcos": HARCOS_TREE, "koborlo": KOBORLO_TREE,
    "varazslo": VARAZSLO_TREE, "zsivany": ZSIVANY_TREE}
SUBCLASS_TREES: dict[str, tuple[Talent, ...]] = {
    "gladiator": GLADIATOR_TREE, "kensai": KENSAI_TREE,
    "vador": VADOR_TREE, "mesterlovesz": MESTERLOVESZ_TREE,
    "nekromanta": NEKROMANTA_TREE, "warlock": WARLOCK_TREE,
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
    # Harcos
    "charge": (dict(cooldown=14.0, reach=4.0, power=1.0, status_duration=0.6),
               dict(cooldown=12.0, reach=5.0, power=1.25, status_duration=0.9)),
    "improvised_throw": (dict(status_duration=2.0), dict(status_duration=3.0)),
    "ground_slam": (dict(cooldown=16.0, power=0.70, status_duration=1.5),
                    dict(cooldown=14.0, power=0.90, status_duration=2.0)),
    "shield_wall": (dict(cooldown=28.0, duration=3.0, power=0.50),
                    dict(cooldown=26.0, duration=4.0, power=0.60),
                    dict(cooldown=24.0, duration=5.0, power=0.70)),
    "heroic_leap": (dict(cooldown=40.0, reach=5.0, power=1.2, status_duration=1.0),
                    dict(cooldown=36.0, reach=6.0, power=1.5, status_duration=1.5),
                    dict(cooldown=32.0, reach=7.0, power=1.8, status_duration=2.0)),
    "arena_king": (dict(cooldown=60.0, duration=8.0), dict(cooldown=55.0, duration=10.0),
                   dict(cooldown=50.0, duration=12.0)),
    "sword_wind": (dict(cooldown=14.0, power=0.8), dict(cooldown=12.0, power=1.1),
                   dict(cooldown=10.0, power=1.4)),
    # Varázsló
    "spark_spray": (dict(cooldown=9.0, dice=(2, 4, 0)), dict(cooldown=8.0, dice=(2, 6, 0))),
    "blink": (dict(cooldown=18.0, reach=4.0), dict(cooldown=14.0, reach=6.0)),
    "mana_shield": (dict(power=0.12), dict(power=0.18), dict(power=0.24)),
    "gravity_well": (dict(cooldown=24.0, radius=3.0, dice=(1, 6, 0), status_duration=1.0),
                     dict(cooldown=22.0, radius=3.5, dice=(2, 6, 0), status_duration=1.5),
                     dict(cooldown=20.0, radius=4.0, dice=(3, 6, 0), status_duration=2.0)),
    "meteor": (dict(cooldown=45.0, dice=(4, 8, 0)), dict(cooldown=40.0, dice=(6, 8, 0)),
               dict(cooldown=35.0, dice=(8, 8, 0))),
    "dark_bond": (dict(cooldown=14.0, power=0.25), dict(cooldown=12.0, power=0.35),
                  dict(cooldown=10.0, power=0.45)),
    "bone_blast": (dict(cooldown=12.0, power=0.30), dict(cooldown=11.0, power=0.40),
                   dict(cooldown=10.0, power=0.50)),
    "blood_pact": (dict(cooldown=25.0, power=0.30, potency=12),
                   dict(cooldown=22.0, power=0.45, potency=10),
                   dict(cooldown=20.0, power=0.60, potency=8)),
    "hex": (dict(cooldown=18.0, potency=15, dice=(1, 4, 0)),
            dict(cooldown=16.0, potency=25, dice=(2, 4, 0)),
            dict(cooldown=14.0, potency=35, dice=(3, 4, 0))),
    # Kóborló
    "evasive_hop": (dict(cooldown=12.0, reach=3.0, power=0.60),
                    dict(cooldown=10.0, reach=4.0, power=0.80)),
    "triple_shot": (dict(cooldown=10.0, power=0.55), dict(cooldown=9.0, power=0.70)),
    "seer_shot": (dict(duration=5.0), dict(duration=10.0), dict(duration=15.0)),
    "thorn_net": (dict(cooldown=20.0, radius=2.0, dice=(1, 6, 0), status_duration=2.5),
                  dict(cooldown=18.0, radius=2.4, dice=(2, 6, 0), status_duration=3.0),
                  dict(cooldown=16.0, radius=2.8, dice=(3, 6, 0), status_duration=3.5)),
    "arrow_rain": (dict(cooldown=45.0, power=0.45), dict(cooldown=40.0, power=0.55),
                   dict(cooldown=36.0, power=0.65)),
    "forest_wrath": (dict(cooldown=45.0, duration=8.0, power=0.25),
                     dict(cooldown=40.0, duration=10.0, power=0.35),
                     dict(cooldown=35.0, duration=12.0, power=0.45)),
    "headshot": (dict(cooldown=40.0, reach=12.0, power=2.5),
                 dict(cooldown=35.0, reach=14.0, power=3.0),
                 dict(cooldown=30.0, reach=16.0, power=3.5)),
}

# Passive talents that rewrite one of the class's own abilities.
_TUNED: dict[str, tuple[str, tuple[dict, ...]]] = {
    "warlord": ("battle_cry", (dict(potency=3, status_duration=14.0),
                               dict(potency=3, status_duration=16.0),
                               dict(potency=4, status_duration=18.0))),
    "glowing_blade": ("kai", (dict(status_duration=12.0, cooldown=68.0),
                              dict(status_duration=14.0, cooldown=61.0),
                              dict(status_duration=16.0, cooldown=54.0))),
    "born_hunter": ("hunters_mark", (dict(potency=5), dict(potency=6), dict(potency=7))),
}
ELEMENTAL = ("arcane_missile", "frost_nova", "chain_lightning")


def tuned_ability(ability: Ability, ranks: dict[str, int]) -> Ability:
    """An ability with everything the learned passives change on it."""
    notes = []
    for key, (target, steps) in _TUNED.items():
        rank = ranks.get(key, 0)
        if rank and target == ability.key:
            ability = replace(ability, **steps[rank - 1])
            notes.append(f"{TALENTS[key].name} +{rank}: {TALENTS[key].ranks[rank - 1]}.")
    count, sides, bonus = ability.dice
    rank = ranks.get("elemental_master", 0)
    if rank and ability.key in ELEMENTAL:
        ability = replace(ability, dice=(count + rank, sides, bonus))
        notes.append(f"{TALENTS['elemental_master'].name} +{rank}.")
        count += rank
    rank = ranks.get("arcane_body", 0)
    if rank and ability.scale == "INT":
        ability = replace(ability, dice=(count, sides, bonus + rank * ability.scale_mult))
    if notes:
        ability = replace(ability, description=f"{ability.description} {' '.join(notes)}")
    return ability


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

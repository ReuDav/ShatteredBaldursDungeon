"""Item descriptions, class restrictions and the unknown-potion text.

Every item in the game has a multi-sentence Hungarian description: the base
description from ``game.data.items`` plus a lore sentence from ``ITEM_LORE``.
The examiner overlay and the hover tooltip both read these helpers, so no UI
surface shows a one-line placeholder.
"""

from __future__ import annotations

UNKNOWN_POTION_TEMPLATE = (
    "Ebben a {color} színű fiolában egy ismeretlen vegyület lötyög, nem tudod "
    "egyelőre mi történik kibontás és az elfogyasztása után."
)

#: One extra lore sentence per item base key.  Combined with the short
#: mechanical description in ``items.py`` it always gives 2+ sentences.
ITEM_LORE: dict[str, str] = {}

ITEM_LORE.update({
    # --- weapons ---------------------------------------------------------
    "worn_shortsword": "A penge élén régi csorbák sorakoznak, de a markolat még mindig biztonságosan ül a kézben.",
    "dagger": "Könnyű és rejthető, ezért kedvelt fegyvere a siető vándoroknak.",
    "poisoned_dagger": "A penge bevonata zöldes fénnyel csillan, és minden szúrás után újabb adag méreggel telik meg.",
    "rapier": "A nemesek párbajain edződött penge, amely a gyors szúrásokat jutalmazza.",
    "cudgel": "Egyszerű fatuskó, amelyet minden falusi kovács meg tud faragni.",
    "club": "A vasalt végű dorong nehéz, de megbízható társa a kezdő harcosnak.",
    "mage_staff": "A pálca hegyén izzó csillag ragyog, amely a mágia áramlását vezeti a célpont felé.",
    "shortsword": "Rövid pengéje gyors forgást tesz lehetővé szűk folyosókon is.",
    "hand_axe": "Egykezes bárd, amelynek széles éle egyetlen csapással is mély sebet vág.",
    "spear": "A hosszú rúd mögött biztonságban maradhatsz, miközben a hegy messzire elér.",
    "knuckleduster": "A nehéz vasököl közelharcban villámgyors, és pajzs mellett is kényelmesen elfér.",
    "dirk": "A keskeny tőrkés a börtön sötét folyosóin vált hírhedtté.",
    "quarterstaff": "A hosszú bot mindkét végén súlyos, ezért nagy ívben csap vele a gyakorlott harcos.",
    "sword": "A kiegyensúlyozott kard a vándor legmegbízhatóbb társa, amely minden helyzetben helyt áll.",
    "bastard_sword": "A hosszú markolatot egy vagy két kézzel is megfoghatod, ahogy a csata kívánja.",
    "morning_star": "A láncon függő tüskés golyó nehéz, de páncélt is képes betörni.",
    "pickaxe": "A bányászok szerszáma, amely a kőfalat éppúgy tiszteli, mint az ellenfél páncélját.",
    "scimitar": "Az ívelt penge egyetlen suhintással széles ívet rajzol a levegőbe.",
    "sickle": "A rövid sarló gyors, íves vágásaira nehéz időben reagálni.",
    "sai": "A kétágú villa kitűnően hárít, és villámgyors szúrásokra is alkalmas.",
    "whip": "A bőrostor messziről csap, így a hős távol tarthatja magától az ellenfelet.",
    "longsword": "A nemesi penge hosszú, egyenes éle nagy erőt kíván, de méltó jutalmat ad.",
    "runic_blade": "A pengébe vésett rúnák tűz gyanánt izzanak fel minden találatnál.",
    "assassins_blade": "A hullámos, sötét penge orvul üt, és a legjobban a kiszolgáltatott ellenfél ellen forog.",
    "crossbow": "A számszeríj lassan tölt, de páncéltörő vesszője messziről is halálos.",
    "light_crossbow": "A könnyű számszeríj gyorsabban újratölthető, és fürge kezekben halálos.",
    "heavy_crossbow": "A vaskos szerkezet nagy dárdát lő, amelynek becsapódását még a kő is megérzi.",
    "katana": "Az ívelt, éles penge villámgyors vágásokat tesz lehetővé.",
    "broadsword": "A széles pallos lassú, de nagyot sebez, és komoly erőt kíván a forgatása.",
    "greatsword": "A kétkezes nagykard hatalmas csapásai egyetlen lendületből döntenek csatát.",
    "war_hammer": "A páncéltörő hadikalapács nehéz, de brutális sebzése miatt félnek tőle az ellenfelek.",
    "glaive": "A bárdfej lesújt, a hegy távol tart, a kampó leránt a lóról. A városi őrségek "
              "kedvence, mert egyetlen fegyverrel három mesterséget tud.",
    "light_hammer": "Ahol a kard lecsúszik a páncélról, ott ez a kis kalapács behorpasztja. "
                    "A csőrével a sisakrostélyt is fel lehet feszíteni.",
    "wakizashi": "A hosszú kard kisebbik párja. Szűk folyosón és szobában ez kerül elő először.",
    "ninjato": "Egyenes pengéje könnyen készül és gyorsan előkerül. Gazdái ritkán mutatkoznak "
               "be, mielőtt használják.",
    "greataxe": "A kétkezes óriásbárd lesújtó csapásaival ritkítja az ellenséget.",
    "battle_axe": "A csatabárd nehéz feje mély sebet hasít, ezért a pajzsok és a csontok is megsínylik a találatot.",
    "flail": "A láncos buzogány csapása megkerüli a pajzs élét, és a lendületből fakadó erővel zúzza az ellenfél vértezetét.",
    "stone_gauntlet": "A kőlemezes kesztyű villámgyors és pontos, pajzs mellett is kényelmes.",
    "war_scythe": "A háborús kasza széles ívben arat, és nekrotikus ereje minden élőt mardos.",
    # --- thrown / ranged ------------------------------------------------
    "dart": "A könnyű dobódárda gyorsan röpül, de néhány találat után elhasználódik.",
    "incendiary_dart": "Az olajba mártott dárda találatkor lángra lobbantja az ellenfelet.",
    "shuriken": "A csillag alakú dobóvas villámgyors, és pontos dobással könnyen megtalálja a rést a páncélon.",
    "curare_dart": "A bénító méreggel bevont dárda rövid idő alatt térdre kényszeríti az ellenfelet.",
    "javelin": "A nehéz hajítólándzsa áthatol a sorokon, és nagy távolságból is elér.",
    "tomahawk": "A forgó hajítóbalta széles ívben repül, és minden dobással kopik.",
    "boomerang": "A visszatérő dobófa kiszámíthatatlan íven suhan, de ügyes kézben vissza is tér.",
    "poisoned_throwing_knife": "A kovács kesztyűben adja át, és azt tanácsolja, hogy kesztyűben "
                               "is dobd el.",
    "throwing_knife": "A kiegyensúlyozott dobókés gyors és pontos, ezért a tolvajok kedvence.",
    "throwing_stone": "A lecsiszolt kő egyszerű fegyver, amelyet mindenhonnan fel lehet venni.",
    "fishing_spear": "A könnyű horgászlándzsa több dobást bír ki, mint a nehéz vetőfegyverek.",
    "throwing_club": "A kőfejű hajítófütykös nagyot üt, és jó sok dobást kibír.",
    "tipped_dart": "A mérgezett hegyű dárda rövid ideig hat, de a mérge gyorsan dolgozik.",
    "throwing_spear": "A dobólándzsa nehéz és pontos, ezért komolyabb ellenfelek ellen is megállja a helyét.",
    "kunai": "A kisméretű szúrópenge gyorsan repül, és pontos dobással mély sebet vág.",
    "bolas": "Az összekötözött kövek találatkor lassítják az ellenfelet, így könnyű utolérni.",
    "heavy_boomerang": "A nehéz bumeráng lassabban repül, de nagyobb sebzést okoz és kitartó darab.",
    "trident": "A háromágú szigony három hegye egyszerre mélyed a húsba, és messziről is elér.",
    "throwing_hammer": "A hajítókalapács nehéz és pontos, de a súlya miatt könnyen elhibázható.",
    "force_cube": "Az erőkocka sötét anyagból készült, és lassan, de megállíthatatlanul repül.",
    "bow": "A vadász íj messziről sebez, és a hozzáértő kezekben halálos fegyver.",
    "shortbow": "A rövid, fürge íj gyors lövéseivel zaklatja az ellenfelet.",
    "longbow": "A magas, messzehordó íj nagy távolságból is eltalálja a célpontot.",
    "composite_longbow": "A szaruval és inakkal erősített íj különösen pontos és messzire hord.",
    "sling": "A bőr parittya könnyű és csendes, ezért lopakodó vándorok is szívesen használják.",
    "wand": "A szikra-pálca tűzgolyót lő messzire, de lassan újratölthető.",
    # --- shields ---------------------------------------------------------
    "buckler": "A kis, öklön hordott pajzs gyorsan mozdítható, és a kezdetleges védelemhez elegendő.",
    "small_shield": "A könnyű fapajzs bőrborítása tompítja a csapásokat, és nem nehezíti a mozgást.",
    "medium_shield": "Az alkart és a vállat fedő pajzs jó egyensúlyt ad védelem és mozgékonyság között.",
    "round_shield": "A fa és vas kerek pajzs széles felülete könnyen elfordítja a csapásokat.",
    "kite": "A hegyes sárkánypajzsot a lovagok találták ki, hogy védje a lábat is.",
    "large_shield": "A derékig érő, vasalt nagypajzs komoly védelmet nyújt, de erős kart kíván.",
    "greatshield": "A testet borító csatapajzs szinte falat emel a hős elé.",
    "epic_shield": "A rúnákkal ékelt epikus pajzs fénye még a sötét csarnokokban is feltűnik.",
    # --- body armour / helm ---------------------------------------------
    "robes": "A vándor köpenye nem nyújt páncélvédelmet, de szabadon engedi a mozgást és a mágia áramlását.",
    "cloth": "A rongyos vászon és bőrfoltok alig védenek, viszont könnyű viselet.",
    "leather": "A könnyű bőrvért csendes és rugalmas, ezért a fürge harcosok kedvelik.",
    "studded": "A vasszegecsek megerősítik a bőrt, és a csapásokat is jobban elnyelik.",
    "hide": "A vastag, rétegzett állatbőr kellemetlen szagú, de kitartó védelem.",
    "chain": "A láncszemekből font védelem jól elnyeli a vágásokat, és a mozgást is tűri.",
    "scale": "Az egymásra csúsztatott fém pikkelyek sűrű felületet adnak a csapások ellen.",
    "splint": "A függőleges acélsínekkel erősített bőrvért erős, mégis viszonylag mozgékony.",
    "plate": "A nehéz lemezvért kiváló védelmet nyújt, de komoly erő kell a viseléséhez.",
    "full_plate": "A fejtől térdig érő, domborított lemezvért a csatatér ura, ha a hős bírja a súlyát.",
    "epic_armor": "Az ősi rúnákkal erősített epikus vért fénye a vándor erejét is növeli.",
    "steel_cap": "Minden fegyverraktárban áll belőle egy tucat. Nem szép, de számtalan "
                 "koponyát tartott már egyben.",
    "open_helm": "Szögletes élein lecsúszik a kard. Aki viseli, még levegőt is kap benne.",
    "crested_helm": "A magas taréj messziről nagyobbnak mutatja a gazdáját, és a csatasorban "
                    "azt is megmondja, kit kell követni.",
    "watch_helm": "Egy régi könyvtárvár őrei viselték. A bokréta sosem volt poros, az őrök "
                  "sosem voltak vidámak.",
    "winged_helm": "Déli katonák egyensisakja. A fémtollak minden lépésnél halkan csörrennek.",
    "bat_helm": "A szárnyakat denevérbőrből szabták és vörösre festették. Állítólag a fejesek "
                "is jobban sikerülnek benne.",
    "dwarven_helm": "A törpök szerint a sisaknak ki kell bírnia egy beomlást. Ez már kettőt "
                    "kibírt.",
    "great_helm": "Kívülről félelmetes, belülről sötét és meleg. A zsoldosok szerint a kilátás "
                  "úgyis csak elriaszt.",
    "plumed_helm": "Díszszemlére készült, de az acélja valódi. A vörös tollforgót évente cserélik.",
    "royal_helm": "Szárny, toll és arany egyetlen sisakon. Aki ezt hordja, azt mindenki először "
                  "nézi meg, és először is támadja.",
    "horned_helmet": "Az északi zsoldosok viseltek ilyet, akik szerint a szarvak elijesztik a rossz szellemeket. A kardcsapást mindenesetre félrevezetik, és aki alatta áll, egy fejjel magasabbnak látszik.",
})

ITEM_LORE.update({
    # --- potions, scrolls, food, keys -----------------------------------
    "small_heal": "A kis üvegcsében sűrű, vörös lé lapul, amely gyorsan enyhíti a sebeket.",
    "heal_potion": "A bíbor ital erős gyógyerőt rejt, amely azonnal összezárja a sebeket.",
    "greater_heal": "A rózsaszín főzet a legerősebb gyógyital, amelyet a mélység kínál.",
    "antidote": "A zöld ital keserű, de gyorsan megtisztítja a vért a méregektől és a maró anyagoktól.",
    "holy_water": "A szentelt víz fénye megperzseli az élőholtak testét.",
    "ward_draught": "A védőital fénylő pajzsot von a viselője köré, amely eltéríti az ütéseket.",
    "ring_ward": "Az oltalom gyűrűje egyszer használatos, de erős védelmet ad, amikor a legnagyobb szükség van rá.",
    "healing_scroll": "A pergamenre írt ősi igék olvasásakor meleg fény árad szét, és a sebek begyógyulnak.",
    "ration": "A száraz kenyér és sajt hosszú ideig elveri az éhséget.",
    "bread": "A friss kenyér egyszerű, de megbízható élelem a hosszú vándorlásban.",
    "meat": "A sült hús zamatos és kiadós, ezért különösen sokat ér a mélyebb szinteken.",
    "fruit": "Az erdei gyümölcs édes és frissítő, de csak rövid ideig tart jóllakottan.",
    "strength_potion": "Az erő itala állandóan növeli az erőt, bár a gyomrot alaposan megviseli.",
    "upgrade_scroll": "A fejlesztési tekercs varázsereje egy kiválasztott felszerelést tesz erősebbé.",
    "experience": "A tapasztalat itala új tudást önt a hősbe, és közelebb visz a következő szinthez.",
    "frost": "A fagy itala jéghideg párát áraszt, amely megdermeszti a közelben álló ellenfeleket.",
    "haste": "A sietés itala felgyorsítja a mozdulatokat, és húsz másodpercig fürgévé tesz.",
    "invisibility": "A láthatatlanság itala elhalványítja a hőst, így az ellenfelek nem veszik észre.",
    "levitation": "A levitáció itala a levegőbe emeli a vándort, aki így elkerüli a csapdákat.",
    "liquid_flame": "A folyékony láng itala eldobva tengerként borítja el a talajt.",
    "mind_vision": "Az elmevízió itala feltárja a szint minden élő ellenfelének helyét.",
    "paralytic_gas": "A bénító gáz itala eldobva sűrű felhőt hagy maga után, amely megbénítja az ellenfeleket.",
    "purity": "A tisztaság itala lemos minden mérget, vérzést, égést és átkot a testről.",
    "toxic_gas": "A mérgező gáz itala eldobva tíz másodpercig mérgező felhőt tart a levegőben.",
    "corrosive_gas": "A maró gáz itala eldobva maró felhőt terít szét, amely mindenkit éget, aki benne áll.",
    "might": "A hatalom elixírje sűrű főzet, amely állandóan két ponttal növeli az erőt.",
    "identify": "Az azonosítás tekercse feltárja a kiválasztott tárgy valódi természetét.",
    "terror": "A rettenet tekercse rettegést szór a közelben álló ellenfelekre, akik menekülni kezdenek.",
    "magic_mapping": "A mágikus térkép tekercse feltárja a teljes szintet, a falakon túl is.",
    "remove_curse": "Az átoktörő tekercs lefosztja az átkot, és a büntetést fejlesztéssé fordítja.",
    "recharging": "A feltöltés tekercse azonnal újra elérhetővé teszi a hős képességeit.",
    "challenge": "A kihívás tekercse csatára hívja az ellenfeleket, a hős pedig rövid ideig erősebben harcol.",
    "teleportation": "A teleportáció tekercse egy pillanat alatt a szint egy másik pontjára visz.",
    "psionic_blast": "A pszionikus robbanás tekercse láthatatlan lökéshullámot bocsát ki, amely sebez és kábít.",
    "lullaby": "Az altatódal tekercse halk dallamával mély álomba meríti a közeli ellenfeleket.",
    "mirror_image": "A tükörkép tekercse két halvány másolatot hív elő, amelyek a hős oldalán harcolnak, és minden ütéstől azonnal szertefoszlanak.",
    "rage": "A düh tekercse üvöltéssé válik: vörös hullám söpör szét, és minden ellenfél a felolvasás helyére ront.",
    "enchantment": "A bűbáj tekercse ideiglenes mágikus élt varázsol a fegyver pengéjére.",
    "wipe_out": "A kiirtás tekercse porrá égeti a szint összes közönséges ellenfelét.",
    "tengu_mask": "A Tengu maszkja fémes, arcra illeszkedő álarc, amelynek T alakú vonalai a harcos sorsát döntik el.",
    "amulet": "Yendor varázsló ebbe zárta a hatalmát. Amióta Yog-Dzewa őrizte, a követ átjárta a mélység éhsége.",
    "floor_key": "Az aranykulcs csak a saját szintjének zárt ládáját nyitja, ezért nem szabad eldobni.",
    "skull_key": "Az 5. szinten Goo nyelte el: csak az ő halála után jutsz hozzá, és a lejáratot nyitja. A 10. szinten a négy oldalcella egyikében hever, és Tengu celláját nyitja.",
    "diamond_key": "A gyémántkulcs hideg, metszett fogazata a gyémántzárba simul, és a titkos szobát nyitja.",
    "ankh": "Az Ankh passzív talizmán: halál helyett életre ébreszti a hőst, és két tárgyat meghagy. 20/20 Harmatfoliával megáldva fehér fénnyel villog, és halálkor az egész szint érintetlen marad, 70-100% életerővel és 5 mp halhatatlansággal.",
    "dew_vial": "A Harmatfiola a magas fűben összegyűlt harmatcseppeket őrzi. Minden letaposott fűcsomó 10% eséllyel ad egy Harmatcseppet, legfeljebb 20/20-ig. Megivása a töltet arányában gyógyít, 20/20-nál pedig megáld egy Ankhot.",
})


ITEM_LORE.update({
    "seed_sungrass": "A kérge meleg, mintha délutáni nap sütné.",
    "seed_fadeleaf": "Ha nem figyelsz rá, mindig a zsebed másik sarkában bukkan fel.",
    "seed_icecap": "Zúzmara lepi, és a kesztyűdhöz fagy, ha sokáig fogod.",
    "seed_firebloom": "Parázslik belül, ezért ne tartsd a tekercseid mellett.",
    "seed_sorrowmoss": "Keserű illata van, és a rágcsálók messze elkerülik.",
    "seed_swiftthistle": "Olyan gyorsan pörög a tenyereden, hogy alig látni.",
    "seed_blindweed": "Fehér, mint a hó, és hosszan nézve könnyezni kezd tőle a szem.",
    "seed_stormvine": "Elengedve nem esik le, csak lassan lebeg a padló felé.",
    "seed_earthroot": "Nehezebb, mint amilyennek látszik, és földszaga van.",
    "seed_mageroyal": "A gyógyítók aranyat adtak érte, mert minden méreg fél tőle.",
    "seed_starflower": "Fekete héján apró fénypontok gyúlnak, ha éjfél közeleg.",
    "wand_magic_missile": "Az ezüst villába fogott csillag halkan zúg, ha közel a célpont.",
    "wand_fireblast": "A bronzcsészében sosem alszik ki a láng, a nyele mégis hűvös marad.",
    "wand_frost": "A hópehely alakú kristályon a lehelet is zúzmarává dermed.",
    "wand_lightning": "Két rézrúd között ugrál a szikra, ezért esőben nem ajánlott lengetni.",
    "wand_disintegration": "A fekete karmok közti szem mögött nincs semmi, és ez a semmi éhes.",
    "wand_prismatic_light": "Az üvegprizma a mélység sötétjében is őrzi a nappal minden színét.",
    "wand_corrosion": "A bura alján bugyogó savtól a foglalat is zöldre mart.",
    "wand_living_earth": "A mohos kő lassan lélegzik, mintha a hegy szíve dobogna benne.",
    "wand_blast_wave": "Az acélgyűrűk között megfeszül a levegő, és csak a parancsra vár.",
    "wand_corruption": "Az apró koponya suttog, és mindig tudja, kinek mi a gyengéje.",
    "wand_warding": "A lebegő szem sosem pislog, és mindig a gazdája hátát figyeli.",
    "wand_regrowth": "A levágott ágon évszázadok óta minden reggel új bimbó nyílik.",
    "wand_transfusion": "Az aranytövisek között egy szív ver, és mindig valaki másért.",
})


def item_description(key: str) -> str:
    """Multi-sentence Hungarian description for any item key."""
    from game.data.items import split_upgrade, find_item
    base = split_upgrade(key)[0]
    try:
        short = (find_item(base).description or "").strip()
    except KeyError:
        short = ""
    lore = ITEM_LORE.get(base, "").strip()
    if short and lore:
        if not short.endswith((".", "!", "?")):
            short += "."
        return f"{short} {lore}"
    return short or lore or "Egy rejtélyes tárgy a mélységből."


def unknown_potion_description(key: str, player=None) -> str:
    """Exact Hungarian template for an unidentified potion."""
    from game.data.items import potion_color_for
    colour = (potion_color_for(key, player) or "ismeretlen").lower()
    return UNKNOWN_POTION_TEMPLATE.format(color=colour)


def blue_clean_message(key: str) -> str:
    """Exact pickup line for a clean piece whose row shows the blue wash."""
    from game.data.items import item_base_name
    return f"Ez a {item_base_name(key)} rosszindulatú átoktól mentes."


def class_restriction_text(key: str) -> str:
    """Class restriction line: every class, except Kensai on armour/helms."""
    from game.data.items import ARMORS, is_helm, split_upgrade
    base = split_upgrade(key)[0]
    entry = ARMORS.get(base)
    if entry is not None and entry.slot in ("armor", "helm"):
        return "Minden kaszt (a Kensai nem viselhet páncélt és sisakot)"
    return "Minden kaszt"

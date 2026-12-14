from __future__ import annotations

import os

from wom import Metric

_WOM_API_KEY = os.getenv("WOM_API_KEY")
_WOM_DISCORD_CONTACT = os.getenv("WOM_DISCORD_CONTACT")
_WOM_GROUP_ID = os.getenv("WOM_GROUP_ID", "9403")
_WOM_GROUP_KEY = os.getenv("WOM_GROUP_KEY")

_LB_FRESH_KEY = "frenzy:leaderboards:fresh"
_LB_STALE_KEY = "frenzy:leaderboards:stale"
_LB_LOCK_KEY = "frenzy:leaderboards:lock"
_LB_FRESH_TTL = 5 * 60
_LB_STALE_TTL = 2 * 60 * 60
_LB_LOCK_TTL = 120

_BOSSES_KEY = "osrs:bosses:list"
_ACTIVITIES_KEY = "osrs:activities:list"
_OSRS_REF_TTL = 24 * 60 * 60

_VALID_SOURCES = {"trackscape", "discord_ocr", "discord_manual", "web", "clansocket"}
_VALID_SUBMISSION_TYPES = {"item", "activity", "milestone"}
_VALID_STATUSES = {"pending", "approved", "rejected"}

_WIKI_IMAGE_BASE = "https://oldschool.runescape.wiki/images"


def _wiki_icon(slug: str) -> str:
    return f"{_WIKI_IMAGE_BASE}/{slug}.png"


_BOSS_METRICS: dict[str, tuple[str, str]] = {
    Metric.AbyssalSire.value: ("Abyssal Sire", "Abyssal_Sire"),
    Metric.AlchemicalHydra.value: ("Alchemical Hydra", "Alchemical_Hydra"),
    Metric.Amoxliatl.value: ("Amoxliatl", "Amoxliatl"),
    Metric.Araxxor.value: ("Araxxor", "Araxxor"),
    Metric.Artio.value: ("Artio", "Artio"),
    Metric.BarrowsChests.value: ("Barrows Chests", "Barrows"),
    Metric.Bryophyta.value: ("Bryophyta", "Bryophyta"),
    Metric.Callisto.value: ("Callisto", "Callisto"),
    Metric.Calvarion.value: ("Calvar'ion", "Calvar%27ion"),
    Metric.Cerberus.value: ("Cerberus", "Cerberus"),
    Metric.ChambersOfXeric.value: ("Chambers of Xeric", "Chambers_of_Xeric"),
    Metric.ChambersOfXericChallenge.value: (
        "Chambers of Xeric: CM",
        "Chambers_of_Xeric",
    ),
    Metric.ChaosElemental.value: ("Chaos Elemental", "Chaos_Elemental"),
    Metric.ChaosFanatic.value: ("Chaos Fanatic", "Chaos_Fanatic"),
    Metric.CommanderZilyana.value: ("Commander Zilyana", "Commander_Zilyana"),
    Metric.CorporealBeast.value: ("Corporeal Beast", "Corporeal_Beast"),
    Metric.CrazyArchaeologist.value: ("Crazy Archaeologist", "Crazy_Archaeologist"),
    Metric.DagannothPrime.value: ("Dagannoth Prime", "Dagannoth_Prime"),
    Metric.DagannothRex.value: ("Dagannoth Rex", "Dagannoth_Rex"),
    Metric.DagannothSupreme.value: ("Dagannoth Supreme", "Dagannoth_Supreme"),
    Metric.DerangedArchaeologist.value: (
        "Deranged Archaeologist",
        "Deranged_Archaeologist",
    ),
    Metric.DukeSucellus.value: ("Duke Sucellus", "Duke_Sucellus"),
    Metric.GeneralGraardor.value: ("General Graardor", "General_Graardor"),
    Metric.GiantMole.value: ("Giant Mole", "Giant_Mole"),
    Metric.GrotesqueGuardians.value: ("Grotesque Guardians", "Grotesque_Guardians"),
    Metric.Hespori.value: ("Hespori", "Hespori"),
    Metric.KalphiteQueen.value: ("Kalphite Queen", "Kalphite_Queen"),
    Metric.KingBlackDragon.value: ("King Black Dragon", "King_Black_Dragon"),
    Metric.Kraken.value: ("Kraken", "Kraken"),
    Metric.Kreearra.value: ("Kree'arra", "Kree%27arra"),
    Metric.KrilTsutsaroth.value: ("K'ril Tsutsaroth", "K%27ril_Tsutsaroth"),
    Metric.LunarChests.value: ("Lunar Chests", "Lunar_Chests"),
    Metric.Mimic.value: ("Mimic", "Mimic_(monster)"),
    Metric.Nex.value: ("Nex", "Nex"),
    Metric.Nightmare.value: ("Nightmare", "The_Nightmare"),
    Metric.Obor.value: ("Obor", "Obor"),
    Metric.PhantomMuspah.value: ("Phantom Muspah", "Phantom_Muspah"),
    Metric.PhosanisNightmare.value: ("Phosani's Nightmare", "Phosani%27s_Nightmare"),
    Metric.TheRoyalTitans.value: ("Royal Titans", "Royal_Titans"),
    Metric.Sarachnis.value: ("Sarachnis", "Sarachnis"),
    Metric.Scorpia.value: ("Scorpia", "Scorpia"),
    Metric.Scurrius.value: ("Scurrius", "Scurrius"),
    Metric.Skotizo.value: ("Skotizo", "Skotizo"),
    Metric.SolHeredit.value: ("Sol Heredit", "Sol_Heredit"),
    Metric.Spindel.value: ("Spindel", "Spindel"),
    Metric.Tempoross.value: ("Tempoross", "Tempoross"),
    Metric.TheCorruptedGauntlet.value: (
        "The Corrupted Gauntlet",
        "The_Corrupted_Gauntlet",
    ),
    Metric.TheGauntlet.value: ("The Gauntlet", "The_Gauntlet"),
    Metric.Hueycoatl.value: ("The Hueycoatl", "The_Hueycoatl"),
    Metric.TheLeviathan.value: ("The Leviathan", "The_Leviathan"),
    Metric.TheWhisperer.value: ("The Whisperer", "The_Whisperer"),
    Metric.TheatreOfBlood.value: ("Theatre of Blood", "Theatre_of_Blood"),
    Metric.TheatreOfBloodHard.value: ("Theatre of Blood: HM", "Theatre_of_Blood"),
    Metric.ThermonuclearSmokeDevil.value: (
        "Thermonuclear Smoke Devil",
        "Thermonuclear_Smoke_Devil",
    ),
    Metric.TombsOfAmascut.value: ("Tombs of Amascut", "Tombs_of_Amascut"),
    Metric.TombsOfAmascutExpert.value: ("Tombs of Amascut: Expert", "Tombs_of_Amascut"),
    Metric.TzKalZuk.value: ("TzKal-Zuk", "TzKal-Zuk"),
    Metric.TzTokJad.value: ("TzTok-Jad", "TzTok-Jad"),
    Metric.Vardorvis.value: ("Vardorvis", "Vardorvis"),
    Metric.Venenatis.value: ("Venenatis", "Venenatis"),
    Metric.Vetion.value: ("Vet'ion", "Vet%27ion"),
    Metric.Vorkath.value: ("Vorkath", "Vorkath"),
    Metric.Wintertodt.value: ("Wintertodt", "Wintertodt"),
    Metric.Yama.value: ("Yama", "Yama"),
    Metric.Zalcano.value: ("Zalcano", "Zalcano"),
    Metric.Zulrah.value: ("Zulrah", "Zulrah"),
    Metric.Brutus.value: ("Brutus", "Brutus"),
    Metric.DoomOfMokhaiotl.value: ("Doom of Mokhaiotl", "Doom_of_Mokhaiotl"),
    Metric.MadAngel.value: ("Mad Angel", "Mad_Angel"),
    Metric.MaggotKing.value: ("Maggot King", "Maggot_King"),
    Metric.ShellbaneGryphon.value: ("Shellbane Gryphon", "Shellbane_gryphon"),
    Metric.TheFracturedArchive.value: (
        "The Fractured Archive",
        "The_Fractured_Archive_logo",
    ),
}

_ACTIVITY_METRICS: dict[str, tuple[str, str]] = {
    Metric.BountyHunterHunter.value: ("Bounty Hunter - Hunter", "Bounty_Hunter"),
    Metric.BountyHunterRogue.value: ("Bounty Hunter - Rogue", "Bounty_Hunter"),
    Metric.ClueScrollsAll.value: ("Clue Scrolls (All)", "Clue_scroll"),
    Metric.ClueScrollsBeginner.value: (
        "Clue Scrolls (Beginner)",
        "Clue_scroll_(beginner)",
    ),
    Metric.ClueScrollsEasy.value: ("Clue Scrolls (Easy)", "Clue_scroll_(easy)"),
    Metric.ClueScrollsMedium.value: ("Clue Scrolls (Medium)", "Clue_scroll_(medium)"),
    Metric.ClueScrollsHard.value: ("Clue Scrolls (Hard)", "Clue_scroll_(hard)"),
    Metric.ClueScrollsElite.value: ("Clue Scrolls (Elite)", "Clue_scroll_(elite)"),
    Metric.ClueScrollsMaster.value: ("Clue Scrolls (Master)", "Clue_scroll_(master)"),
    Metric.ColosseumGlory.value: ("Colosseum Glory", "Fortis_Colosseum"),
    Metric.CollectionsLogged.value: ("Collections Logged", "Collection_log"),
    Metric.GuardiansOfTheRift.value: ("Guardians of the Rift", "Guardians_of_the_Rift"),
    Metric.LastManStanding.value: ("Last Man Standing", "Last_Man_Standing"),
    Metric.LeaguePoints.value: ("League Points", "Trailblazer_Reloaded_League"),
    Metric.PvpArena.value: ("PvP Arena", "PvP_Arena"),
    Metric.SoulWarsZeal.value: ("Soul Wars Zeal", "Soul_Wars"),
    Metric.Tempoross.value: ("Tempoross", "Tempoross"),
    Metric.TheatreOfBloodHard.value: ("ToB: Hard Mode", "Theatre_of_Blood"),
    Metric.Wintertodt.value: ("Wintertodt", "Wintertodt"),
}

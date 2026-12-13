from __future__ import annotations

import os

from wom import Metric

_WOM_GROUP_ID = os.getenv("WOM_GROUP_ID", "9403")
_WOM_API_KEY = os.getenv("WOM_API_KEY")
_WOM_GROUP_KEY = os.getenv("WOM_GROUP_KEY")
_WOM_DISCORD_CONTACT = os.getenv("WOM_DISCORD_CONTACT")

_GLOBAL_GUILD_ID = 0
_COMP_METRIC_MAP_KEY = "competition_metric_map"

_DROP_MIN_VALUE = 2_000_000
_XP_MIN_MILESTONE = 15_000_000
_XP_STEP = 5_000_000

_RAID_METRICS = [
    Metric.ChambersOfXeric.value,
    Metric.ChambersOfXericChallenge.value,
    Metric.TheatreOfBlood.value,
    Metric.TheatreOfBloodHard.value,
    Metric.TombsOfAmascut.value,
    Metric.TombsOfAmascutExpert.value,
]

_KC_METRICS: dict[str, str] = {
    Metric.AbyssalSire.value: "Abyssal Sire",
    Metric.AlchemicalHydra.value: "Alchemical Hydra",
    Metric.Amoxliatl.value: "Amoxliatl",
    Metric.Araxxor.value: "Araxxor",
    Metric.Artio.value: "Artio",
    Metric.BarrowsChests.value: "Barrows",
    Metric.Bryophyta.value: "Bryophyta",
    Metric.Callisto.value: "Callisto",
    Metric.Calvarion.value: "Calvar'ion",
    Metric.Cerberus.value: "Cerberus",
    Metric.ChambersOfXeric.value: "Chambers of Xeric",
    Metric.ChambersOfXericChallenge.value: "CoX: Challenge Mode",
    Metric.ChaosElemental.value: "Chaos Elemental",
    Metric.ChaosFanatic.value: "Chaos Fanatic",
    Metric.CommanderZilyana.value: "Commander Zilyana",
    Metric.CorporealBeast.value: "Corporeal Beast",
    Metric.CrazyArchaeologist.value: "Crazy Archaeologist",
    Metric.DagannothPrime.value: "Dagannoth Prime",
    Metric.DagannothRex.value: "Dagannoth Rex",
    Metric.DagannothSupreme.value: "Dagannoth Supreme",
    Metric.DerangedArchaeologist.value: "Deranged Archaeologist",
    Metric.DukeSucellus.value: "Duke Sucellus",
    Metric.GeneralGraardor.value: "General Graardor",
    Metric.GiantMole.value: "Giant Mole",
    Metric.GrotesqueGuardians.value: "Grotesque Guardians",
    Metric.Hespori.value: "Hespori",
    Metric.KalphiteQueen.value: "Kalphite Queen",
    Metric.KingBlackDragon.value: "King Black Dragon",
    Metric.Kraken.value: "Kraken",
    Metric.Kreearra.value: "Kree'arra",
    Metric.KrilTsutsaroth.value: "K'ril Tsutsaroth",
    Metric.LunarChests.value: "Lunar Chests",
    Metric.MaggotKing.value: "Maggot King",
    Metric.Mimic.value: "Mimic",
    Metric.Nex.value: "Nex",
    Metric.Nightmare.value: "Nightmare",
    Metric.Obor.value: "Obor",
    Metric.PhantomMuspah.value: "Phantom Muspah",
    Metric.PhosanisNightmare.value: "Phosani's Nightmare",
    Metric.Scurrius.value: "Scurrius",
    Metric.Skotizo.value: "Skotizo",
    Metric.SolHeredit.value: "Sol Heredit",
    Metric.Spindel.value: "Spindel",
    Metric.Tempoross.value: "Tempoross",
    Metric.TheCorruptedGauntlet.value: "The Corrupted Gauntlet",
    Metric.TheGauntlet.value: "The Gauntlet",
    Metric.Hueycoatl.value: "The Hueycoatl",
    Metric.TheLeviathan.value: "The Leviathan",
    Metric.TheWhisperer.value: "The Whisperer",
    Metric.TheatreOfBlood.value: "Theatre of Blood",
    Metric.TheatreOfBloodHard.value: "ToB: Hard Mode",
    Metric.ThermonuclearSmokeDevil.value: "Thermonuclear Smoke Devil",
    Metric.TombsOfAmascut.value: "Tombs of Amascut",
    Metric.TombsOfAmascutExpert.value: "ToA: Expert Mode",
    Metric.TzKalZuk.value: "TzKal-Zuk",
    Metric.TzTokJad.value: "TzTok-Jad",
    Metric.Vardorvis.value: "Vardorvis",
    Metric.Venenatis.value: "Venenatis",
    Metric.Vetion.value: "Vet'ion",
    Metric.Vorkath.value: "Vorkath",
    Metric.Wintertodt.value: "Wintertodt",
    Metric.Zalcano.value: "Zalcano",
    Metric.Zulrah.value: "Zulrah",
}

_KC_FRESH_KEY = "clan:kc_fresh"
_KC_STALE_KEY = "clan:kc_stale"
_KC_LOCK_KEY = "clan:kc_lock"
_KC_FRESH_TTL = 15 * 60
_KC_STALE_TTL = 48 * 60 * 60
_KC_LOCK_TTL = 300

_CLUESCROLLS_METRICS: dict[str, str] = {
    Metric.ClueScrollsAll.value: "All",
    Metric.ClueScrollsBeginner.value: "Beginner",
    Metric.ClueScrollsEasy.value: "Easy",
    Metric.ClueScrollsMedium.value: "Medium",
    Metric.ClueScrollsHard.value: "Hard",
    Metric.ClueScrollsElite.value: "Elite",
    Metric.ClueScrollsMaster.value: "Master",
}

_CLUESCROLLS_FRESH_KEY = "clan:cluescrolls_fresh"
_CLUESCROLLS_STALE_KEY = "clan:cluescrolls_stale"
_CLUESCROLLS_LOCK_KEY = "clan:cluescrolls_lock"
_CLUESCROLLS_FRESH_TTL = 15 * 60
_CLUESCROLLS_STALE_TTL = 48 * 60 * 60
_CLUESCROLLS_LOCK_TTL = 60

_NC_FRESH_KEY = "clan:name_changes_fresh"
_NC_STALE_KEY = "clan:name_changes_stale"
_NC_LOCK_KEY = "clan:name_changes_lock"
_NC_FRESH_TTL = 15 * 60
_NC_STALE_TTL = 6 * 60 * 60
_NC_LOCK_TTL = 60

_COMPS_FRESH_KEY = "clan:competitions_fresh"
_COMPS_STALE_KEY = "clan:competitions_stale"
_COMPS_LOCK_KEY = "clan:competitions_lock"
_COMPS_FRESH_TTL = 5 * 60
_COMPS_STALE_TTL = 2 * 60 * 60
_COMPS_LOCK_TTL = 120

_COMP_METRIC_ONGOING_FRESH_TTL = 30 * 60
_COMP_METRIC_UPCOMING_FRESH_TTL = 15 * 60
_COMP_METRIC_FINISHED_FRESH_TTL = 60 * 60
_COMP_METRIC_STALE_TTL = 2 * 60 * 60
_COMP_METRIC_LOCK_TTL = 60

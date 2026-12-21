"""The NPC that stands for each boss card, and the gear each clan rank wears on the player cards.

Each weapon's stand stance comes from the Weapon Animation Replacer plugin's animation sets
(AnimationSets.java and data.json). The plugin has no set for the Zombie axe or the Dual
macuahuitl, so they keep the human stance. Each armour set carries the weapon made for it.
Zenyte is the operator's set, and it is the gear of a rank that is unknown or not a gem.
"""

from __future__ import annotations

NPC_OF = {
    "Theatre of Blood": "Verzik Vitur",
    "Tombs of Amascut": "Tumeken's Warden",
    "Chambers of Xeric": "Tekton",
    "Glough's Experiments": "Demonic gorilla",
    "Tormented Demons": "Tormented Demon",
    "Barrows": "Dharok the Wretched",
    "Barrows Chests": "Dharok the Wretched",
    "Grotesque Guardians": "Dusk",
    "Vet'ion and Calvar'ion": "Vet'ion",
    "Venenatis and Spindel": "Venenatis",
    "Callisto and Artio": "Callisto",
    "The Gauntlet": "Crystalline Hunllef",
    "Fortis Colosseum": "Sol Heredit",
    "Dagannoth Kings": "Dagannoth Rex",
    "Moons of Peril": "Blood Moon",
    "The Fractured Archive": "Archive Guardian",
    "Royal Titans": "Branda the Fire Queen",
    "Armored Zombies": "Armoured zombie",
    "Guardians of the Rift": "The Great Guardian",
    "The Mad Angel": "Mad Angel",
}
IDLE_WORDS = ("idle", "ready", "stand")
HUMAN_READY, STAFF_READY, SOULREAPER_READY, OBLIGATOR_READY = 808, 813, 10169, 15118
FALLBACK_RANK = "zenyte"
RANK_GEAR: dict[str, tuple[int, list[str]]] = {
    "sapphire": (
        HUMAN_READY,
        [
            "Helm of neitiznot",
            "Fighter torso",
            "Obsidian platelegs",
            "Dragon scimitar",
            "Rune defender",
            "Amulet of strength",
            "Obsidian cape",
            "Barrows gloves",
            "Climbing boots",
        ],
    ),
    "emerald": (
        HUMAN_READY,
        [
            "Helm of neitiznot",
            "Torag's platebody",
            "Torag's platelegs",
            "Zombie axe",
            "Dragon defender",
            "Amulet of strength",
            "Fire cape",
            "Barrows gloves",
            "Dragon boots",
        ],
    ),
    "ruby": (
        HUMAN_READY,
        [
            "Blood moon helm",
            "Blood moon chestplate",
            "Blood moon tassets",
            "Dual macuahuitl",
            "Fire cape",
            "Amulet of strength",
            "Barrows gloves",
            "Dragon boots",
        ],
    ),
    "diamond": (
        STAFF_READY,
        [
            "Ahrim's hood",
            "Ahrim's robetop",
            "Ahrim's robeskirt",
            "Eye of ayak",
            "Imbued saradomin cape",
            "Tormented bracelet",
        ],
    ),
    "dragonstone": (
        HUMAN_READY,
        [
            "Crystal helm",
            "Crystal body",
            "Crystal legs",
            "Bow of faerdhinen (c)",
            "Ava's assembler",
            "Necklace of anguish",
            "Barrows gloves",
        ],
    ),
    "onyx": (
        SOULREAPER_READY,
        [
            "Oathplate helm",
            "Oathplate chest",
            "Oathplate legs",
            "Soulreaper axe (o)",
            "Amulet of rancour",
            "Fire cape",
            "Barrows gloves",
            "Avernic treads",
        ],
    ),
    "zenyte": (
        OBLIGATOR_READY,
        [
            "Inquisitor's great helm",
            "Inquisitor's hauberk",
            "Inquisitor's plateskirt",
            "Obligator",
            "Avernic defender",
            "Infernal cape",
            "Amulet of rancour",
            "Ferocious gloves",
            "Avernic treads",
        ],
    ),
}

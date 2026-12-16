"""Excerpts of the WOM and RuneLite source files, in their real layouts.

WOM `server/src/types/metric.enum.ts` and `server/src/utils/shared/metric.utils.ts`
at the pinned commit; RuneLite `ChatCommandsPlugin.java` at the pinned tag.
"""

WOM_ENUM = """
export const Skill = {
  OVERALL: 'overall',
  RUNECRAFTING: 'runecrafting'
} as const;

export const Activity = {
  CLUE_SCROLLS_EASY: 'clue_scrolls_easy'
} as const;

export const Boss = {
  CALVARION: 'calvarion',
  CHAMBERS_OF_XERIC_CM: 'chambers_of_xeric_challenge_mode',
  LUNAR_CHESTS: 'lunar_chests',
  THEATRE_OF_BLOOD_HARD_MODE: 'theatre_of_blood_hard_mode',
  THE_CORRUPTED_GAUNTLET: 'the_corrupted_gauntlet',
  TOMBS_OF_AMASCUT: 'tombs_of_amascut',
  VARDORVIS: 'vardorvis'
} as const;

export const ComputedMetric = {
  EHP: 'ehp'
} as const;
"""

WOM_NAMES = """
    [Skill.OVERALL]: { name: 'Overall' },
    [Skill.RUNECRAFTING]: { name: 'Runecrafting' },
    [Boss.CALVARION]: { name: "Calvar'ion" },
    [Boss.CHAMBERS_OF_XERIC_CM]: { name: 'Chambers Of Xeric (CM)' },
    [Boss.LUNAR_CHESTS]: { name: 'Lunar Chests' },
    [Boss.THEATRE_OF_BLOOD_HARD_MODE]: { name: 'Theatre Of Blood (HM)' },
    [Boss.THE_CORRUPTED_GAUNTLET]: { name: 'The Corrupted Gauntlet' },
    [Boss.TOMBS_OF_AMASCUT]: { name: 'Tombs Of Amascut' },
    [Boss.VARDORVIS]: { name: 'Vardorvis' },
    [Activity.CLUE_SCROLLS_EASY]: { name: 'Clue Scrolls (Easy)' },
    [ComputedMetric.EHP]: { name: 'EHP' },
"""

RUNELITE = """
\tprivate static String longBossName(String boss)
\t{
\t\tswitch (lowerBoss)
\t\t{
\t\t\tcase "calv":
\t\t\t\treturn "Calvar'ion";
\t\t\tcase "cox cm":
\t\t\t\treturn "Chambers of Xeric Challenge Mode";
\t\t\tcase "lunar":
\t\t\t\treturn "Lunar Chest";
\t\t\tcase "hmt":
\t\t\t\treturn "Theatre of Blood Hard Mode";
\t\t\tcase "cg":
\t\t\t\treturn "Corrupted Gauntlet";
\t\t\tcase "toa entry solo":
\t\t\t\treturn "Tombs of Amascut Entry Mode Solo";
\t\t\tcase "vardorvis awakened":
\t\t\t\treturn "Vardorvis (awakened)";
\t\t\tcase "ardy rooftop":
\t\t\t\treturn "Ardougne Rooftop";
\t\t\tdefault:
\t\t\t\treturn boss;
\t\t}
\t}

\tprivate static String longSkillName(String skill)
\t{
\t\tswitch (skill.toUpperCase())
\t\t{
\t\t\tcase "RC":
\t\t\t\treturn net.runelite.api.Skill.RUNECRAFT.getName();
\t\t\tcase "ALL":
\t\t\tcase "TOTAL":
\t\t\t\treturn "Overall";
\t\t\tdefault:
\t\t\t\treturn skill;
\t\t}
\t}
"""

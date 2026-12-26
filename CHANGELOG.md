# Changelog

All notable changes to api-backend are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

`pyproject.toml` holds the version; `app/version.py` reads it, and both
`GET /version` and the OpenAPI `info` block report it. Never hardcode it
anywhere else. Bump with `uv version --bump patch|minor` (or `alpha|beta|rc` for a
prerelease, `stable` to drop the tag). A MAJOR bump is the maintainer's call
and is never made automatically. The bump happens once, when the accumulated
work is about to be pushed - not per component.

## [Unreleased]

### Removed

- Parties: the routes under `/parties`, `/config/party-notification-categories` and `/config/discord-feature/party-panel`, the expiry service with its `party_expiry` toggle, and the setting `DISCORD_PARTY_WEBHOOK_URL`. Migration 0093 drops `parties`, `party_members`, `party_chat_messages` and `party_notification_preferences`, and their rows. Its downgrade makes the tables again, empty.
- The frenzy submission source `trackscape`. A submission or a list filter that names it answers 400.
- The TrackScape Connector intake. `POST /ccingest`, the `WS /ccdispatch` socket, the socket registry, the dispatch service and its `cc_dispatch` toggle, the member key scheme `MemberApiKey`, and the `websocket` metrics module are gone. ClanSocket on `POST /clansocket/batches` is the only in-game source. The intake counts its lines by kind as the `clansocket` metric module, once across all workers. Member API keys still sign in through `POST /auth/token`.
- The competition schedule and ballot tokens: their routes under `/clan` and `/config`, the schedule service and its `competition_schedule` toggle. Migration 0086 drops `competition_schedules`, `scheduled_competition_runs`, `ballot_token_accounts`, `ballot_token_transactions` and `ballot_poll_votes`, and their rows. Another project now owns these systems.

### Added

- `GET /calendar/events` returns competitions, PVM Frenzy, Tile Race and the scheduled Discord events on one list. A frenzy or a tile race shows from its sign-ups on. The routes under `/calendar/discord-events` create, edit and cancel a Discord event through discord-server, and answer with Discord's reason when it refuses. `GET /calendar/voice-channels` lists the voice and stage channels for them. `PUT` and `DELETE /calendar/banners/{kind}/{event_id}` set and remove the banner of an event. These routes need the `calendar` page permission. discord-server reports the server's events to `POST /calendar/discord/events` and reads the site events from `GET /calendar/discord/site-events`. Migration 0091 adds the tables `discord_events` and `calendar_banners`.
- Unfinished goals move on to the next year. After New Year, the hourly ranking run copies each goal of the old year that is not complete into the new year with its progress. The old year keeps its goals. A goal already planned for the new year stays as planned, and a copied goal that the member removes does not come back. Migration 0092 adds `carried_year` to `member_goals`, and the member goal routes read and take it.
- A goal keeps the day the member added it as `started_on`, and a goal carried over from an earlier year has its first year as `carried_from`. The server sets both. A goal saved before this release has no `started_on`.
- `GET /clan/goals` returns the linked accounts by name, each with its goals of all years. It needs no login and includes the members who opt out of stats. The numbers that Wise Old Man tracks come from the newest player snapshot.
- The hourly ranking run writes the current Wise Old Man numbers into the saved goals of this year. A past year keeps its last numbers.
- `GET /staff/tickets` takes `search`. It finds a ticket by its number, type, creator or the text of its transcript, among the ticket types the caller may read. A ticket gets its stored transcript when it closes, so the messages of an open ticket are not found.
- `GET /reference/leaderboard-models` returns the OSRSClans 3D model addresses of the leaderboard pages: the gear of each clan rank gem, and the bosses whose model is found by name. A boss without a model is null. Valkey keeps the answer for a day.
- Community Votes for the running frenzy event, in the categories Luckiest Spoon, 5x Rate Champion, Hardest Grinder and Best Vibe. `GET /frenzy/active/votes` returns the live counts of each category, most votes first, and for a logged-in signup their own name and votes. `PUT /frenzy/active/votes/{category}` gives the caller's vote to another signup of the event and moves any vote they held there. `DELETE /frenzy/active/votes/{category}` withdraws it. Only the event's signups vote (403 otherwise), never for themselves or for a name outside the event (422), and voting never closes. Migration 0089 adds the table `frenzy_votes`, one row per voter and category.
- `GET /frenzy/active/players` returns all players of the running event with points, for the player cards. Each player has their team, clan rank and sources. A card's points split into items, multipliers and frenzy. An activity or milestone counts as its own kind, Wise Old Man entries included. The parts add up to the player's share on the team page. Each player also carries their Wise Old Man stats, null for a player outside the clan's WOM group: event EHB, EHP and XP gains, account numbers, kill counts of the top 3 cards, luck as card drops against the drops their kills should give, and points, EHB and EHP per Stockholm day. The answer also holds the OSRSClans 3D model addresses of the boss cards and the gear of each clan rank. Each player carries their drops: up to 12 of their rarest distinct items from their approved drops, each with its card image, its drop rate and its Grand Exchange price.
- The `frenzy_player_cards` service builds those stats each hour from the WOM group gains, one request a metric and window, and the model addresses and item prices once a day. The prices come from the OSRSClans loot rates of each card item's rate source, one cached query a source, and a failed source leaves only its own items without a price. One worker builds each hour, and Valkey keeps both copies. A failed model read does not stop the stats. The service needs `WOM_GROUP_ID`.
- A frenzy template keeps `section_icons`, one OSRSClans sprite URL for each of the board sections Activities, Milestones, Multipliers and Charts. A template save refuses any other key. A tier keeps its own sprite as `icon_url` in its tier data. Migration 0088 adds the column to `frenzy_templates` and `frenzy_template_versions`, so a revert restores the icons. `GET /frenzy/active/board` and the team detail return them.
- `POST /clansocket/batches` keeps the members who log in with ClanSocket in the Valkey hash `foundry:clansocket:online` (empty RSN for a hidden member), and each rank title's numeric rank from `clan_titles_snapshot` in `foundry:clansocket:title_ranks`. discord-utils reads and clears the online set for its status message.
- `GET /clansocket/final-stats/{rsn}` returns the facts of a hardcore death's Final Stats that Wise Old Man lacks: the member's 20 most valuable loot drops, each item once; the collection log count and its 20 rarest items by the best OSRSClans drop chance; and the combat achievements done and total per tier, with the points. A part with no ClanSocket snapshot is null.
- Migration 0087 adds `clansocket_snapshots`, each account's newest collection log and combat achievement snapshot, and `combat_achievement_tasks`, the task catalog ClanSocket sends. `POST /clansocket/batches` fills both. It also indexes `events` on the type and the lower-case player name.
- A PK event carries `death`: true when the broadcast is "has been defeated by". A PK death is stored and published under the clan member who died, never the killer.
- `POST /clansocket/batches` keeps each member's structured ClanSocket frames (loot, pet, level, quest, diary, clue, task, collection log, death) in Valkey for 5 minutes, keyed by kind and RSN. discord-utils reads them for the facts of a clan event message.
- Migration 0085 adds `wom_metric_names`: one row per WOM metric with its kind, its WOM display name and the aliases that find it. api-backend fills it at start from the WOM metric names and the RuneLite Chat Commands aliases at a pinned commit and tag, once for each pin, in the background on one worker. A failed fill logs its cause, and the next start tries again. `scripts/sync_wom_metric_names.py --dry-run` shows the changes a new pin brings.

- The ClanSocket intake scores a `pet_drop` frame as one item named by the pet, from the pet's source. A pet such as Tumeken's guardian is not in the loot frame of its raid, so a pet on a frenzy card did not auto-submit. A pet frame with no pet name logs a warning and scores nothing. When a loot frame and a pet frame both report one pet drop, it scores once: each frame pairs with one earlier unpaired frame of the other kind from the same player, so a second drop of the same pet still scores. A transaction lock keeps two workers from pairing at the same time.
- `GET /frenzy/active` returns `submission_stats`: the event's total, rejected, auto-accepted and staff-accepted submission counts, from one grouped query. The total includes pending submissions.
- The clan sees a game line when a frenzy team finishes a multiplier, finishes Frenzy on a card, or passes another team in the standings. A climb line names the teams passed and the new rank, such as `Anvil passed Bellows and are now #1`. Migration 0084 adds `frenzy_events.announced_progress`, the team state at the last line pass. An event from before the migration sends no line on its first pass.

### Changed

- A save of member goals checks each goal and answers 422 for a malformed one. A list holds at most 500 goals.
- A relay channel message reaches the game through the OSRSClans broadcast route as `[Discord] RSN: text`, with "Discord" in the client's clan name blue (`0000ff`) and the rest white, for every member online with the ClanSocket plugin. The member's `<` and `>` are escaped, so the text cannot add formatting tags. An `http://` or `https://` link shows as its domain, underlined in the clan name blue, such as `wiki.osrs.com #chatscape`. The TrackScape plugin no longer receives Discord messages. The spacebar check lines go the same way.
- The ClanSocket batch route is `POST /clansocket/batches` (was under `/frenzy`), and the OSRSClans destination must post there. One batch now feeds the clan feed as well as frenzy. A clan `chat` broadcast is stored as a clan event, and a member's line goes to the Discord relay with the rank from the latest `clan_roster`. An `identity` frame on a `SEASONAL` world marks the broadcasts of that world as league broadcasts. The answer adds `chat_lines`, the count of new lines.
- The clan chat dedupe key hashes the line's plain text, with image, `CA_ID` and colour tags removed. A line that both TrackScape and ClanSocket send is stored once.
- The game line for an approved frenzy item ends with the points the team gains, such as `(+1,250 points)`. The gain is the team total with the item minus the total without it, so it counts a Frenzy bonus or a multiplier that the item completes. A gain below 100 has no colour tag, so it shows in the chat's own text colour. The gain is the clan name blue below 1,000, orange below 5,000 and dark red from 5,000.
- The ClanSocket intake logs one INFO line for each loot frame from a frenzy team member: the frame id, the RSN, the source, the items and the number of submissions, or `outside the window`. A drop that scores nothing shows the source and item names that did not match a card. A missing line shows that the frame did not arrive.
- The game line for an accepted or approved frenzy submission names the player's team in green after the RSN, such as `Iron Ada (Anvil) - Submission for Vorkath's head from Vorkath auto accepted`.
- The frenzy Sync button always reads the linked WOM competition, even when the background sync read it in the last 30 minutes. It restarts the 30 minutes, so the background sync waits 30 minutes from the manual read. The button no longer answers 429.

### Fixed

- `GET /staff/tickets` names the bot that closes idle tickets. It returned only the bot's ID. Each closer and participant carries `is_bot`.
- A renamed player has one ranking and one snapshot, whatever the case of their name. The hourly ranking run added a second, lower-case row beside the renamed one. `GET /ranking/player/{rsn}`, its profile and its breakdown then answered 500, and an unlinked second row showed the player twice in `GET /ranking/results`. Migration 0090 keeps the newest row of each name and makes the names unique in lower case.
- `GET /ranking/player/{rsn}` takes `_` and `%` in a name as plain characters. They matched any other character.
- A player's profile lists the rankings of all their linked accounts. It left out an account whose ranking had a different case.
- `GET /metrics/history` sums the line counts of the `clansocket` module in each time bucket and each compacted day. It returned the first record of a bucket and the average of a compacted day, so the totals on the staff Services page were too low on 7 days and longer.
- `DELETE /surveys/{template_id}` deletes a survey or application template. The web-app called this route, but the API had none, so no template could be deleted. It needs the delete permission on Staff - Surveys. A template that has answers, on the web or from Discord, is kept with 409, and so is the one the Discord bot runs now. An unknown template answers 404.
- A survey route that a role may not use names the permission it lacks, such as "Requires the create permission on Staff - Surveys."
- The Discord online status counts all members connected with ClanSocket. It counted only the members who logged in during each 30-minute window, because the ClanSocket plugin sends `login_state` only when the state changes. An `identity` frame, which the plugin re-sends about every 8 minutes while logged in, now also marks its account online in `foundry:clansocket:online`. A member who hides their presence still counts without a name.
- A frenzy player's points split the team's points by share. A card's points, with its multipliers and the frenzy factor, go to the players by their own item points on that card. An activity or milestone tier goes to the players by their own value. The player who unlocked a bonus got all of it. The copies count in the order the drops came in, by `submitted_at` and then by id, so a copy past an item's duplicate limit scores 0 for the player who got it last. `GET /frenzy/active/teams/{slug}/history` gives each step `player_gains`, and both `player_contribution` maps add up to the team total. Entries that Wise Old Man tracks have no player share yet.
- A relay channel message shows once in the game chat. Each of the 3 gunicorn workers sent it, so the game showed it 3 times. A worker now sends a message only when it sets the Valkey key `foundry:discord_chat:sent:{message_id}` (5 minutes). The payload on `foundry:discord_chat` must carry the Discord `message_id`.
- `scripts/generate_openapi.py` writes `openapi.json` with LF line endings. On Windows it wrote CRLF line endings.
- A frenzy activity or milestone that Wise Old Man tracks now counts in each player's points. Its points split by each roster player's own gain in the linked competition, so the player shares on the team page and in its history add up to the team total. The shares held no Wise Old Man points, so a team's players came up short by its tracked milestone points. The WOM sync stores each player's progress under `wom_progress["players"]`.
- A ClanSocket broadcast with the game's variable tags, such as `<int_0=2354717> (<int_0:spacer> coins)`, is stored with the tags resolved. The item name held the raw tags, the drop had no coin value, and Discord showed the tags.
- A clan channel login or logout notice from ClanSocket, such as `gicke has left.`, is dropped at the intake. ClanSocket sends these as broadcasts, so each one posted an Unrecognised Broadcast in Discord.
- A WOM name change onto an RSN the same member already linked merges the old account row into the new one: the events, coffer and membership rows, and the frenzy and tile race signups move to it, and its history gains the old names. A name change onto an RSN another member holds is skipped with a warning and changes nothing. One failing name change no longer blocks the changes after it; each one logs its own cause.
- A WOM name change renames only the renamed account's rows: its old RSN and its earlier names. The member's alts keep their leaderboard, ranking, snapshot, goal, frenzy and party rows, which a rename moved to the main's new name.
- A frenzy template save refuses a card item with no name, and an item listed twice on one card, with a message that names the card and the tier. A blank item kept its card from ever becoming a Frenzy card, and a repeated item scored each copy twice. One item on two cards is still allowed. A stored template stays as it is until its next save.
- A frenzy milestone for Theatre of Blood: HM counts from the linked WOM competition. The boss and activity tables both hold that metric, and the activity name hid the boss name, so the sync skipped the milestone and it stayed at 0.
- The frenzy boss list holds all WOM bosses. Brutus, Doom of Mokhaiotl, Mad Angel, Maggot King, Shellbane Gryphon and The Fractured Archive were missing, so no milestone could track them.
- A player who changes their RSN keeps their frenzy drops. The ClanSocket intake matches a drop to a signup by RSN, and the signup kept the old RSN, so the intake stored no submission for the player. A ClanSocket frame that names a known account hash with a new RSN now renames that player's signups and team rosters in active frenzy events before the drops are matched. The WOM name change cascade also renames them. A signup keeps its RSN when another signup of its event holds the new RSN, or takes it earlier in the same rename, because two signups under one name both score each drop.

### Added

- All frenzy cards have a Frenzy multiplier of 1.25. A card scores 1.25 times its points once each of its items has one copy, on top of the other unlocked multipliers. An item that needs several copies counts after its first one, and duplicates do not count. The standings, the team scores and the history apply it.
- Each step of the frenzy event history (`GET /frenzy/active/history`) carries `player_rsn`, the player whose approved submission made the step.
- Staff move the credit of a frenzy submission to another signup on its team (`PUT /frenzy/events/{event_id}/submissions/{submission_id}/credit`). The submission takes the signup's Discord user and RSN, and its status and points stay the same. The staff signup list carries each signup's `team_id`.
- Each frenzy team gets a drops channel in Discord. The bot reports its id as `drops_channel_id` in the team result, and migration 0083 stores it. Each feed line of a team's submission (Sent, Approved or Rejected) also goes to the bot as a `feed` command for that channel. The event feed webhook still gets all lines.
- A frenzy card can carry a points `multiplier`. A template save scales the card's item points by it, on top of the tier multiplier. The drop rates, the kill rates and the points of all other cards stay the same.

### Fixed

- The frenzy WOM sync sends WOM's own metric names. Kree'arra, Royal Titans, Tombs of Amascut: Expert and PvP Arena had names WOM does not know, so WOM refused each competition edit that added one, and no WOM progress reached the scores. Nightmare Zone, Rifts Closed, GOTR Runes Crafted and Combat Achievement Points have no WOM metric, so the sync no longer tracks them. The metric tables take their names from `wom.py`'s `Metric` enum, which api-backend now depends on for its names only. A stored leaderboard metric that is not a WOM metric is logged and left out.
- A refused WOM edit no longer stops the frenzy sync. The sync logs WOM's reply and scores the metrics and teams the competition holds. In the background sync, one failed event no longer skips the events after it.
- The clan Kree'arra KC board and the Tombs of Amascut raid total read WOM's metric names, so Kree'arra kills and Expert Mode kills count.
- A frenzy template save or version restore that renames a card or a tier keeps the card's drops. Drops are keyed by tier and card name, so a rename left the submissions and team progress under the old name, and the drops scored 0. The save now moves them to the new name in all events on the template. A card counts as renamed when its old name is gone and it shares the most items with exactly one new card.
- Staff can clear a frenzy event's WOM competition. The event update skipped a `null` WOM competition, so an emptied field kept the old id, and Create WOM Competition stayed refused. A cleared or swapped competition also drops the teams' gains from the old competition.

### Added

- A frenzy KC milestone can group bosses, such as `Callisto / Artio`. The WOM sync adds the kills of each boss of the group towards the one milestone, and the linked competition gets each boss's metric. A submitted entry for a group is refused as WOM-tracked. A template that names a boss both alone and in a group is refused, so no kill counts twice. A group holds at most 3 bosses.

### Fixed

- A scheduled competition run stored no WOM competition id. It read `id` from the top of WOM's create answer, which nests the competition under `competition`, so each run logged "created WOM comp None" and its results and token awards had no competition to read. The schedule service is split into its poll, run, results and listener steps.

- `POST /frenzy/clansocket/batches` refused a whole batch with 422 when one frame was outside the client's strict models: an `identity` without `sessionStart`, or an event type or account type the client does not know. OSRSClans then dropped all frames of that batch, loot included. The route now reads each frame alone, logs and skips a refused frame, and keeps the name of a refused `identity` frame. A 422 means only that the body has no `events` list.
- Each refused ClanSocket batch now logs its reason, and gunicorn writes an access log line for each request.

- A ClanSocket drop from an account with no `identity` event yet is no longer lost. A drop with an item on an active card waits in `clansocket_held_loot` (migration `0078`). The drop scores when an `identity` event names the account, if it is inside the event window. A held drop older than 30 days is removed. One `DELETE ... RETURNING` claims the held drops, so two workers never score the same drop twice.
- A frenzy game line removes `<` and `>` from the RSN, the item, the drop source and the staff note. Text from a player cannot add colour or icon tags to a line the clan sees.
- A frenzy multiplier never unlocked. Its requirement names bare items, but team progress is keyed `tier.source.item`, so the lookup always found 0. Scoring now sums each item name over all cards, and one of each required item unlocks the multiplier, whatever count the card asks for.

### Added

- `POST /frenzy/events/{id}/wom-competition` creates the event's WOM team competition, hosted by the group, and links it. The title is the event's name, the teams and players are ours, and the metrics are those the card tracks, or overall. It starts now, or at the event's start when that is later, because WOM refuses a start in the past, and ends at the event's end. Staff can move the start on WOM afterwards.
- Each WOM sync gives a team competition our teams and players when WOM's differ, so a rename, a draft pick or a roster change reaches WOM within 30 minutes or on Sync. Each signup keeps its WOM player id (migration `0082`), so a player who changes name mid-event keeps their gains and their team place under the new name. The Sync route no longer builds teams from WOM's.
- A frenzy team has a priority list and source flags (migration `0079`). `GET /frenzy/events/{id}/my-team/plan` returns both to a team member. `PUT .../my-team/priorities` replaces the ordered list, and only the team captain can use it. An entry names a card source, or one item on it, and the list holds at most 100 entries. `POST` and `DELETE .../my-team/source-flags` add and remove the caller's flag on a source they need items from. Only the team sees its flags. Staff read and replace any team's list at `.../teams/{slug}/plan` and `.../teams/{slug}/priorities`.
- `GET /frenzy/events/{id}/my-submissions` and the `POST` answer carry `auto_approved`, so the site can tell an auto accepted submission from one staff approved.
- `GET /frenzy/events/{id}/submissions` takes `likely_duplicate=true`. It keeps the manual item submissions sent while ClanSocket held the same drop: same event, team, player and item, a ClanSocket copy stored more than ten minutes after its drop, and the manual one sent between the drop and that store, ten minutes allowed on each side.
- A ClanSocket drop from an account that no frame names now scores in the same batch when OSRSClans lists the account among the clan's proven members (`GET /clans/{slug}/clansocket/members`). One request runs only when a batch carries loot from an unnamed account hash. A drop OSRSClans cannot prove still waits in `clansocket_held_loot`.
- A held or rejected frenzy submission sends its private game line to the account hash that OSRSClans proved for the RSN, when no ClanSocket frame stored one.
- A ClanSocket frame's `member` object (OSRSClans 1.15.7) names its account, as an `identity` event does. A null `member` names nothing. A malformed one is logged and skipped. The client pin is `osrsclans>=1.15.7`, which carries `member` in `additional_properties` until a release declares it.
- A frenzy card takes an optional `game_sources` list: more names the game sends for the card's drops, such as `Artio` on a Callisto card. A ClanSocket drop from one of them is sure.
- `PATCH /frenzy/events/{id}/submissions/{sid}` takes `tier`, `source_name` and `item_name` together, and moves an item submission to that card item. Staff use it when the ClanSocket intake matched a drop to the wrong card. 422 when the card has no such item, or when only some of the three are named. A move rescores the team. The body now refuses unknown fields.

### Changed

- No WOM call sends or reads a competition's deprecated single `metric` any more. Create and edit send `metrics`, competition details ask with the `metrics` query, and a competition's metric comes from its `metrics` list. The group competition list sets its own `metric` field from that list, so the site's answer keeps its shape. The dead `top5-progress` call is removed. The snapshot start backfill takes its player names from the poll's own fetch, in place of a second WOM read whose `date` WOM ignores.
- Competition progress reads WOM's `deltas` in place of the deprecated `progress` and `levels`, which WOM plans to remove. Each participant's progress is the delta WOM ranks by: the `"total"` entry of a competition with several metrics, or its only entry. This covers the competition details route, the per-metric cache, the snapshots, and the schedule's results and token awards. The numbers do not change, because WOM mirrors that same entry in `progress` today.
- A live WOM competition is read at most once every 30 minutes. The competition page's per-metric cache and the competition details cache keep a live competition's answer for 30 minutes. For frenzy, one Valkey key per competition holds the gap for the background sync and `POST /frenzy/events/{id}/sync-wom` together, and the route answers 429 with the minutes left.
- A frenzy template names each activity and milestone once, across both kinds and all milestone categories, case ignored. `POST` and `PUT /frenzy/templates` refuse a repeated name with 422.
- A frenzy activity or milestone that Wise Old Man tracks (a skill, a boss, a clue tier or a WOM activity, found by its name) counts the gains in the event's linked WOM competition, summed over the team roster by RSN. Its manual submissions are refused with 422 and no longer count. The new `frenzy_wom_sync` service reads each active event's competition once every 30 minutes, and `POST /frenzy/events/{id}/sync-wom` does the same on demand. Both first add any metric the card or the leaderboards need to the competition with `WOM_GROUP_KEY`. The sync route answers 409 when a metric is missing and no key is set. Migration `0081` adds `frenzy_teams.wom_progress`.
- A frenzy activity or milestone scores each reached tier's own points, `tier1_points` to `tier4_points`, in place of one `point_step` for all four tiers. All four tiers reached still apply the multiplier. Migration `0080` copies each `point_step` into the four tier points of every template and template version, so current scores do not move. A template carries `points_per_ehb`, the points per efficient hour that the editor fills the tier points from.
- A ClanSocket drop is sure, and approved where the event trusts ClanSocket, when its source matches the card name, one of the card's `game_sources` or the item's rate source. It is also sure when the item is on one card only. An item on several cards whose sources all disagree waits for staff review.
- A frenzy item's `required` is the number of copies that score its points, and `duplicate_required` is the number of copies after those that score half. Each copy adds its points, so 1 of 6 scores once. A `duplicate_required` of 0 gives no duplicate points. The stored item points stay as they are.
- `POST /frenzy/events/{id}/submissions` refuses with 422 a payload that names no entry on the event's card: an unknown tier, source, item, activity or milestone, a quantity under 1, or a value under 0. The detail names the first problem.
- The review and delete routes of frenzy submissions live in `submission_review.py`.
- A player's own frenzy submission answers 409 while the event is inactive or outside its start and end.
- A failed feed webhook post logs the status or the error kind only, never the webhook address or its token.
- A frenzy rejection needs a note: `PATCH .../submissions/{id}` with `rejected` and no note answers 422.
- `DELETE /frenzy/events/{id}` lives in `event_state.py`. The route stays the same.
- api-backend refuses to start without `CLANSOCKET_DESTINATION_SECRET`.
- The clan chat frame and line split live in `app/services/cc_chat_lines.py`, shared by `/ccdispatch`, the dispatch service and the Discord chat relay. The frames stay the same.
- The app lifespan is `app/lifespan.py` and its background services are built in `app/service_registry.py`. `app/main.py` keeps the app, its middleware and its routers.
- The staff submission list is `submission_list.py`, and the public and Discord standings share `_standings.py`. The routes and their answers stay the same.

### Added

- A signed-up player submits for their own frenzy team with `POST /frenzy/events/{id}/my-submissions`, lists their own with `GET`, and withdraws a pending one with `DELETE .../my-submissions/{submission_id}`. The entry must be on the event's card, and each submission carries one to five proof images the player uploaded. Migration `0077` adds `frenzy_submissions.proof_urls`.
- A frenzy event can hold a Discord webhook address (`feed_webhook_url`, set with `PATCH /frenzy/events/{id}`, Discord webhook addresses only). The webhook gets one line per sent, approved and rejected submission, from the site, from staff and from ClanSocket. Migration `0077` adds the column.
- Frenzy game chat lines go out through the OSRSClans ClanSocket broadcast route (`osrsclans` 1.15.6), with the clan token `OSRSCLANS_CLAN_TOKEN` for the clan `OSRSCLANS_CLAN_SLUG`. api-backend refuses to start without either. An accepted submission (auto-approved, or approved by staff) is announced to the whole clan: "Frenzy: {rsn} - Submission for {item} from {source} auto accepted" or "... approved by staff". A ClanSocket drop or a player's site submission held for review, and a staff rejection, go to that player alone, by the account hash ClanSocket reported for the RSN: "Frenzy: Submission for {item} from {source} held for manual review by staff", or "... rejected by staff: {note}". A player with no known hash gets no line. Staff-entered submissions send no game line. The sender `Frenzy:` shows in orange (`c95f00`), and the outcome in green (`2f8f37`, accepted or approved), amber (`a86a00`, held) or red (`c81e1e`, rejected), through game `<col>` tags. A line stays within 200 characters, tags counted: past that, its RSN, item, source and staff note are cut to fair shares, each cut part ending in `...`, and the fixed words stay whole. Migration `0077` indexes `clansocket_accounts` by lower-case RSN.
- Staff send a typed game broadcast to the whole clan with `POST /frenzy/broadcasts` (`frenzy.admin` edit, 1 to 200 characters, sent as written through the OSRSClans broadcast route). The answer is `{delivered}`, the plugins that showed it. 502 when OSRSClans does not take it.
- The staff submission list carries `proof_urls` on each submission and `status_counts` for the whole event.
- A member's own frenzy signup (`my_signup` and the signup answer) carries `team_id`, null while the signup is unplaced.
- Staff build, re-sync and tear down a frenzy event's Discord channels with `POST /frenzy/events/{id}/discord/{setup,sync,teardown}`, and read the state at `GET /frenzy/events/{id}/discord`. Each route publishes the full shape on Valkey `foundry:frenzy_discord`. discord-server reports the ids to `POST .../discord/result` with the service key. Migration `0075` stores the ids in `frenzy_discord_events` and `frenzy_discord_teams`.
- The frenzy standings card: a submission added, reviewed or deleted, a team change, a draw, a reset and a WOM team sync publish a `standings` command with the ranked approved and pending points. The first bot report with a standings channel asks for the card. The bot reports the card's message id to `POST /frenzy/events/{id}/discord/standings` with the service key. Migration `0076` adds `frenzy_discord_events.standings_message_id`.
- The frenzy ClanSocket intake is live: `POST /frenzy/clansocket/batches` takes a batch OSRSClans signs with `CLANSOCKET_DESTINATION_SECRET`, maps each account to its RSN from `identity` events, and stores each loot drop that matches a card item as an item submission for the player's team. A drop whose item and source match is approved when the event trusts `clansocket`, else it waits for staff review. A retried delivery adds nothing. Each event that gains a submission redraws its Discord standings card.
- Each frenzy Discord command carries `claimed_ids`, the Discord ids recorded for other events, so a setup never claims another event's objects.
- `GET /frenzy/discord/commands` (service key) lists a sync and a standings command for each frenzy event that has Discord channels. discord-server runs them on start.
- A frenzy event holds its rules (`rules`, at most 3800 characters), set with `PATCH /frenzy/events/{id}`. The bot posts them in the rules channel.
- A team rename, a new or deleted team, a draft pick, a move, a sub, a dropped member, a WOM team sync and a rules change publish a sync when the event has Discord channels. A team delete and a draft reset publish `teardown_team` before the team rows go.

### Fixed

- A frenzy submission that staff moved from approved back to pending kept its points. Each status change now rescores the team.
- Two frenzy draft picks sent at the same moment could both land on one pick number. Each change to a draft now locks its row, so the second pick gets 409.
- A frenzy draft could be drawn with fewer than two captains after staff dropped a captain. The draw now answers 409.
- Starting a frenzy draft with an empty pool left it in picking with nothing to pick. It now completes at once.
- A member who signed up after the frenzy draft completed could not withdraw or edit the signup before staff placed them. The signup is now free until staff put it on a team.

### Security

- The API signs and checks its tokens with PyJWT 2.15 instead of python-jose. python-jose has an open critical advisory with no fix, and it pulls in pyasn1, which has four high advisories.
- The API refuses to start when `JWT_SECRET` is unset. It no longer signs tokens with a known default key.
- The locked dependencies take the fixed releases of Pillow (13.0.0), certifi, anyio, urllib3, dnspython, filelock, Mako and virtualenv. Pillow reads uploaded images for thumbnails.

### Added

- Staff edit a frenzy signup with `PATCH /frenzy/events/{id}/signups/{signup_id}` at every draft stage. The body moves the signup to another linked account of its member, or sets the captain wish or the time zone. A drafted member's team lists the new RSN.
- `GET /frenzy/events/{id}/signups/{signup_id}/accounts` lists the linked accounts of the signup's member, with `in_use` on the signup's account.
- Staff drop a frenzy signup with `DELETE /frenzy/events/{id}/signups/{signup_id}` at every draft stage. A drafted member leaves their team. A chosen captain leaves the draft setup. After the draw, a captain answers 409.
- Staff put a member onto a team after a complete draft with `POST /frenzy/events/{id}/draft/subs`. The member keeps an existing signup, or gets a new one under their primary account. The pick kind is `sub`, and a sub comes last in the team roster.
- `GET /frenzy/events/{id}/draft/subs/candidates?search=&limit=` lists members with a linked account and no team, members with a signup first.
- `GET /frenzy/active/signups` lists the active event's signups to all callers, with each member's RSN, time zone, in-game clan rank, ranking points and captain wish, strongest first as the draft pool orders them. It answers 404 with no active event.
- A frenzy draft member carries `clan_rank`, the in-game clan rank from the WOM sync (such as `"sapphire"`), in place of `rank`, the ranking tier. `clan_rank` is null for an RSN outside the clan. `points` and the strongest-first order still come from the ranking.
- `GET /reference/osrs/images/{items|npcs|sprites}/{id}.{webp|svg}` serves OSRSClans images through Foundry. The first request for an image fetches it once and keeps a copy on the uploads volume, and later requests read the copy. `scale` and `frame` pass through, a missing image is remembered for an hour, and answers carry a week's browser cache. Every OSRS image link the API returns points at this route, at the new `PUBLIC_API_URL` setting, which compose fills from `API_BACKEND_URL`. The API refuses to start without it. Migration `0073` rewrites the stored OSRSClans image links to the route.
- The image route takes only the scales OSRSClans serves for each kind, a frame only for a sprite, and an NPC image only as WebP; any other ask answers 422 without an upstream call. It keeps one copy per image, whatever way the default scale is written, and no copy over 2 MB.
- A failed OSRSClans call (a timeout, a 429, a 502, a 503 or a 504) pauses all OSRSClans calls for 30 seconds, or for its `Retry-After` up to 5 minutes. While the pause runs, every OSRSClans route answers 503 with `Retry-After` at once, without a request. Identical OSRSClans queries in flight in one worker share one request.
- `GET /frenzy/active/board` returns the active event's tiers, activities, milestones and multipliers to all callers, or 404 with no active event.
- `GET /reference/loot-rates/collection-log/pages?q=` lists the collection log pages whose name holds the search, without regard to case, apostrophes or punctuation, so "kril" finds "K'ril Tsutsaroth" and "vetion" finds "Vet'ion and Calvar'ion". `/collection-log?name=` matches the page name the same way.
- `GET /reference/loot-rates/collection-log?name=` returns the drops of one collection log page from all sources that fill it, such as both Ancient chest modes for Chambers of Xeric. Loot rate rows carry `collection_log` and `collection_log_page`, and drop sources carry `collection_log_page` and `collection_log_rows`, from OSRSClans 1.14.5.
- Frenzy captain draft. `PUT /frenzy/events/{event_id}/draft` sets the mode (`full` or `top_picks`), the top picks per captain and the captains. `POST .../draft/draw` draws a random round-1 order and makes one team per captain. `POST .../draft/start` opens pick 1. These need `frenzy.admin`/`edit`. `POST .../draft/picks` takes a pick from the captain whose turn it is or from staff, in snake order. In Top Picks mode the last top pick hands out the rest of the pool by continuing the snake, highest ranking points first. `POST .../draft/moves` moves a member between teams after the draft and before the event starts. `DELETE .../draft` removes the draft and its teams. `GET .../draft` is public. The `/frenzy/draft/live` socket sends the event id on each change. Migration `0069` adds `frenzy_drafts` and the signup's `wants_captain`, team and pick columns.
- A frenzy signup carries the member's IANA `timezone`. `POST` and `PATCH /frenzy/events/{event_id}/signup` set it and refuse an unknown zone with 422, `MyFrenzySignup` returns it, and each member in the draft view carries it, null when unknown. Migration `0070` adds the column.
- A frenzy signup carries `wants_captain`. `POST` and `PATCH /frenzy/events/{event_id}/signup` set it. The staff signup list carries each signup's `id` and `wants_captain`. A signup cannot change or withdraw once the order is drawn, or while staff hold it as a captain.
- Frenzy signups: `POST`, `PATCH` and `DELETE /frenzy/events/{event_id}/signup` let a member sign up for an event under one of their linked RSNs, switch account and withdraw. A signup needs the event's new `signups_open` setting, which `PATCH /frenzy/events/{event_id}` sets. `GET /frenzy/events/{event_id}/signups` lists the signups for staff with `frenzy.admin`/`edit`. `GET /frenzy/active` carries `signups_open` and, for a signed-in caller, `my_signup`. Migration `0068` adds the `frenzy_signups` table and the `signups_open` column.
- `GET /reference/osrs/npcs?q=` and `GET /reference/osrs/sprites?q=` return OSRSClans NPCs and interface sprites by name, each with its image URL
- `GET /reference/kill-rates`, `GET`, `PUT` and `DELETE /reference/kill-rates/{source}` keep a staff-set kill rate for an OSRSClans drop source that has none. Each rate carries `set_by_name`. Setting and removing a rate needs `frenzy.admin`/`edit`.
- A `/reference/loot-rates` row carries `image_url`, the OSRSClans image of its item, or null for a row with no item.
- `/reference/loot-rates` and `/reference/loot-rates/sources` fill a null `kills_per_hour` from the staff-set rate of the source and mark it `kill_rate_source: "foundry"`. A source with an OSRSClans rate keeps that rate.
- `GET /reference/osrs/items`, `/reference/osrs/items/names`, `/reference/osrs/items/{item_id}`, `/reference/osrs/items/{item_id}/variants`, `/reference/osrs/sprite-frames`, `/reference/osrs/sprite-frames/{sprite_id}` and `/reference/osrs/sprites/categories` serve OSRSClans items and sprites to the asset manager. Each image URL is an OSRSClans image.

### Changed

- The API reads OSRSClans through the `osrsclans` client library (1.15.3). The library builds each route, query and enum, and raises a typed error for each refusal. The `/reference/*` answers keep their shapes.
- The API sends its HTTP requests with `httpx2`, which replaces `httpx`. The test client no longer raises the starlette deprecation warning for `httpx`.
- `GET /clan/wom-stats` carries `tfa_kc`, the clan's summed The Fractured Archive kills from WOM. Migration `0072` adds the column. A raid total no longer counts WOM's -1 for an unranked player.
- A frenzy tier carries `order` and `multiplier`. A tier's multiplier scales its items' points above the base from the cap, so Medium at 1.1 scores 10% more. Saving sets each tier's `order` to its place, and team scores list the tiers in that order. The stored key order is not used, because Postgres JSONB sorts object keys.
- Saving or reverting a frenzy template sets each item's points on the server. All items at full completion, duplicates included, share a fixed cap of 1,000,000 points by hours per drop. Multipliers are outside the cap. An item with no drop rate or no kill rate scores 0. A save drops the stored `budget_pct` and `points_locked` keys.
- Frenzy scores are whole numbers. Item, duplicate, activity, milestone and multiplied card points round to the nearest whole number, with .5 rounding up.
- Every frenzy staff route checks the `frenzy.admin` page permission in place of `frenzy`, matching tile race's `tilerace.admin`. Migration `0067` adds every role holding `frenzy`/`edit` to `frenzy.admin`/`edit`, so no role loses frenzy management.
- `GET /frenzy/osrs/items` and `GET /tilerace/osrs/npcs` search OSRSClans. An NPC result carries its OSRSClans still in place of a Wiki image, and both answer 502 when OSRSClans does not.
- Migration `0066` rewrites stored `/osrs-cache/item-icons/*` and `/osrs-cache/sprites/*` links in templates, teams, tiles, badges and guide text to OSRSClans images.

### Fixed

- `GET /reference/osrs/npcs`, `GET /reference/osrs/sprites`, `GET /frenzy/osrs/items` and the collection log page search match names fuzzily: case, accents, apostrophes, hyphens, underscores and other marks do not count, so "kril" finds "K'ril Tsutsaroth". The best match comes first: the exact name, then names that start with the search, then names with a word that starts with it, then the rest. Foundry matches against OSRSClans' item, NPC and sprite lists, so a search no longer calls OSRSClans. Each worker builds these indexes when the API starts and rebuilds them in the background every 50 minutes, so no search waits for a build. A failed build keeps the last indexes and retries after a minute. An NPC result no longer carries `combat_level`, and an item result no longer carries `members`.
- `GET /frenzy/osrs/items` lists each item name once, the lowest id first, with the exact match and the names that start with the search ahead of the rest
- A frenzy signup's time zone check works on a host with no system time zone data, such as Windows, through the `tzdata` package
- Clan chat broadcasts with game variable tags store the correct item, value and player
- Level-up, XP and pet broadcasts with game variable tags store their own event type
- `POST /ccingest` resolves the `<lt>`, `<gt>` and `<at>` escapes before it parses, dedupes or stores the message
- Loot, collection log and personal-best broadcasts with game variable tags update the loot total, the collection log and the personal-best leaderboard

### Removed

- `POST /frenzy/calculate-points` and the template `total_point_cap` field. Migration `0071` drops the `total_point_cap` column.
- The OSRS Wiki drop table scrape (`LootTablesService` and its `loot_tables` service toggle), `GET /reference/loot/sources`, `GET /reference/loot/sources/{slug}` and `GET /reference/loot/items/{item_id}`. Drop tables come from `/reference/loot-rates`. Migration `0065` drops the `loot_sources` and `loot_drops` tables.
- Every `/osrs-cache/*` route, including the world map data routes. OSRS data comes from `/reference/*` and images from OSRSClans. The `OSRS_CACHE_SERVICE_URL`, `MAP_TILES_BASE_URL` and `API_BACKEND_URL` settings are no longer read.

## [1.17.1] - 2026-09-04

### Fixed

- Every JSON route under `/osrs-cache/*` now answers with
  `Access-Control-Allow-Origin: *`, so a site other than ironfoundry.cc can fetch
  the item and NPC name maps. Only the image routes carried the header, and the
  app-wide CORS middleware names the frontend origins alone, so a third-party page
  could show an item icon but never resolve its name - the browser blocked
  `/items/names`, `/npcs/names` and `/meta` before the page saw a byte. Requests
  from the frontend origin still get that origin back with
  `Access-Control-Allow-Credentials`, unchanged.

## [1.17.0] - 2026-09-02

### Removed

- `POST /ironclad/sanitize/deaths` and the whole `ironclad` tag. The Ironclad clan
  has built its own replacement, so the Dink death ingest we hosted for them - WOM
  membership check, mention and URL stripping, webhook forward - has no consumer.
  `IRONCLAD_WEBHOOK_URL` goes with it, out of the compose file, `.env.example` and
  the README. The value can be retired from Infisical.

## [1.16.1] - 2026-09-02

### Fixed

- The tile editor's NPC search returned nothing for every term. It queried the OSRS
  Wiki with `action=cargoquery`, and the wiki has dropped that extension; the wiki
  answers HTTP 200 with an error body, so the endpoint saw no exception and returned
  an empty list. Names and ids now come from our own cache, which is where NPC names
  belong, and the wiki is asked only for the artwork it alone has. A wiki failure now
  costs the picture, not the result: the NPC still comes back with `icon_url` empty.
  Forms of one NPC collapse to a single entry - the id carrying a combat level, so
  "Vorkath" is the dragon rather than one of its four cutscene shells - and names
  starting with the query rank first.

## [1.16.0] - 2026-09-01

### Added

- `GET /osrs-cache/npcs/{npc_id}` returns one NPC definition, and
  `GET /osrs-cache/npcs/names` the full id to name map, so a list surface resolves
  names in one call instead of one request per row. Both existed on the cache
  service and were unreachable from a browser.
- `GET /osrs-cache/gamevals` and `GET /osrs-cache/gamevals/{namespace}/{entry_id}`
  expose the cache's internal Jagex symbol names, the `npcs` namespace included.

## [1.15.0] - 2026-08-18

### Changed

- The tile race recap speaks of participants and tiles. `totals.racers` is now
  `totals.participants`, `totals.removed_racers` is `totals.removed_participants`
  and each roster entry's `tiles_proved` is `tiles_proven`. The only consumer is
  the web app, which ships with it. `proof_urls` on a submission keeps its name:
  that field is the image, not the tile it proves.

## [1.14.1] - 2026-08-18

### Fixed

- Stopping a tile race event now shows its recap, whatever the board looks like.
  `GET /tilerace/active`'s fallback wanted `is_finished` or a passed `ends_at`,
  and `is_finished` is set by an end pad only when that pad's `ends_game`
  trigger is on - so an event raced to a pad that does not end the game, then
  stopped, returned a 404 and the page said "no active tile race". The fallback
  now also accepts an event with at least one roll, which is what makes stopping
  sufficient. Rolls rather than "not active" so a draft nobody has rolled on
  cannot take the page. `POST /tilerace/events/{id}/deactivate` stamps
  `updated_at`, so the event just stopped is the one the fallback picks.

## [1.14.0] - 2026-08-18

### Added

- `PATCH /tilerace/events/{id}` accepts `winner_team_id`, so staff can end an
  event and name who won it. `is_finished` was only ever set by a finish pad,
  and only when that pad's `ends_game` trigger was on - an event raced to a pad
  that does not end the game had no way to conclude, and a pad that ends the
  game credits whichever team stepped on it first, which is not always the
  answer. The team must belong to the event; anything else is a 404. Setting
  `is_finished` false still clears the winner.

### Fixed

- `GET /tilerace/active` now falls back to an event whose `ends_at` has passed,
  not only to one flagged `is_finished`. Staff stop an event by deactivating it,
  which cleared `is_active` and left the endpoint with nothing to return, so the
  page showed "no active tile race" and the recap never appeared. An event that
  was only deactivated - the way staff switch which event is live - still stays
  hidden.

## [1.13.0] - 2026-08-18

### Added

- `GET /tilerace/events/{event_id}/recap` returns a finished event's graphs,
  final standings and top contributors to any caller. It is unauthenticated and
  aggregated server-side, so only counts and time series leave the API - never a
  proof URL, a review note, a thread id or a Discord id. Until now every number
  a recap needs sat behind auth: rolls and completions required a signed-in
  caller and submissions required `tilerace.admin`. The payload also names the
  event that takes over (`next_event`), running or still to start, so a page can
  tell "the race is over" from "the next one starts in a week".
- Racers removed from the roster during an event are dropped from every
  submission count in that recap. Their rows survive in `tilerace_submissions`
  but only a surviving `tilerace_signups` row makes a submission countable, and
  `totals.removed_racers` states how many authors were dropped. Team positions,
  roll counts and tiles cleared are unaffected: a roll belongs to the team, and
  a cleared tile stays cleared.

### Fixed

- The integration suite no longer fails at random with `DeadlockDetectedError`.
  The app boots once per worker and its metrics, party expiry and music services
  keep writing for the whole session, so the between-test `TRUNCATE` - which
  takes an AccessExclusiveLock on every table at once - deadlocked against a
  background transaction already holding a row lock. Postgres kills one side
  arbitrarily, which failed whichever test happened to be resetting. The
  truncation now retries on a transient lock SQLSTATE (`40P01`, `55P03`,
  `40001`) and still surfaces any other error at once.

## [1.12.1] - 2026-08-03

### Fixed

- A tile race trap now costs the team the ground it took. Springing a trap moved
  the team's marker backwards and nothing else, so every completion row across
  the stretch they were thrown back over still read as claimed: the roll gate
  waved each roll back up the board straight through, and the Submit button
  found every requirement leaf already covered, leaving no way to re-prove those
  tiles. A backwards landing now clears the team's completions and submissions
  across the whole span, from where they came to rest up to the tile that threw
  them back, and the roll response reports the reopened positions as
  `tiles_reset`. Any backwards `snakes_ladders` jump is handled the same way.

## [1.12.0] - 2026-08-02

### Changed

- `GET /tilerace/events/{event_id}/rolls` returns the event's full roll history
  when `limit` is omitted. The parameter defaulted to 25 and was clamped to 100,
  so the web roll feed could not show older rolls at all. `limit` is now
  optional and only caps the page when a caller passes it (`>= 1`).

### Fixed

- Flipping a background service from the control panel now takes effect in every
  worker. `PUT /config/services/toggles/{service_key}` started or stopped the
  service in whichever worker served the request, so with three gunicorn workers
  a toggle reached one of them and the other two kept running the opposite of
  what the panel showed. The endpoint persists the toggle and publishes on
  `foundry:service_toggles`; `ToggleDispatchService`, running in every worker,
  applies it. The dispatcher is deliberately outside the toggle registry - it
  cannot be used to switch itself off.
- Clan-chat dispatches now reach every connected RuneLite client. Gunicorn runs
  three workers, each with its own in-process connection manager, but
  `POST /ccdispatch` broadcast straight into whichever worker served the
  request - so a message found a given client roughly one time in three. The
  endpoint publishes on `foundry:ccdispatch` instead, and a subscriber in every
  worker delivers to the sockets it holds, which is how the Discord side has
  always worked. A dedicated channel rather than `foundry:discord_chat`, whose
  consumer also runs the spacebar-check accounting.
- `GET`ting a targeted dispatch's 404 is truthful again across workers: which
  connections are attached now lives in Valkey (`WsRegistry`) rather than in one
  worker's memory, scored by a heartbeat so a crashed worker's entries age out
  instead of leaking.
- WebSocket metrics stopped under-reporting. All three workers wrote their own
  `metric_records` row each minute holding only their own share, and the
  `service_status` upsert was last-writer-wins. One worker now takes a Valkey
  lease per interval and writes a single row with cluster-wide counts; dispatch
  tallies go through a shared counter, so they are conserved rather than sampled.

### Changed

- The integration suite runs in 20s instead of 244s. Its truncation fixture used
  to build a fresh engine per test and issue one `TRUNCATE` per table, ~91 round
  trips against 90 tables, and the app rebooted its whole lifespan for every
  test. The table list is now resolved once and truncated in a single statement
  on a session-scoped engine, and the app boots once per worker. It also takes
  its Postgres and Valkey from the test runner when offered
  (`TEST_DATABASE_URL` / `TEST_VALKEY_URI`), cloning a migrated template
  database per pytest-xdist worker rather than running Alembic each time.

## [1.11.0] - 2026-08-02

### Security

- `GET /tilerace/active`, the one unauthenticated tile race route, now returns a
  masked board. Fog of war is enforced on the server: a path cell beyond the
  furthest team is reduced to `{cell_x, cell_y, path_position}` before any tile
  is embedded, so its title, description, requirement and modifiers - traps,
  snakes/ladders targets, sabotage amounts - can no longer be scraped ahead of
  the race. Previously fog was applied only by the browser and the whole
  unrevealed board shipped to any caller. The response also drops the event and
  per-team Discord ids, `discord_permissions`, each team's `pending_effects`,
  and the `signups[]` roster; `teams[].members` is now `{rsn, is_captain}` only.
  A signed-in caller gets `my_signup` and `my_team_id` in place of the roster,
  and everyone gets `signup_count`. Staff keep the full shape on
  `GET /tilerace/events/{id}`.

## [1.10.0] - 2026-08-01

### Fixed

- A tile whose requirement is an "any one of" group no longer reads as several
  outstanding items. The submission context counted unticked leaves, which is
  the wrong question for an `or`: it now sends `outstanding`, the number of
  further submissions actually required, where an `or` costs its cheapest branch
  and a `not` costs nothing. Each leaf carries `needed`, true only while proving
  it would bring the tile closer to satisfied - so every branch of an unproved
  choice is offered, the moment one lands the rest stop being asked for, and a
  leaf under a `not` is never asked for at all. The context also carries
  `requirement_lines`, the tree rendered with its "Any one of:" headings and
  submitted leaves struck through, so the bot prints the shape instead of
  flattening it.

### Changed

- Requirement evaluation moved out of `_requirement_leaves` into
  `_requirement_state`, which owns `is_satisfied`, `outstanding_count` and
  `leaf_catalog`. Key derivation and "what does this team still owe" are
  different questions and the module was over the size limit.

## [1.9.0] - 2026-08-01

### Added

- A `trap` cell modifier. Landing on it rolls the trap's own dice - count and
  faces are fixed when the trap is placed, not taken from the board's roll - and
  walks the team back that many tiles, never past the start. The setback is
  counted from the cell's own `path_position`, so a jump sharing the cell cannot
  shift it. Each team springs a given trap cell once and the sprung positions
  are kept in `pending_effects.traps_sprung`, so a board may carry several traps
  and every one of them still bites. A trap cell carries no `tile_id` and so
  never gates a roll - a team parked on a spent trap rolls on without staff
  review. The team's Discord channel is told what the trap rolled and where it
  landed them, and a trap they have already sprung says so instead.

## [1.8.0] - 2026-08-01

### Added

- A roll publishes a `roll` command on the tile race Discord channel, so the
  rolling team's own channel gets the result and the tile they landed on. The
  requirement tree is rendered to text here rather than in the bot, which holds
  no tile race state: `or` reads as "Any one of", `not` as "Without", and a
  top-level `and` is flattened. Landing effects - snakes and ladders, extra
  rolls, skipped turns, the end pad - are worded for the team as well. Nothing
  is reported back, and a team with no provisioned channel publishes nothing.
  Publishing happens after the commit and swallows its own failures, so a
  Discord outage can never cost a roll that is already recorded.

## [1.7.0] - 2026-08-01

### Added

- Tile race submissions. `tilerace_submissions` records one row per requirement
  leaf a team proves, with its re-hosted screenshots, and drives the board:
  `GET /tilerace/submissions/context`, `POST /tilerace/events/{id}/submissions`
  and `POST .../submissions/threads/{thread_id}/review` are the service-key half
  discord-server calls; `GET .../submissions`, `PATCH .../submissions/{id}` and
  `DELETE .../submissions/{id}` are the staff review queue.
- Requirement leaves get stable content-derived keys (`_requirement_leaves.py`),
  so reordering a tile's items or editing an unrelated branch leaves existing
  submissions pointing at the same leaf. `or` and `not` nodes are evaluated as a
  tree rather than counted.
- `tilerace_events.discord_submissions_channel_id`: the provisioning command and
  its result now carry an event-wide `#submissions` channel every team can see.

### Changed

- A roll is unlocked by a *claim*, not by staff approval. A tile counts as
  claimed once every requirement leaf carries a submission that has not been
  rejected, matching the rules teams were given: roll as soon as you claim, and
  get rolled back if the proof does not hold up.
- `tilerace_tile_completions` carries a `status` (`claimed` / `approved` /
  `rejected`), so the board has one state source. Existing staff-set rows are
  `approved`.
- Rejecting or deleting a submission sends the team back to the tile it was
  proving and stores where it had reached in `tilerace_teams.furthest_position`;
  claiming that tile again hands the position back.

## [1.6.0] - 2026-08-01

### Added

- Staff can switch which of a member's linked RSNs a tile race entry races
  under, after the teams are drawn. `PATCH /tilerace/events/{id}/roster/{user}`
  takes `account_id`, moving the RSN and its ranking score without touching the
  team assignment or the captain badge, and `GET .../roster/{user}/accounts`
  lists the member's linked RSNs for the picker. A raw `rsn` still works for
  staff-added members with no linked account and now drops the stale account
  link rather than leaving it pointing at a different name.
- Elevated Discord permissions for tile race teams inside their own managed
  channels, event-wide, via `PATCH /tilerace/events/{id}/discord/permissions`:
  `pin_messages`, `manage_messages`, `mention_everyone`, `manage_threads`,
  `manage_channel` and `voice_moderation`. Stored on
  `tilerace_events.discord_permissions` (migration `0062`), reported by the
  event payload, and carried in every provisioning command so a change is
  applied to the channels that already exist - never a teardown. Each toggle
  only grants; switching one off returns the flag to inherited rather than
  denying it.

### Fixed

- The tile race Discord contract tests read the monorepo-root `fixtures/` at
  import time, which raised `FileNotFoundError` during collection in this
  repository's own CI, where only this submodule is checked out. The run aborted
  before any of the 606 selected tests executed, and had done so on every push
  since `0061` landed. Both files now carry the same guard the other
  shared-fixture suites use - `skipif` on the fixtures directory, with the read
  inside a helper, since a module-level read happens before `pytestmark` can
  skip anything.

## [1.5.1] - 2026-08-01

### Security

- cryptography 46.0.7 -> 50.0.0, starlette 1.0.1 -> 1.3.1, python-multipart
  0.0.27 -> 0.0.32, pydantic-settings 2.13.1 -> 2.14.2, pyasn1 0.6.3 -> 0.6.4
  and idna 3.11 -> 3.18, clearing all 13 Dependabot advisories. Lockfile only -
  no declared constraint moved. The cryptography advisory needs 48.0.1, so
  staying on 46.x was not an option; `python-jose[cryptography] 3.5.0` declares
  `cryptography>=3.4.0` with no ceiling and fastapi 0.138.0 declares
  `starlette>=0.46.0` with no ceiling, so neither jump required a parent bump.

### Fixed

- The member snapshot integration fixture sets `users.updated_at`. The column
  is `nullable=False` with no server default, so seeding a `User` without it
  failed on a not-null violation before the endpoint was ever reached. The
  roster fixtures were corrected in 1.4.0; this one was missed.

## [1.5.0] - 2026-07-31

### Added

- Tile race rolling can be paused. `rolls_paused` on the event blocks every
  team's roll with a 409 without ending the game, so a board can be fixed or a
  dispute settled without resorting to finishing the event. It is checked after
  the game-over gate, so a finished event still reports "Game over".
- Tile race Discord provisioning: `POST .../discord/setup`, `.../discord/sync`
  and `.../discord/teardown` publish a command on `foundry:tilerace_discord`
  for discord-server to act on, and `POST .../discord/result` is the
  service-key callback it reports the created (or cleared) ids back through.
  The command always carries the full desired shape rather than a diff, so an
  extra sync is harmless. Role, channel and category ids are stored on the
  event and team rows; the seam is pinned by `fixtures/tilerace_discord.json`.
- Anything that changes a roster or a team name now pushes to Discord when the
  event is provisioned - team rename, roster add, move, captain change, remove,
  team generation and reset. Without it a member dropped from a roster on the
  site kept the role and the channel access that came with it. Deleting a team
  emits a targeted `teardown_team` so its role and channels go with it instead
  of lingering in the guild with nothing pointing at them.

### Changed

- `_helpers.py` is split: the pure serializers move to `_serializers.py`,
  leaving the session-bound helpers behind. Both files were over the size limit
  with the new fields added.

## [1.4.0] - 2026-07-31

### Changed

- Tile race team generation now balances score mass instead of draft position.
  Ranking points are heavily right-skewed, and the snake order only compensated
  the team holding the top player with the worst pick of the next round, which
  left team averages decaying monotonically from first team to last - 302,440
  against 156,039 on a real 17-team draft. Each pick now lands on whichever
  open team has the lowest average, cutting the worst-to-best spread from 2.12x
  to 1.39x on a comparably skewed pool.
- `team_size` remains a hard maximum, but the remainder is spread one member at
  a time across the leading teams rather than dumped into a final runt team.
  Thirteen signups at size four now yield `[4, 3, 3, 3]`, not `[4, 4, 4, 1]`,
  so no team's average rests on a single member.

### Fixed

- The tile race roster integration fixtures seeded a `User` without
  `updated_at` and read an event id after the commit that expired it, failing
  with `NotNullViolationError` and `MissingGreenlet` before reaching any
  assertion.

## [1.3.0] - 2026-07-31

### Added

- Tile race team generation: `POST /tilerace/events/{id}/teams/generate` takes
  `{team_size, balance_raids_kc, raids_kc_threshold}` and builds the teams from
  the signup pool, so teams no longer have to be created by hand first.
  `team_size` is a hard maximum - `ceil(n / size)` teams, the last one taking
  the remainder - and existing teams keep their name, colour and icon.
  `balance_raids_kc` swaps members between teams until every team holds someone
  whose highest CoX/ToB/ToA kill count meets the threshold, where the supply of
  raiders allows.
- `POST /tilerace/events/{id}/teams/reset` returns an event to bare signups by
  unassigning every member, and staff roster management arrives alongside it:
  `GET /tilerace/events/{id}/roster/candidates`, `POST .../roster`,
  `PATCH .../roster/{discord_user_id}` (move team, set captain, correct RSN) and
  `DELETE .../roster/{discord_user_id}`. Staff can place a member who never
  signed up, which is how replacements get added.
- A tile race team holds at most one captain, enforced by a partial unique index
  on `tilerace_signups (team_id) WHERE is_captain`. Appointing a captain via
  `PATCH .../roster/{discord_user_id}` demotes whoever held it, moving a captain
  to another team drops the badge unless the same request re-appoints them, and
  a losing race returns 409 rather than a 500. Any member of a team can be
  appointed - the signup-time `wants_captain` flag only seeds the first pick
  during generation.
- Team and signup payloads carry `raids_kc` (highest single-raid KC from
  `player_snapshots`); signups also carry `team_id`, `is_captain` and
  `added_by_staff`, and events carry `team_size`.
- `GET /members/me/snapshot` returns `ehp` and `ehb`, and its `skills` map now
  carries `overall`. Migration `0059` adds the two columns to
  `player_snapshots`; the ranking service reads the values WOM already computes
  per account type off the bulk-hiscores `player` object. The ranking input
  stays filtered to the configured skills, so scoring is unchanged.

### Changed

- Tile race rosters now live on `tilerace_signups` (`team_id` FK with
  `ON DELETE SET NULL`, plus `is_captain` and `added_by_staff`); migration `0060`
  backfills rows from the `tilerace_teams.members` JSONB and drops that column.
  Team rosters are derived from signups at serialize time, so team operations
  are reversible: deleting a team returns its members to the unassigned pool
  instead of destroying them.

### Removed

- `POST /tilerace/events/{id}/teams/scramble`, replaced by `.../teams/generate`.
  Scramble deleted every signup row after assigning teams, which made the
  transition to teams a one-way door - there was no way back to bare signups and
  no way to inspect or adjust the pool afterwards.

## [1.2.0] - 2026-07-29

### Added

- Saved and queued tracks carry cover art. `TrackIn` gains `artwork`, migration
  `0058` adds the column, and it travels on the `add` command as well. The art
  could not be recovered later: a saved track re-resolves its audio at play time
  and lands on a mirror whose own cover is not the one the user picked.
- `ActivityOut.actor_name`, stamped by discord-utils, for the same reason
  `SessionTrack.requester_name` is.
- `SessionTrack.requester_name`, stamped by discord-utils. This service cannot
  produce it - the `users` table only knows people who have logged into the
  website, and nothing here can see a per-server nickname - so the name crosses
  the seam with the track or not at all.
- `GET /music/sessions/{id}/history`: what a session has already played, newest
  first. The Discord panel shows the last ten because that is what fits in two
  rows of buttons; the website is given the whole list the bot still keeps, and
  each entry carries the track metadata rather than a rendered line so it can be
  queued again or saved to a playlist.
- Clan listening stats. `MusicStatsService` consumes the `music:events` Valkey
  stream through a consumer group and writes `music_counters` and
  `music_track_plays` - the two tables migration `0057` created and nothing
  filled until now. A stream rather than pubsub so playback never blocks on a
  database write and a restart loses nothing that happened while it was down.
- `GET /music/stats` and `GET /music/stats/top-tracks`: minutes listened, tracks
  played, skips, sessions, the source split and the most-played recordings.
  Nothing is per member and nothing can be - the rows carry a guild and a track
  and never a user id, so there is no filter to forget.
- Top tracks are keyed on the ISRC where the source gave one and on a digest of
  the normalised metadata where it did not. Keying on the source identifier
  would list the same song once per source.
- `music_stats` joins the service toggles, so the consumer can be stopped
  without stopping the API.

### Changed

- Every message is claimed with `SET NX` before it is counted and the claim is
  released if the transaction fails. Stream delivery is at least once, so a
  redelivery after a crash would otherwise inflate a total that nothing can
  audit back down.
- `_live_schemas.py` now holds only what is read; the command bodies moved to
  `_command_schemas.py`.
- The playlist import route no longer describes Spotify as a source. Spotify
  playlist, album and artist links cannot be imported at all, so offering them
  advertised an import that always fails.

## [1.1.0] - 2026-07-28

### Added

- Music playlists (`/music/playlists`): list, read, create, rename, publish,
  delete, and replace or append tracks. A playlist is private to its owner
  unless marked public; a public one is readable and loadable by anyone but
  editable only by its owner.
- Playlist tracks store the ISRC alongside the source identifier, so a track
  whose source id dies can be re-resolved instead of vanishing.
- A read-only service-key surface at `/music/bot/{discord_user_id}/playlists`
  for discord-utils, which holds no user JWT. It names the user it acts for and
  gets exactly that user's visibility. It cannot write.
- Migration `0057`: `playlists`, `playlist_tracks`, `music_counters` and
  `music_track_plays`. The two counter tables are populated in a later stage;
  no user id is stored against playback.
- `fixtures/music_playlist.json` pins the playlist payload discord-utils parses
  with its own models. Both sides assert against it, so a renamed field fails a
  test instead of a bot.
- A live session surface at `/music/sessions`: the sessions playing right now,
  their queue, their activity feed, and whether the caller may drive them. It
  reads the ephemeral Valkey keys discord-utils writes, so it needs neither a
  database nor a Discord gateway and can never disagree with the Discord panel.
- `POST /music/sessions/{id}/commands` publishes a control onto `music:commands`
  for whichever process owns the player. api-backend holds no voice connection,
  so a web control can do nothing a panel button could not. Authority is checked
  here and again in discord-utils.
- `GET /music/live`, a WebSocket carrying session state as it changes, fed by a
  `music:state` subscriber that mirrors the existing chat subscriber. It
  authenticates with its first frame rather than a header or a query string: a
  browser cannot set headers on a socket, and a token in a URL lands in access
  logs.
- `fixtures/music_bridge.json` pins the whole web-to-Discord seam - the session
  hash, the command envelope and the state notice - asserted from both sides.
- `GET /music/search`, resolving a query or a link into tracks through
  Lavalink's REST API. It needs no session, no voice channel and no bot: a
  search is a lookup, not playback, which is what lets a playlist be built when
  nothing is playing. A link is loaded as itself, and a link to a playlist comes
  back as all of its tracks. `LAVALINK_URI` and `LAVALINK_PASSWORD` are new here
  and are used for search only; with either missing, search answers 503 rather
  than failing when pressed.
- The session's starting volume, loop and shuffle are read from the hash the bot
  writes. They used to be absent until someone changed them, and a missing
  volume read as 0%.
- Shuffle is reported on the session payload and set through the command
  surface as an explicit on/off rather than a toggle, so two people pressing at
  once cannot invert each other. Same reasoning as pause and resume.
- `POST /music/playlists/import`, saving a YouTube, YouTube Music or Spotify
  playlist link as a new playlist. It takes the source's own name unless one is
  given, and imports up to the 500 a playlist may hold rather than the 25 a
  search shows. Only metadata is stored, so a Spotify import keeps its ISRC and
  resolves to playable audio at play time.
- Load failures now report the reason rather than lavaplayer's generic "Something
  went wrong while looking up the track", which is all Lavalink puts in its
  top-level message - the specific cause sits further down the stack trace, and
  the deepest one is the specific one. Where that cause is a platform
  restriction rather than a mistake, the message says what it means and what
  will work instead: Spotify only serves playlists, albums and artist pages to a
  signed-in account, so those links cannot be imported with app credentials
  (single tracks still resolve), and it serves the playlists it generates itself
  to nobody at all.
- An `add` command carrying the tracks the caller picked. The metadata travels
  with the command rather than being searched again by the bot, which could
  otherwise queue a different result than the one chosen.
- Every Discord id in a web-facing music payload is a string: the voice channel,
  the guild, a track's requester, an activity actor and a playlist's owner. A
  snowflake is 64-bit and a JSON number is an IEEE double in a browser, so ids
  above 2^53 arrive with their last digits rounded - which addresses a channel
  nobody is in and makes every playlist look like someone else's.

## [1.0.0] - 2026-07-28

First versioned release. The service has been in production; this establishes
1.0.0 as the baseline rather than describing everything built before it.

### Added

- `GET /version`, reporting the package version plus the commit and build
  timestamp baked into the container image as build arguments.
- `GET /health` moved under the new `meta` tag; the path is unchanged.
- OpenAPI `info.description`, per-tag sidebar descriptions, `x-tagGroups`
  sections, and declared production and local servers.
- Declared security schemes: `DiscordJWT` (bearer), `MemberApiKey` and
  `MetricsApiKey` (both the `verification-code` header). The API reference can
  now authenticate and issue live requests.
- Reusable error responses in `app/docs/responses.py`, attached per router, so
  401, 403, 404, 502 and 503 appear in the reference instead of only 200.
- A docstring on every one of the 279 documented operations.
- Branding on the Scalar reference page: clan palette, favicon, dark default,
  and persisted auth between reloads.

### Changed

- Missing credentials now return `401` instead of FastAPI's `422`. Previously
  the credential was an ordinary required header, so its absence was reported
  as a validation error. Invalid and revoked credentials returned `401` before
  and still do.
- `/reference` operations no longer carry a duplicated `reference` tag.

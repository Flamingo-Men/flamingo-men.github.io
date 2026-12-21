# The league's own copy of its ESPN data

The Flamingo Men are leaving ESPN, and ESPN deletes a league's pages once the league is gone. This folder is the
league's copy of everything ESPN's fantasy system held for it: every season of the main league (ESPN league 92604,
2018 on) and of the separate league that hosted the 2023 season (ESPN league 604928347).

The site's **ESPN** tab (the Season Desk) is drawn from these files, so nothing on that page depends on ESPN still
being there. `index.json` lists every file with its size and what it holds.

## What is here

Each file is one raw ESPN API response, saved as gzipped JSON exactly as ESPN returned it, apart from the changes
listed under "What was changed" below.

| File | What it holds |
| --- | --- |
| `<league>/<season>/league_mSettings.json.gz` | League settings: roster slots, scoring, schedule, playoffs, draft, waivers, trades |
| `<league>/<season>/league_mTeam.json.gz` | Every team: name, logo, owners, record, points, waiver spot, transaction counts |
| `<league>/<season>/league_mStandings.json.gz` | Standings, playoff seeds, final finish, draft-day and current projected ranks |
| `<league>/<season>/league_mMatchup.json.gz`, `league_mMatchupScore.json.gz`, `league_mScoreboard.json.gz`, `league_mSchedule.json.gz` | The full schedule and every score, playoff and consolation brackets included |
| `<league>/<season>/league_mDraftDetail.json.gz` | The draft, pick by pick, with keepers and auto picks |
| `<league>/<season>/league_mRoster.json.gz` | Final rosters with each player's season |
| `<league>/<season>/league_mMembers.json.gz`, `league_mNav.json.gz`, `league_mStatus.json.gz` | League members (names only), navigation data, league status and dates |
| `<league>/<season>/league_mPositionalRatings.json.gz`, `league_mPositionalRatingsStats.json.gz`, `league_mTopPerformers.json.gz`, `league_mLiveScoring.json.gz`, `league_modular.json.gz`, `league_kona_game_state.json.gz`, `league_players_wl.json.gz` | The remaining league views ESPN offers, kept for completeness |
| `<league>/<season>/week_NN_boxscore.json.gz` | That week's matchups with both lineups, every player's slot, points, projection and stat line |
| `<league>/<season>/week_NN_transactions.json.gz` | That week's adds, drops, waiver claims (failed ones too) and trades |
| `<league>/<season>/week_NN_roster.json.gz` | Every team's roster that week, saved for week 0 and for weeks when a team had no game |
| `<league>/<season>/players.json.gz` | Every player in the league's pool: weekly stats and projections in league scoring, ownership, ranks |
| `<league>/<season>/activity_<TYPE>.json.gz` | The league activity feed. ESPN only keeps this for the season being played |
| `nfl/<season>/season.json.gz`, `pro_team_schedules.json.gz` | The NFL calendar and schedule ESPN scored against (bye weeks, opponents, kickoffs) |
| `nfl/<season>/results.json.gz` | The final score of every NFL game that season, week by week, from ESPN's public NFL scoreboard (`src/nfl_results.py`). The pages use it for each player's game result |
| `nfl/<season>/stat_corrections.json.gz` | Every stat ESPN changed after the games, week by week, with the value it replaced. ESPN only keeps these from 2021 on, so the 2018 to 2020 files are empty |

League 92604 has no real 2023 season and league 604928347 has no real 2024 or 2025 season. ESPN keeps empty
renewal shells for those, and they are saved anyway so nothing is missing.

## What was changed, and what was left out

This repo is public, so a few things are different from what ESPN returned:

- ESPN account ids are replaced with `{member:First Last}`. The ids are login identifiers, not league history.
- ESPN usernames, email fields and notification settings are blanked.
- Trade offers that were never accepted, declined offers and cancelled offers are left out. ESPN only ever showed
  those to the two teams involved.
- Waiver claims that were cancelled, or that never came up for processing, are left out. Only the team that made
  them ever saw them. Claims that were processed are all here, the ones that failed included.
- Votes on a trade keep the vote but lose the name of who cast it.
- For the season still being played, claims and offers that were pending at the time of the save are left out.
- League chat, message boards and direct messages are not here at all.

The complete transaction lists, and the chat and message board text, are saved in a private copy that is kept off
this site.

## Things worth knowing when reading the files

- Points are in the league's own scoring for that season (`appliedTotal`, `appliedStats`). Raw NFL stats are in
  `stats`, keyed by ESPN stat id; `src/desk.py` has the ids this site uses.
- Lineup slot ids: 0 QB, 2 RB, 4 WR, 6 TE, 16 D/ST, 17 K, 20 bench, 21 IR, 23 flex. Position ids: 1 QB, 2 RB, 3 WR,
  4 TE, 5 K, 16 D/ST.
- In 2018 the final playoff round covers two NFL weeks, and ESPN labels those two weekly scores the wrong way
  round. The lineups are right. `src/desk.py` puts the scores back when it builds the pages, and the raw files are
  left as ESPN has them.
- From 2018 to 2025 each playoff round covers two NFL weeks, so a playoff matchup spans two box score files. 2026
  plays one week a round.
- Transactions for a season sit in the week ESPN filed them under, and the same record can show up in more than
  one week's file.

## Refreshing it

`src/archive.py` downloads everything again for the season being played and skips files already saved for
finished seasons. It needs the two ESPN login cookies in the environment and never writes them anywhere.

```
ESPN_S2=... ESPN_SWID=... python3 src/archive.py --only 2026 --private <a folder outside this repo>
python3 src/nfl_results.py --only 2026
python3 src/desk.py 2026
python3 src/build.py
```

A normal run also fetches the stat corrections. `python3 src/archive.py --corrections` fetches only those, for every
season, and leaves the league files and the saved time alone.

`src/nfl_results.py` needs no login: it reads ESPN's public NFL scoreboard and saves each week's final scores.

`src/desk.py` turns the archive into the small files the Season Desk reads (`data/desk/`), with no network access.
It prints a check for each season that every weekly team score it built matches ESPN's.

Run it one last time after the 2026 championship is final and before the league is moved off ESPN. After that,
ESPN is no longer needed for any of this.

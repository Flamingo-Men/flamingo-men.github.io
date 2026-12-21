# The Flamingo Men

Website for the Flamingo Men fantasy football league (est. 2016).

- `index.html` is the built site, served by GitHub Pages.
- `src/template.html` and `src/build.py` build it: `python3 src/build.py` fills the template from `data/` and writes `index.html`.
- `data/league.json` holds trades and season stats; `data/drafts.json` holds every draft board.
- `img/` holds owner photos, cutouts and draft board photos.
- `img/nfl/` holds a photo of every NFL player on the site (ESPN headshots, and team logos for defenses), packed into sprite sheets by `python3 src/headshots.py CACHE_DIR`; `data/heads.json` says where each player is. Run it after `src/players.py` and before `src/build.py`.
- `src/dashboard.py` builds `data/dashboard.json` for the home page (live scoreboard, awards, odds, bracket). In the last three regular-season weeks it also asks `src/paths.py` for every team's paths to the playoffs (and to a bye), shown in the Playoff paths box on the home page.
- `archive/espn/` is the league's own copy of everything ESPN's fantasy system holds for it, 2018 on, as raw gzipped JSON (see `archive/espn/README.md`). `src/archive.py` downloads it; `src/desk.py` turns it into `data/desk/<season>.json` and `data/desk/<season>-players.json`, which the **ESPN** tab (the Season Desk) loads a season at a time. The tab's menus (League, Players, Opposing Teams) list the same pages ESPN's league site did; `src/espn_stat_names.json` holds the names of ESPN's stat ids for the Stat Corrections page. The tab's text sizes, weights and colors follow the ones measured on ESPN's fantasy pages (the note at the top of the SEASON DESK styles in `src/template.html` lists them); keep new text in the tab on that scale. After a weekly refresh during the season: `python3 src/archive.py --only <season> --private <folder outside the repo>`, then `python3 src/desk.py <season>`.

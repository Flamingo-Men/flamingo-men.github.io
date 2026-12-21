#!/usr/bin/env python3
"""Save every NFL game's final score, so the ESPN tab can show a player's game result the way ESPN's pages did
(the STATUS column: "W 39-34").

ESPN's fantasy files hold each NFL team's schedule but not the scores. The scores come from ESPN's public scoreboard
feed, which needs no login, one request a week. Only the facts are kept (teams, date, score, whether it is final), one
small file a season:

    archive/espn/nfl/<season>/results.json.gz     {"seasonId": 2025, "weeks": {"1": [[away, home, awayPts, homePts, state], ...]}}

Team numbers are ESPN's own, the same ones the fantasy files use. state is "post" for a finished game.

Usage:  python3 src/nfl_results.py [--fresh] [--only 2025[,2026]]
A season already saved is left alone unless --fresh is given; the season being played is always fetched again.
Run src/desk.py afterwards so the season files pick the scores up.
"""
import gzip, io, json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'archive', 'espn')
URL = 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=%d&seasontype=2&week=%d'
FIRST, LAST = 2018, 2026
NOW = LAST
WHAT = 'NFL results: every regular-season game with its final score (from ESPN\'s public scoreboard)'

args = sys.argv[1:]
FRESH = '--fresh' in args
ONLY = {int(x) for x in args[args.index('--only') + 1].split(',')} if '--only' in args else None


def get(url, tries=4):
    for i in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0'}), timeout=60)
            time.sleep(0.2)
            return json.loads(r.read())
        except Exception as e:
            err = type(e).__name__
            time.sleep(2 * (i + 1))
    print('  ! gave up on', url, '(%s)' % err)
    return None


def season(y):
    weeks = {}
    for w in range(1, (18 if y >= 2021 else 17) + 1):
        j = get(URL % (y, w))
        if j is None:
            return None                      # no file with holes
        rows = []
        for e in j.get('events', []):
            c = (e.get('competitions') or [{}])[0]
            side = {x.get('homeAway'): x for x in c.get('competitors', [])}
            a, h = side.get('away'), side.get('home')
            if not (a and h):
                continue
            state = ((e.get('status') or {}).get('type') or {}).get('state', '')
            pts = lambda x: int(x['score']) if state != 'pre' and str(x.get('score', '')).isdigit() else None
            rows.append([int(a['team']['id']), int(h['team']['id']), pts(a), pts(h), state, e.get('date', '')])
        weeks[str(w)] = sorted(rows, key=lambda r: (r[5], r[1]))
    return {'seasonId': y, 'source': 'ESPN public NFL scoreboard', 'weeks': weeks}


def main():
    idx_path = os.path.join(OUT, 'index.json')
    with open(idx_path) as f:
        idx = json.load(f)
    for y in range(FIRST, LAST + 1):
        if ONLY and y not in ONLY:
            continue
        rel = 'nfl/%d/results.json.gz' % y
        path = os.path.join(OUT, rel)
        if os.path.exists(path) and not FRESH and y != NOW:
            print(y, 'already saved')
            continue
        obj = season(y)
        if obj is None:
            print(y, 'not written')
            continue
        raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()
        buf = io.BytesIO()
        with gzip.GzipFile(fileobj=buf, mode='wb', compresslevel=9, mtime=0) as z:
            z.write(raw)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(buf.getvalue())
        games = sum(len(v) for v in obj['weeks'].values())
        idx['files'][rel] = {'what': WHAT, 'bytes': len(raw), 'gz': len(buf.getvalue()), 'games': games}
        print('%d: %d games, %d final' % (y, games, sum(1 for v in obj['weeks'].values() for r in v if r[4] == 'post')))
    seasons = {}
    for rel, v in idx['files'].items():
        a, y = rel.split('/')[:2]
        s = seasons.setdefault('%s/%s' % (a, y), dict(files=0, bytes=0, gz=0))
        s['files'] += 1; s['bytes'] += v['bytes']; s['gz'] += v['gz']
    idx['seasons'] = dict(sorted(seasons.items()))
    idx['files'] = dict(sorted(idx['files'].items()))
    with open(idx_path, 'w') as f:
        json.dump(idx, f, indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()

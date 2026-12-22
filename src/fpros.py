# FantasyPros consensus projections for one NFL week, half PPR (Kyle 2026-12-22: "change the projections you use for games
# to these consensus ones"). The site's game projections (home scoreboard, matchup pop-ups, bracket spreads, title and
# Sacko odds) use these instead of ESPN's.
#
# Source: FantasyPros' weekly half-PPR consensus rankings pages (/nfl/rankings/...), which carry each ranked player's
# consensus projected points (r2p_pts, built from the expert consensus) plus kickoff time and game status. The
# /nfl/projections pages show only the top 10 at each position without a login, so they can't cover a whole roster.
# robots.txt allows these pages and asks for 5 seconds between requests, so the six pages are fetched politely and cached
# for the day. If FantasyPros fails, Sleeper's projections (RotoWire, pts_half_ppr) fill in. A player neither source has
# keeps ESPN's number.
import json, os, re, time, datetime, urllib.request

UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Safari/605.1.15'}
PAGES = {'QB': 'qb', 'RB': 'half-point-ppr-rb', 'WR': 'half-point-ppr-wr', 'TE': 'half-point-ppr-te', 'K': 'k', 'D/ST': 'dst'}
SUFFIX = re.compile(r'\b(jr|sr|ii|iii|iv|v)\b')


def key(name):
    n = name.lower().replace('.', '').replace("'", '').replace('-', ' ')
    n = SUFFIX.sub('', n)
    return ' '.join(n.split())


def dkey(name):
    # a defense by its nickname: ESPN "Jets D/ST", FantasyPros "New York Jets"
    return key(name.replace('D/ST', '').strip().split()[-1]) if name.strip() else ''


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode('utf-8', 'replace')


def _fantasypros(week):
    out = {}
    for i, (pos, page) in enumerate(PAGES.items()):
        if i: time.sleep(5)
        h = _get(f'https://www.fantasypros.com/nfl/rankings/{page}.php?week={week}')
        j = h.find('var ecrData = ')
        if j < 0: raise ValueError(f'no ecrData on {page}')
        d, _ = json.JSONDecoder().raw_decode(h[j + 14:])
        if str(d.get('week')) != str(week): raise ValueError(f'{page} is week {d.get("week")}, wanted {week}')
        if not d.get('players'): raise ValueError(f'{page} has no week {week} rankings yet')
        if pos in ('RB', 'WR', 'TE') and d.get('scoring') != 'HALF': raise ValueError(f'{page} scoring {d.get("scoring")}')
        for p in d['players']:
            if p.get('r2p_pts') in (None, ''): continue
            k = dkey(p['player_name']) if pos == 'D/ST' else key(p['player_name'])
            out[f'{pos}|{k}'] = dict(p=round(float(p['r2p_pts']), 1), ko=p.get('player_game_kickoff_ts'), st=p.get('player_game_status'))
    return out


def _sleeper(year, week):
    out = {}
    for pos in ('QB', 'RB', 'WR', 'TE', 'K', 'DEF'):
        d = json.loads(_get(f'https://api.sleeper.app/projections/nfl/{year}/{week}?season_type=regular&position[]={pos}'))
        for e in d:
            pts = (e.get('stats') or {}).get('pts_half_ppr'); pl = e.get('player') or {}
            if pts is None: continue
            P = 'D/ST' if pos == 'DEF' else pos
            k = dkey(pl.get('last_name') or '') if P == 'D/ST' else key(f"{pl.get('first_name', '')} {pl.get('last_name', '')}")
            out[f'{P}|{k}'] = dict(p=round(float(pts), 1), ko=None, st=None)
        time.sleep(1)
    return out


def load(year, week, cache_dir):
    """{'POS|name': {p: projected points, ko: kickoff unix time or None, st: game status}} and the source's name."""
    f = os.path.join(cache_dir, f'fpros_{year}_{week}_{datetime.date.today().isoformat()}.json')
    if os.path.exists(f):
        c = json.load(open(f)); return c['m'], c['src']
    try:
        m, src = _fantasypros(week), 'FantasyPros consensus'
    except Exception as e:
        print('FantasyPros projections failed:', e, '- using Sleeper')
        try: m, src = _sleeper(year, week), 'Sleeper (RotoWire)'
        except Exception as e2:
            print('Sleeper projections failed too:', e2); return {}, None
    json.dump(dict(m=m, src=src), open(f, 'w'))
    return m, src


def find(m, name, pos):
    k = dkey(name) if pos == 'D/ST' else key(name)
    return m.get(f'{pos}|{k}')

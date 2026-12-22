#!/usr/bin/env python3
"""Build the Season Desk files from the raw ESPN archive.

Reads   archive/espn/<league>/<season>/   (written by src/archive.py)
Writes  data/desk/<season>.json           league, teams, schedule, weekly lineups, draft, moves
        data/desk/<season>-players.json   every player ESPN listed that season, week by week, plus what NFL teams gave
                                          up to each position (Points Against) and ESPN's stat corrections
        data/desk/<season>-box.json       the fantasy points behind every lineup row, stat by stat (the Scoring Breakdown
                                          view of a box score opens it; nothing else does)
        data/desk/index.json              which seasons exist, how big each file is, and every season's final order
                                          (the League History page reads that without opening nine season files)

No network access. Run it again whenever the archive changes:
    python3 src/desk.py            # every season
    python3 src/desk.py 2026       # just one
"""
import gzip, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARC = os.path.join(ROOT, 'archive', 'espn')
OUT = os.path.join(ROOT, 'data', 'desk')
FIRST, LAST = 2018, 2026
# The league lived at 92604 every year but 2023, which was played in a separate ESPN league.
LEAGUE = {y: 92604 for y in range(FIRST, LAST + 1)}
LEAGUE[2023] = 604928347

# Stat ids behind the short stat lines (same order src/players.py uses for skill players).
OFF = ['210', '0', '1', '3', '4', '20', '23', '24', '25', '53', '58', '42', '43', '72']
OFF_2PC = ('19', '26', '44')                    # two-point conversions: pass, run, catch (ESPN's "2PC" column)
OFF_TD = ('63', '101', '102', '103', '104')     # touchdowns that are not a pass, run or catch (ESPN's MISC "TD" column)
KICK = ['210', '83', '84', '86', '87', '74', '77', '80', '75', '78', '81']      # the last three: attempts from 50+, 40-49, 0-39
DST = ['210', '99', '95', '96', '105', '120', '127', '98', '97']
BENCH = (20, 21)
SLOT_OF = {1: '0', 2: '2', 3: '4', 4: '6', 5: '17', 16: '16'}      # a position's own lineup slot, for scoring overrides
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espn_stat_names.json')) as _f:
    STAT_NAMES = json.load(_f)          # ESPN's own name for each stat id
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'espn_stat_abbr.json')) as _f:
    STAT_ABBR = json.load(_f)           # ESPN's own short name for each stat id, and where it sorts on ESPN's pages
INJ = {'QUESTIONABLE': 'Q', 'DOUBTFUL': 'D', 'OUT': 'O', 'INJURY_RESERVE': 'IR', 'SUSPENSION': 'SSPD', 'DAY_TO_DAY': 'DTD'}


def load(lid, y, name):
    p = os.path.join(ARC, str(lid), str(y), name + '.json.gz')
    if not os.path.exists(p):
        return None
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        return json.load(f)


def num(x, nd=2):
    if x is None:
        return None
    x = round(float(x), nd)
    return int(x) if x == int(x) else x


def line(pos, stats):
    ids = KICK if pos == 5 else DST if pos == 16 else OFF
    out = [num(stats.get(i, 0)) for i in ids]
    if ids is OFF:
        out += [num(sum(stats.get(i, 0) for i in OFF_2PC)), num(sum(stats.get(i, 0) for i in OFF_TD))]
    while out and out[-1] == 0:
        out.pop()
    return out


def rec(r):
    return [r.get('wins', 0), r.get('losses', 0), r.get('ties', 0)]


def clean(o):
    """Settings as ESPN stores them, minus empty values."""
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items() if v not in (None, [], {})}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, float):
        return num(o, 4)
    return o


def nfl(y):
    p = os.path.join(ARC, 'nfl', str(y), 'pro_team_schedules.json.gz')
    if not os.path.exists(p):
        return {'t': {}, 'g': {}}
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        d = json.load(f)
    teams, games = {}, {}
    for t in d['settings']['proTeams']:
        if not t.get('id'):
            continue
        teams[str(t['id'])] = [t.get('abbrev', '').upper(), t.get('byeWeek', 0), (t.get('location', '') + ' ' + t.get('name', '')).strip()]
        for w, gs in (t.get('proGamesByScoringPeriod') or {}).items():
            for g in gs:
                pair = [g.get('awayProTeamId'), g.get('homeProTeamId'), int(g.get('date', 0) / 1000)]
                if pair not in games.setdefault(w, []):
                    games[w].append(pair)
    # final scores, from src/nfl_results.py: [away, home, kickoff, away points, home points]
    rp = os.path.join(ARC, 'nfl', str(y), 'results.json.gz')
    res = {}
    if os.path.exists(rp):
        with gzip.open(rp, 'rt', encoding='utf-8') as f:
            for w, rows in json.load(f)['weeks'].items():
                for r in rows:
                    if r[4] == 'post' and r[2] is not None and r[3] is not None:
                        res[(w, r[0], r[1])] = [r[2], r[3]]
    for w in games:
        games[w].sort(key=lambda g: (g[2], g[1]))
        for g in games[w]:
            if (w, g[0], g[1]) in res:
                g += res[(w, g[0], g[1])]
    return {'t': teams, 'g': games}


def season(y, site_players):
    lid = LEAGUE[y]
    S = load(lid, y, 'league_mSettings')
    T = load(lid, y, 'league_mTeam')
    M = load(lid, y, 'league_mMatchupScore')
    if not (S and T and M):
        print(y, 'is not in the archive yet, skipped')
        return None
    se, st = S['settings'], S['status']
    with open(os.path.join(ROOT, 'data', 'weeks', '%d.json' % y)) as f:
        site = json.load(f)
    own = {int(k): v[0] for k, v in site['teams'].items()}
    members = {m['id']: (m.get('firstName', '').strip() + ' ' + m.get('lastName', '').strip()).strip() for m in T.get('members', [])}

    names = {}      # pid -> [name, pos, proTeam]
    def note(pl):
        if pl and pl.get('id') is not None and pl.get('fullName'):
            names[pl['id']] = [pl['fullName'], pl.get('defaultPositionId', 0), pl.get('proTeamId', 0)]

    # ---- teams
    teams = []
    for t in T['teams']:
        r = t.get('record', {})
        o = r.get('overall', {})
        tc = t.get('transactionCounter', {})
        teams.append({
            'id': t['id'], 'o': own.get(t['id']), 'n': (t.get('name') or '').strip(), 'ab': t.get('abbrev', ''),
            'div': t.get('divisionId', 0), 'seed': t.get('playoffSeed', 0), 'fin': t.get('rankCalculatedFinal', 0),
            'r': rec(o), 'rh': rec(r.get('home', {})), 'ra': rec(r.get('away', {})), 'rd': rec(r.get('division', {})),
            'pf': num(o.get('pointsFor', 0)), 'pa': num(o.get('pointsAgainst', 0)), 'gb': num(o.get('gamesBack', 0)),
            'stk': [o.get('streakType', 'NONE'), o.get('streakLength', 0)], 'pts': num(t.get('points', 0)),
            'wv': t.get('waiverRank', 0), 'ddr': t.get('draftDayProjectedRank', 0),
            'tcm': {k: v for k, v in sorted((tc.get('matchupAcquisitionTotals') or {}).items(), key=lambda kv: int(kv[0])) if v},
            'tc': [tc.get('acquisitions', 0), tc.get('drops', 0), tc.get('trades', 0), tc.get('moveToActive', 0),
                   tc.get('moveToIR', 0), tc.get('acquisitionBudgetSpent', 0)],
            'own': list(dict.fromkeys(members.get(m, m.replace('{member:', '').rstrip('}')) for m in t.get('owners', []))),
            'oc': len(t.get('owners', [])),     # how many ESPN accounts own the team (the app's "+1" beside a co-owned team)
        })

    # ---- schedule
    mps = {int(k): sorted(v) for k, v in se['scheduleSettings']['matchupPeriods'].items()}
    wk2mp = {w: mp for mp, ws in mps.items() for w in ws}
    games = []
    for g in M['schedule']:
        h, a = g.get('home') or {}, g.get('away') or {}
        pw = lambda s: {k: num(v) for k, v in sorted((s.get('pointsByScoringPeriod') or {}).items(), key=lambda kv: int(kv[0]))}
        games.append([g['matchupPeriodId'], h.get('teamId'), a.get('teamId'), num(h.get('totalPoints')), num(a.get('totalPoints')),
                      g.get('playoffTierType', 'NONE'), g.get('winner', 'UNDECIDED'), pw(h), pw(a)])

    # ---- weekly lineups
    final = st.get('finalScoringPeriod') or max(wk2mp)
    latest = min(st.get('latestScoringPeriod') or final, final)
    weeks, checks, lt, swapped, odd = {}, [0, 0], {}, set(), []
    BX = {}             # week -> team -> one {stat id: fantasy points} per lineup row, in the same order as the lineup
    PJ = {}             # week -> team -> the starters' projected total, added up before rounding (as ESPN's app shows it)
    def ptot(both):
        v = [b[2] for b in both if b[0][1] not in BENCH and b[2] is not None]
        return num(sum(v)) if v else None
    N = nfl(y)
    lastwk = {}         # NFL team -> the last week it has a final score for (ESPN's LAST column is that game)
    for w, gs in N['g'].items():
        for g in gs:
            if len(g) > 3:
                for t in g[:2]:
                    lastwk[t] = max(lastwk.get(t, 0), int(w))
    def row(e, w):
        ppe = e.get('playerPoolEntry') or {}
        pl = ppe.get('player') or {}
        note(pl)
        act = proj = None
        for s in pl.get('stats') or []:
            if s.get('seasonId') == y and s.get('statSplitTypeId') == 1 and s.get('scoringPeriodId') == w:
                if s.get('statSourceId') == 0:
                    act = s
                elif s.get('statSourceId') == 1:
                    proj = s
        pos = pl.get('defaultPositionId', 0)
        ap = {k: num(v) for k, v in sorted(((act or {}).get('appliedStats') or {}).items(), key=lambda kv: int(kv[0])) if num(v)}
        return [e['playerId'], e.get('lineupSlotId', 20),
                num(act['appliedTotal']) if act else None,
                num(proj['appliedTotal']) if proj else None,
                (act or proj or {}).get('proTeamId') or pl.get('proTeamId', 0),
                line(pos, act.get('stats') or {}) if act else []], ap, (proj or {}).get('appliedTotal')
    for w in range(1, latest + 1):
        box = load(lid, y, 'week_%02d_boxscore' % w)
        out, bx, pj = {}, {}, {}
        if box:
            for g in box.get('schedule', []):
                if g.get('matchupPeriodId') != wk2mp.get(w):
                    continue
                for side in ('home', 'away'):
                    s = g.get(side) or {}
                    r = s.get('rosterForCurrentScoringPeriod')
                    if not r or s.get('teamId') is None:
                        continue
                    both = [row(e, w) for e in r.get('entries', [])]
                    rows = [b[0] for b in both]
                    out[str(s['teamId'])] = rows
                    bx[str(s['teamId'])] = [b[1] for b in both]
                    pj[str(s['teamId'])] = ptot(both)
                    if rows:
                        lt[(s['teamId'], str(w))] = sum(x[2] or 0 for x in rows if x[1] not in BENCH)
        ros = load(lid, y, 'week_%02d_roster' % w)
        if ros:
            for t in ros.get('teams', []):
                if str(t['id']) not in out and (t.get('roster') or {}).get('entries'):
                    both = [row(e, w) for e in t['roster']['entries']]
                    out[str(t['id'])] = [b[0] for b in both]
                    bx[str(t['id'])] = [b[1] for b in both]
                    pj[str(t['id'])] = ptot(both)
        if out:
            weeks[str(w)] = out
            BX[str(w)] = bx
            pj = {k: v for k, v in pj.items() if v is not None}
            if pj:
                PJ[str(w)] = pj

    # ESPN labels the two weekly scores of a few two-week rounds the wrong way round (the 2018 final round);
    # the lineups are right, so trust them and swap the labels back.
    for g in games:
        for tid, pw in ((g[1], g[7]), (g[2], g[8])):
            ks = list(pw)
            if len(ks) == 2 and all((tid, k) in lt for k in ks):
                a, b = ks
                if abs(lt[(tid, a)] - pw[b]) < 0.06 and abs(lt[(tid, b)] - pw[a]) < 0.06 and abs(lt[(tid, a)] - pw[a]) > 0.06:
                    pw[a], pw[b] = pw[b], pw[a]
                    swapped.add(g[0])
            for k in ks:
                if (tid, k) in lt:
                    checks[0] += 1
                    if abs(lt[(tid, k)] - pw[k]) > 0.06:
                        checks[1] += 1
                        odd.append('wk %s team %s: lineup %.2f vs score %.2f' % (k, tid, lt[(tid, k)], pw[k]))

    sc0 = se.get('scoringSettings', {})
    # ---- every player ESPN listed for the league that season
    P = load(lid, y, 'players') or {'players': []}
    prow, tot = [], {}
    for p in P['players']:
        pl = p.get('player') or {}
        note(pl)
        pos = pl.get('defaultPositionId', 0)
        sea = prj = last = None
        wk = {}
        lw, lastg = lastwk.get(pl.get('proTeamId', 0), 0), None
        for s in pl.get('stats') or []:
            src, split, sy = s.get('statSourceId'), s.get('statSplitTypeId'), s.get('seasonId')
            if split == 1 and sy == y and src == 0 and lw and s.get('scoringPeriodId') == lw and (s.get('stats') or s.get('appliedTotal')):
                lastg = num(s.get('appliedTotal', 0))
            if split == 0 and sy == y and src == 0:
                sea = s
            elif split == 0 and sy == y and src == 1:
                prj = s
            elif split == 0 and sy == y - 1 and src == 0:
                last = s
            elif split == 1 and sy == y and 1 <= (s.get('scoringPeriodId') or 0) <= final:
                c = wk.setdefault(s['scoringPeriodId'], [None, None, []])
                if src == 0 and (s.get('stats') or s.get('appliedTotal')):
                    c[0] = num(s.get('appliedTotal', 0))
                    c[2] = line(pos, s.get('stats') or {})
                elif src == 1:
                    c[1] = num(s.get('appliedTotal', 0))
        wk = {str(w): (c if c[2] else c[:2]) for w, c in sorted(wk.items()) if c[0] is not None or c[1] is not None}
        rt = (p.get('ratings') or {}).get('0') or {}
        ow = pl.get('ownership') or {}
        pts = num(sea.get('appliedTotal', 0)) if sea else None
        avg = num(sea.get('appliedAverage', 0)) if sea and sea.get('appliedAverage') is not None else None
        if pts is not None and avg is None:
            gp = (sea.get('stats') or {}).get('210') or len([1 for c in wk.values() if c[0] is not None])
            avg = num(pts / gp) if gp else None
        # what a team page shows beside a player: season points, average, position rank, % started, % rostered and its
        # seven-day change, his last game's points, his injury tag, and his season stat line
        tot[p['id']] = [pts, avg, rt.get('positionalRanking', 0), num(ow.get('percentStarted'), 1), num(ow.get('percentOwned'), 1),
                        num(ow.get('percentChange'), 1) or 0, lastg, INJ.get(pl.get('injuryStatus', ''), ''),
                        line(pos, sea.get('stats') or {}) if sea else []]
        prow.append([p['id'], pl.get('fullName', ''), pos, pl.get('proTeamId', 0), p.get('onTeamId', 0), (p.get('status') or '')[:1],
                     pl.get('injuryStatus', ''), pts, avg, rt.get('positionalRanking', 0), rt.get('totalRanking', 0),
                     num(ow.get('percentOwned'), 1), num(ow.get('percentStarted'), 1), num(ow.get('averageDraftPosition'), 1),
                     num(prj.get('appliedTotal', 0)) if prj else None, num(last.get('appliedTotal', 0)) if last else None,
                     line(pos, sea.get('stats') or {}) if sea else [], wk,
                     # 18: ESPN-wide trends when the season was saved: change in % rostered, change in average pick,
                     #     average auction price and its change, and 1 if he is on ESPN's can't-drop list
                     [num(ow.get('percentChange'), 2) or 0, num(ow.get('averageDraftPositionPercentChange'), 2) or 0,
                      num(ow.get('auctionValueAverage'), 1) or 0, num(ow.get('auctionValueAverageChange'), 2) or 0,
                      1 if pl.get('droppable') is False else 0],
                     # 19: ESPN's projected stat line for the whole season
                     line(pos, prj.get('stats') or {}) if prj else []])
    pool = {p[0]: p[2] for p in prow}

    # ---- Points Against: what each NFL team gave up to each position, in this league's scoring
    PA = {}
    pr = ((load(lid, y, 'league_mPositionalRatingsStats') or {}).get('positionAgainstOpponent') or {}).get('positionalRatings') or {}
    for pos, v in pr.items():
        rows = []
        for team, o in (v.get('ratingsByOpponent') or {}).items():
            wkp, allst = {}, {}         # (not "tot": that name is every player's season numbers, used again below)
            for s2 in o.get('stats') or []:
                if s2.get('scoringPeriodId'):
                    wkp[str(s2['scoringPeriodId'])] = num(s2.get('appliedTotal', 0), 1)
                else:
                    allst = s2.get('stats') or {}
            rows.append([int(team), o.get('rank', 0), num(o.get('average', 0)), dict(sorted(wkp.items(), key=lambda kv: int(kv[0]))),
                         line(int(pos), allst)])
        if rows:
            PA[pos] = sorted(rows, key=lambda r: (r[1] or 99, r[0]))

    # ---- Stat corrections: what ESPN changed after the games, for players in this league's pool
    items = {str(i['statId']): i for i in sc0.get('scoringItems', [])}
    base = set(OFF + KICK + DST) - {'210'}
    SC, stat_ids = {}, set()
    for w, lst in sorted(((load('nfl', y, 'stat_corrections') or {}).get('weeks') or {}).items(), key=lambda kv: int(kv[0])):
        out = []
        for e in lst:
            pid = e.get('id')
            if pid not in pool:
                continue
            for s2 in e.get('stats') or []:
                ch, delta = [], 0.0
                for sid, was in sorted((s2.get('updatedStatOriginalValues') or {}).items(), key=lambda kv: int(kv[0])):
                    now = (s2.get('stats') or {}).get(sid, 0)
                    if now == was or not (sid in items or sid in base):
                        continue
                    it = items.get(sid)
                    if it:
                        delta += (now - was) * (it.get('pointsOverrides') or {}).get(SLOT_OF.get(pool[pid], ''), it.get('points', 0))
                    ch.append([int(sid), num(was), num(now)])
                    stat_ids.add(sid)
                if ch:
                    out.append([pid, num(delta), ch])
        if out:
            SC[w] = out

    # ---- draft
    dd = (load(lid, y, 'league_mDraftDetail') or S).get('draftDetail') or {}
    picks = []
    for p in dd.get('picks') or []:
        picks.append([p.get('overallPickNumber'), p.get('roundId'), p.get('roundPickNumber'), p.get('teamId'), p.get('playerId'),
                      1 if p.get('keeper') else 0, p.get('autoDraftTypeId', 0), p.get('bidAmount', 0)])
    draft = {'done': int((dd.get('completeDate') or 0) / 1000), 'picks': picks}

    # ---- adds, drops and waiver claims (trades come from the site's own trade history)
    tx, seen_tx = [], set()
    for w in range(0, 19):
        d = load(lid, y, 'week_%02d_transactions' % w)
        for t in (d or {}).get('transactions') or []:
            kind = {'FREEAGENT': 'FA', 'WAIVER': 'WV', 'ROSTER': 'RO'}.get(t.get('type'))
            status = t.get('status') or ''
            if not kind or not (status == 'EXECUTED' or status.startswith('FAILED')) or t.get('id') in seen_tx:
                continue
            seen_tx.add(t.get('id'))
            adds = [i['playerId'] for i in t.get('items') or [] if i.get('type') == 'ADD']
            drops = [i['playerId'] for i in t.get('items') or [] if i.get('type') == 'DROP']
            if not adds and not drops:
                continue
            when = t.get('processDate') or t.get('proposedDate') or 0
            tx.append([int(when / 1000), t.get('scoringPeriodId', w), t.get('teamId'), kind,
                       '' if status == 'EXECUTED' else status[7:], t.get('bidAmount', 0), adds, drops])
    tx.sort(key=lambda t: -t[0])

    # ---- names for everyone mentioned
    used = set()
    for wk in weeks.values():
        for rows in wk.values():
            used.update(r[0] for r in rows)
    # each roster as ESPN last holds it (its Offseason view once a season ends), with how each player got there:
    # team -> [[player, slot, D(raft) / A(dd) / T(rade), NFL team]]
    off = {}
    for t in (load(lid, y, 'league_mRoster') or {}).get('teams', []):
        ent = (t.get('roster') or {}).get('entries') or []
        for e in ent:
            note((e.get('playerPoolEntry') or {}).get('player'))
        if ent:
            off[str(t['id'])] = [[e['playerId'], e.get('lineupSlotId', 20), (e.get('acquisitionType') or '?')[0],
                                  ((e.get('playerPoolEntry') or {}).get('player') or {}).get('proTeamId', 0)] for e in ent]
            used.update(e['playerId'] for e in ent)
    used.update(p[4] for p in picks)
    for t in tx:
        used.update(t[6]); used.update(t[7])
    pidx = {}
    for pid in sorted(used):
        n = names.get(pid)
        if not n:
            sp = site_players.get(str(pid))
            n = [sp['n'], {'QB': 1, 'RB': 2, 'WR': 3, 'TE': 4, 'K': 5, 'D/ST': 16}.get(sp.get('pos'), 0), 0] if sp else ['Player %s' % pid, 0, 0]
        pidx[str(pid)] = n + tot.get(pid, [None, None, 0, None, None, 0, None, '', []])

    rs, sc = se.get('rosterSettings', {}), sc0
    core = {
        'y': y, 'lid': lid, 'name': se.get('name', ''), 'size': len(teams),
        'status': {'first': st.get('firstScoringPeriod', 1), 'final': final, 'latest': latest, 'mp': st.get('currentMatchupPeriod', 0),
                   'done': bool(latest >= final and all(g[6] != 'UNDECIDED' for g in games)), 'updated': int((st.get('standingsUpdateDate') or 0) / 1000)},
        'divs': [[d['id'], d['name']] for d in se['scheduleSettings'].get('divisions', [])],
        'mps': {str(k): v for k, v in sorted(mps.items())},
        'reg': se['scheduleSettings'].get('matchupPeriodCount', 0),
        'set': {
            'acq': clean(se.get('acquisitionSettings', {})), 'draft': clean(se.get('draftSettings', {})),
            'fin': clean(se.get('financeSettings', {})), 'trade': clean(se.get('tradeSettings', {})),
            'sched': clean({k: v for k, v in se['scheduleSettings'].items() if k not in ('divisions', 'matchupPeriods')}),
            'roster': clean({k: v for k, v in rs.items() if k not in ('lineupSlotCounts', 'positionLimits', 'lineupSlotStatLimits')}),
            'slots': {k: v for k, v in rs.get('lineupSlotCounts', {}).items() if v},
            'limits': {k: v for k, v in rs.get('positionLimits', {}).items() if v},
            'scoring': clean({k: v for k, v in sc.items() if k != 'scoringItems'}),
            'items': sorted([[i['statId'], num(i.get('points', 0), 4), {k: num(v, 4) for k, v in (i.get('pointsOverrides') or {}).items()}]
                             for i in sc.get('scoringItems', [])], key=lambda i: i[0]),
            'public': bool(se.get('isPublic')),
            # ESPN's own name, short name and page order for each stat the league scores
            'names': {str(i['statId']): [STAT_NAMES.get(str(i['statId']), 'Stat %s' % i['statId'])] + STAT_ABBR.get(str(i['statId']), ['', 999])
                      for i in sc.get('scoringItems', [])},
        },
        'teams': teams, 'games': games, 'weeks': weeks, 'pj': PJ, 'off': off, 'P': pidx, 'draft': draft, 'tx': tx, 'nfl': N,
        # ESPN's OPRK: where each NFL team ranks in fantasy points given up to a position ({position: {NFL team: rank}})
        'oprk': {pos: {str(r[0]): r[1] for r in rows if r[1]} for pos, rows in PA.items()},
    }
    if not core['status']['done']:      # a season still being played: say when this copy was taken
        try:
            with open(os.path.join(ARC, 'index.json')) as f:
                core['saved'] = json.load(f).get('saved', '')
        except OSError:
            pass
    os.makedirs(OUT, exist_ok=True)
    sizes = []
    for name, obj in (('%d.json' % y, core), ('%d-players.json' % y, {'y': y, 'P': prow, 'PA': PA, 'SC': SC, 'SN': {k: STAT_NAMES.get(k, 'Stat ' + k) for k in sorted(stat_ids, key=int)}}),
                      ('%d-box.json' % y, {'y': y, 'W': BX})):
        s = json.dumps(obj, separators=(',', ':'), ensure_ascii=False)
        with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
            f.write(s)
        sizes.append(len(s.encode('utf-8')))
    print('%d: %d teams, %d games, %d weeks of lineups (%d team scores checked, %d off), %d picks, %d moves, %d players  [%d KB + %d KB + %d KB]' % (
        y, len(teams), len(games), len(weeks), checks[0], checks[1], len(picks), len(tx), len(prow), sizes[0] / 1024, sizes[1] / 1024, sizes[2] / 1024))
    if swapped:
        print('      weekly score labels swapped back in round(s)', sorted(swapped))
    for o in odd:
        print('      ' + o)
    return {'y': y, 'lid': lid, 'name': core['name'], 'teams': len(teams), 'final': final, 'latest': latest, 'done': core['status']['done'],
            'bytes': sizes,
            # every team's finish, for League History: finish, team id, name, owner key, owner names, W, L, T, PF, PA, seed
            'hist': [[t['fin'], t['id'], t['n'], t['o'], t['own']] + t['r'] + [t['pf'], t['pa'], t['seed']] for t in teams]}


def main():
    only = [int(a) for a in sys.argv[1:] if a.isdigit()]
    with open(os.path.join(ROOT, 'data', 'players.json')) as f:
        site_players = json.load(f)['p']
    idx_path = os.path.join(OUT, 'index.json')
    old = {}
    if os.path.exists(idx_path):
        with open(idx_path) as f:
            old = {s['y']: s for s in json.load(f).get('seasons', [])}
    for y in range(FIRST, LAST + 1):
        if only and y not in only:
            continue
        r = season(y, site_players)
        if r:
            old[y] = r
    os.makedirs(OUT, exist_ok=True)
    with open(idx_path, 'w') as f:
        json.dump({'seasons': [old[y] for y in sorted(old)]}, f, separators=(',', ':'))


if __name__ == '__main__':
    main()

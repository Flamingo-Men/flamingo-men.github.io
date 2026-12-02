# Playoff paths for the home page (Kyle 2026-12-01): pick a team and see every way it can still make the playoffs, as which of
# the remaining regular-season games have to go which way, or that it has clinched / is eliminated. The same for winning the
# division, which comes with a bye. dashboard.py calls compute() in the last three regular-season weeks and puts the result in
# data/dashboard.json, so the weekly refresh and the game-day refresh both keep it current.
#
# Seeding is ESPN's for this league: each division winner is in (and gets a top seed and a bye); the other spots go to the best
# records among everyone else. Equal records are broken by total points scored (ESPN's TOTAL_POINTS_SCORED rule, and Kyle's
# call). Nobody knows future points, so whenever a way in ends in a tie on record, it says so and names who it comes down to.
#
# How it works: each remaining game is one bit, so the 2^games ways the rest of the season can go are the bits of one big Python
# integer, and "every outcome where Kyle is in" is a set built with fast integer AND/OR (three weeks = 18 games = 262,144 ways).
# A path is a prime implicant of that set: a shortest list of results that gets the team in whatever else happens.
#
# Long shots (Kyle 2026-12-02): a path that ends in a points tiebreaker against a team far ahead on points shows as "very
# unlikely" in a closed dropdown. The chance is rough: today's points gap plus the rest of the season at each team's scoring
# rate so far, give or take this season's week-to-week spread (never taken as less than 25 points a week).
import collections, functools, itertools, math

VERSION = 2    # bump when the output changes shape, so dashboard.py doesn't reuse an older answer
LIST = 24      # paths listed per row; the row's rule sentence still covers every case past that
BUDGET = 2048  # outcomes per row we look at one by one to sort out who a points tiebreaker is against
UNLIKELY = 0.05  # a points path with less than a 5% chance is "very unlikely"


def _bit(N, g):
    """Every outcome number below N whose bit g is set, as a bitset."""
    blk = 1 << g
    return ((1 << N) - 1) // ((1 << (2 * blk)) - 1) * (((1 << blk) - 1) << blk)


_pop = int.bit_count if hasattr(int, 'bit_count') else (lambda x: bin(x).count('1'))   # bit_count needs Python 3.10


def _ones(x):
    s = bin(x)[:1:-1]
    return [i for i, c in enumerate(s) if c == '1']


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _implies(R, R2):
    """Beating every team in some group of R also beats every team in some group of R2."""
    return all(any(set(m2) <= set(m) for m2 in R2) for m in R)


class Race:
    def __init__(s, teams, games, nplayoff, nbyes, sd=None):
        # teams: {owner: dict(w=wins, l=losses, pf=points for, div=division id)}; games: [(week, a, b)] still to play;
        # sd: this season's week-to-week spread of a team's score, for the long-shot chances
        s.T = teams
        s.left = max(1, len({g[0] for g in games}))
        s.sd = max(sd or 0, 25.0)
        s.O = sorted(teams, key=lambda o: (-teams[o]['w'], -teams[o]['pf'], o))
        s.games = sorted(games, key=lambda g: g[0])
        s.G = len(s.games); s.N = 1 << s.G; s.FULL = (1 << s.N) - 1
        divs = sorted({teams[o]['div'] for o in teams})
        s.divs = divs if len(divs) > 1 else []
        s.npo, s.nbye = nplayoff, nbyes
        s.slots = nplayoff - len(s.divs)          # spots that don't come from winning a division
        s.V = [_bit(s.N, g) for g in range(s.G)]  # outcomes where game g's first team wins
        s.M0 = [s.FULL ^ v for v in s.V]
        s.mine = {o: [g for g, (_, a, b) in enumerate(s.games) if o in (a, b)] for o in s.O}
        s.E = {}                                  # E[o][k]: outcomes where o finishes with exactly k wins
        for o in s.O:
            cnt = [s.FULL]
            for g in s.mine[o]:
                Y = s.V[g] if s.games[g][1] == o else s.M0[g]; nY = s.FULL ^ Y
                nc = [0] * (len(cnt) + 1)
                for j, B in enumerate(cnt):
                    nc[j] |= B & nY; nc[j + 1] |= B & Y
                cnt = nc
            s.E[o] = {teams[o]['w'] + j: B for j, B in enumerate(cnt) if B}
        s._need = {}

    # ---- which outcomes put a team in ----
    def ge(s, o, v):
        out = 0
        for k, B in s.E[o].items():
            if k >= v: out |= B
        return out

    def _fewer(s, o, v, k):
        """Outcomes where fewer than k teams, not counting o or the division winners, finish with v or more wins."""
        groups = ([([t for t in s.O if t != o and s.T[t]['div'] == d], True) for d in s.divs] if s.divs
                  else [([t for t in s.O if t != o], False)])
        acc = {0: s.FULL}
        for mem, free in groups:
            dist = [s.FULL]
            for t in mem:
                Y = s.ge(t, v); nY = s.FULL ^ Y
                nd = [0] * (len(dist) + 1)
                for j, B in enumerate(dist):
                    if B: nd[j] |= B & nY; nd[j + 1] |= B & Y
                dist = nd
            nacc = collections.defaultdict(int)
            for a, A in acc.items():
                for j, B in enumerate(dist):
                    c = a + (max(0, j - 1) if free else j)   # a division's best team takes the division's own spot
                    if B and c < k: nacc[c] |= A & B
            acc = nacc
        out = 0
        for B in acc.values(): out |= B
        return out

    def _title(s, o, v):
        """Outcomes where nobody else in o's division finishes with v or more wins."""
        out = s.FULL
        for t in s.O:
            if t != o and s.T[t]['div'] == s.T[o]['div']: out &= s.FULL ^ s.ge(t, v)
        return out

    def byes_by_division(s):
        return bool(s.divs) and len(s.divs) == s.nbye

    def sets(s, o, kind):
        """(IN, TIE) for kind 'po' (playoffs) or 'bye': outcomes where o is in whatever the points, and outcomes where
        it comes down to points. With o on v wins, losing every tie on record is the same as everyone on v counting as
        ahead of it (u = v), and winning every tie the same as only teams on v+1 or more counting (u = v + 1)."""
        IN = TIE = 0
        for v, Ev in s.E[o].items():
            def ok(u):   # o is in when everybody it would need to beat on points has u or more wins
                if kind == 'bye':
                    return s._title(o, u) if s.divs else s._fewer(o, u, s.nbye)
                return (s._title(o, u) | s._fewer(o, u, s.slots)) if s.divs else s._fewer(o, u, s.npo)
            sure, best = ok(v), ok(v + 1)
            IN |= Ev & sure; TIE |= Ev & best & ~sure
        return IN, TIE

    # ---- one outcome at a time (the slow, obvious way; used for points tiebreakers and to check the fast way) ----
    def wins(s, x):
        w = {o: s.T[o]['w'] for o in s.O}
        for g, (_, a, b) in enumerate(s.games): w[a if x >> g & 1 else b] += 1
        return w

    def seeded(s, o, w, above, kind):
        """Is o in (kind 'bye': does it get a bye) when the teams in `above` finish ahead of it on points and the rest of
        its tie group behind it? Everyone else keeps their current points order, which can't change o's fate."""
        tie = {t for t in s.O if t != o and w[t] == w[o]}
        key = lambda t: (w[t], (2 if t in above else 0) if t in tie else 1 if t == o else s.T[t]['pf'])
        if s.divs:
            win = [max((t for t in s.O if s.T[t]['div'] == d), key=key) for d in s.divs]
            if kind == 'bye':
                return o in (win if s.byes_by_division() else sorted(win, key=key, reverse=True)[:s.nbye])
            if o in win: return True
            return o in sorted((t for t in s.O if t not in win), key=key, reverse=True)[:s.slots]
        return o in sorted(s.O, key=key, reverse=True)[:s.nbye if kind == 'bye' else s.npo]

    def need(s, o, x, kind):
        """For an outcome that comes down to points: the smallest groups of tied teams o would have to outscore (any one
        group is enough)."""
        w = s.wins(x)
        k = (o, kind, tuple(w[t] for t in s.O))
        if k not in s._need:
            tie = [t for t in s.O if t != o and w[t] == w[o]]
            R = []
            for r in range(len(tie) + 1):
                for B in itertools.combinations(tie, r):
                    if any(set(m) <= set(B) for m in R): continue
                    if s.seeded(o, w, set(tie) - set(B), kind): R.append(B)
            s._need[k] = tuple(R)
        return s._need[k]

    def chance(s, o, R):
        """Rough chance that o finishes with more points than every team in at least one group of R."""
        per = lambda x: s.T[x]['pf'] / max(1, s.T[x]['w'] + s.T[x].get('l', 0))
        def beat(t):
            d = s.T[o]['pf'] - s.T[t]['pf'] + s.left * (per(o) - per(t))
            return _phi(d / (s.sd * math.sqrt(2 * s.left)))
        return max((functools.reduce(lambda a, t: a * beat(t), M, 1.0) for M in R), default=1.0)

    # ---- paths: prime implicants of an outcome set ----
    def dep(s, T, g):
        return (T & s.M0[g]) != ((T >> (1 << g)) & s.M0[g])

    def cof(s, T, g, side):
        """T with game g fixed to `side`, copied across both values of g (so g drops out)."""
        if side:
            B = T & s.V[g]; return B | (B >> (1 << g))
        A = T & s.M0[g]; return A | (A << (1 << g))

    def primes(s, T):
        memo = {}
        def rec(T, start):
            # split on the lowest game T depends on; T doesn't depend on any game below it, and neither do its halves
            if not T: return []
            if T == s.FULL: return [frozenset()]
            if T in memo: return memo[T]
            g = next(g for g in range(start, s.G) if s.dep(T, g))
            T0, T1 = s.cof(T, g, 0), s.cof(T, g, 1)
            both = rec(T0 & T1, g + 1); seen = set(both)
            out = both + [c | {(g, 0)} for c in rec(T0, g + 1) if c not in seen] + [c | {(g, 1)} for c in rec(T1, g + 1) if c not in seen]
            memo[T] = out
            return out
        return rec(T, 0)

    def cube(s, c):
        m = s.FULL
        for g, side in c: m &= s.V[g] if side else s.M0[g]
        return m

    def order(s, c):
        return sorted(c, key=lambda gs: (s.games[gs[0]][0], gs[0]))

    # ---- one team ----
    def side(s, o, g, won):
        return 1 if (s.games[g][1] == o) == bool(won) else 0

    def team(s, o, kind, divname):
        IN, TIE = s.sets(o, kind)
        if IN == s.FULL: return dict(st='in')
        if not (IN | TIE): return dict(st='out')
        mine = s.mine[o]
        rows = []
        for y in itertools.product((1, 0), repeat=len(mine)):   # o's own results, best first
            Ib, Tb, branch = IN, TIE, s.FULL
            for g, won in zip(mine, y):
                sd = s.side(o, g, won)
                Ib, Tb = s.cof(Ib, g, sd), s.cof(Tb, g, sd)
                branch &= s.V[g] if sd else s.M0[g]
            v = s.T[o]['w'] + sum(y)
            own = ''.join('W' if won else 'L' for won in y)
            if Ib == s.FULL: row = dict(st='in')
            elif not (Ib | Tb): row = dict(st='out')
            else:
                row = dict(st='help' if Ib else 'pts', v=v)
                P = sorted(s.primes(Ib), key=lambda c: (len(c), [(s.games[g][0], g) for g, _ in s.order(c)]))
                row['p'] = [[[g, sd] for g, sd in s.order(c)] for c in P[:LIST]]
                row['more'] = max(0, len(P) - LIST)
                pp, tie = s._points(o, kind, Ib, Tb, TIE & branch)
                if pp is not None:
                    row['pp'] = []
                    for c, R in pp[:LIST]:
                        p_ = s.chance(o, R)
                        x = dict(c=[[g, sd] for g, sd in s.order(c)], r=[list(m) for m in R], pc=round(100 * p_, 1))
                        if p_ < UNLIKELY: x['u'] = 1
                        row['pp'].append(x)
                    row['pmore'] = max(0, len(pp) - LIST)
                    if row['st'] == 'pts' and pp and not row['pmore'] and all(x.get('u') for x in row['pp']): row['u'] = 1
                rule = s._rule(o, kind, mine, y, v, IN, branch, divname)
                if rule:
                    if Tb: rule['tie'] = tie if tie is not None else rule['tie']
                    else: rule.pop('tie', None)
                    row['rule'] = rule
            row['own'] = [own]
            # same answer as an earlier row (say, either win is enough): one row for both
            twin = next((r for r in rows if {k: x for k, x in r.items() if k not in ('own', 'v')} == {k: x for k, x in row.items() if k not in ('own', 'v')}
                         and (r['st'] in ('in', 'out') or r.get('v') == row.get('v'))), None)
            if twin: twin['own'].append(own)
            else: rows.append(row)
        return dict(st='alive', rows=rows)

    def _points(s, o, kind, Ib, Tb, Traw):
        """Paths that end in a points tiebreaker: each one is a set of results plus a points condition that is enough to get
        o in (outscore these teams). Every outcome where it comes down to points is covered with as few paths as we can."""
        if not Tb: return [], []
        xs = _ones(Traw)
        if len(xs) > BUDGET: return None, None
        byR = collections.defaultdict(int)
        for x in xs: byR[s.need(o, x, kind)] |= 1 << x
        spread = lambda m: _spread(s, m, s.mine[o])
        byR = {R: spread(m) for R, m in byR.items()}
        tie = sorted({t for R in byR for grp in R for t in grp}, key=s.O.index)
        cand = []
        for R, mask in byR.items():
            ok = Ib
            for R2, m2 in byR.items():
                if _implies(R, R2): ok |= m2   # outscoring R's teams is enough in these ties too
            for c in s.primes(ok):
                cm = s.cube(c)
                if cm & mask: cand.append((c, R, cm))
        # cover the ties o has a fair shot at with paths it has a fair shot at, so no long-shot condition stands in for an
        # easy one, then the long shots. (Outscoring R is never likelier than outscoring a weaker R2, so a fair-shot path
        # only ever covers fair-shot ties.)
        ch = {R: s.chance(o, R) for R in byR}
        fair = functools.reduce(lambda a, R: a | byR[R] if ch[R] >= UNLIKELY else a, byR, 0)
        left, out = Tb, []
        for pool, aim in (([x for x in cand if ch[x[1]] >= UNLIKELY], fair), (cand, s.FULL)):
            want = left & aim
            while want:
                c, R, cm = max(pool, key=lambda t: (_pop(t[2] & want), -len(t[0])))
                if not cm & want: break   # can't happen (each tie's own group of paths covers it), but never loop forever
                out.append((c, R)); left &= ~cm; want &= ~cm
        out.sort(key=lambda t: (ch[t[1]] < UNLIKELY, len(t[0]), [(s.games[g][0], g) for g, _ in s.order(t[0])]))
        return out, tie

    def _rule(s, o, kind, mine, y, v, IN, branch, divname):
        """The row in one sentence, by records: who has to stay under v wins. Checked against the exact answer, and
        left out if it doesn't match."""
        lo, free = {}, {}
        for t in s.O:
            if t == o: continue
            lo[t] = s.T[t]['w'] + sum(1 for g, won in zip(mine, y) if t in s.games[g][1:] and not won)
            free[t] = sum(1 for g in range(s.G) if t in s.games[g][1:] and g not in mine)
        hi = {t: lo[t] + free[t] for t in lo}
        reach = lambda t: [t, v - lo[t], free[t]]     # team, wins it still needs to reach v, games it has left
        mates = [t for t in lo if s.divs and s.T[t]['div'] == s.T[o]['div']]
        rule = dict(v=v)
        title = None
        if s.divs and (kind == 'po' or s.byes_by_division()):
            if all(lo[t] < v for t in mates):
                title = dict(div=divname.get(s.T[o]['div'], ''), m=[reach(t) for t in mates if hi[t] >= v])
            rule['title'] = title
        if kind == 'po':
            groups = [[t for t in lo if s.T[t]['div'] == d] for d in s.divs] if s.divs else [list(lo)]
            base, cands, freed = 0, [], []
            for d, mem in zip(s.divs or [None], groups):
                sure = [t for t in mem if lo[t] >= v]
                maybe = [t for t in mem if lo[t] < v <= hi[t]]
                if s.divs:
                    base += max(0, len(sure) - 1)
                    if not sure and maybe: freed.append(d)
                else: base += len(sure)
                cands += maybe
            rule['need'] = (s.slots if s.divs else s.npo) - base
            rule['c'] = [reach(t) for t in sorted(cands, key=lambda t: (v - lo[t], s.O.index(t)))]
            rule['free'] = [divname.get(d, '') for d in freed]
        elif not s.divs:
            return None   # byes in a league without divisions: the paths list says it all
        rule['tie'] = [t for t in s.O if t in lo and lo[t] <= v <= hi[t] and (kind == 'po' or t in mates)]

        # does the sentence match the exact answer for every outcome in this row?
        says = 0
        if title is not None: says = s.FULL ^ functools.reduce(lambda a, t: a | s.ge(t, v), mates, 0)
        if kind == 'po':
            acc = {0: s.FULL}
            for d in (s.divs or [None]):
                dist = [s.FULL]
                for t, _, _ in rule['c']:
                    if d is not None and s.T[t]['div'] != d: continue
                    Y = s.ge(t, v); nY = s.FULL ^ Y
                    nd = [0] * (len(dist) + 1)
                    for j, B in enumerate(dist):
                        if B: nd[j] |= B & nY; nd[j + 1] |= B & Y
                    dist = nd
                nacc = collections.defaultdict(int)
                for a, A in acc.items():
                    for j, B in enumerate(dist):
                        c = a + (max(0, j - 1) if d in freed else j)
                        if B and c < rule['need']: nacc[c] |= A & B
                acc = nacc
            for B in acc.values(): says |= B
        if (says & branch) != (IN & branch): return None
        return rule


def _spread(s, m, games):
    for g in games:
        m = m | ((m & s.M0[g]) << (1 << g)) | ((m & s.V[g]) >> (1 << g))
    return m


def compute(teams, games, nplayoff, divname=None, root_week=None, sd=None):
    """teams: {owner: dict(w, l, pf, div)}; games: [(week, a, b)] still to play in the regular season; sd: week-to-week
    spread of a team's score this season. Returns the paths block for dashboard.json (owners as keys; games referenced by
    index into 'games')."""
    divname = divname or {}
    size = 1
    while size < nplayoff: size *= 2
    R = Race(teams, games, nplayoff, size - nplayoff, sd)
    out = dict(weeks=sorted({g[0] for g in R.games}), games=[list(g) for g in R.games], n=R.N, teams={})
    wk = root_week or (out['weeks'][0] if out['weeks'] else None)
    for o in R.O:
        po = R.team(o, 'po', divname)
        bye = R.team(o, 'bye', divname) if R.nbye and (R.byes_by_division() or not R.divs) else None
        # this week's rooting guide for the race that's still open: how much each result moves the share of ways in
        race = 'po' if po['st'] == 'alive' else 'bye' if bye and bye['st'] == 'alive' else None
        root = []
        if race:
            IN, TIE = R.sets(o, race)
            half = R.N // 2
            for g, (w_, a, b) in enumerate(R.games):
                if w_ != wk: continue
                d = (_pop(IN & R.V[g]) - _pop(IN & R.M0[g]) + (_pop(TIE & R.V[g]) - _pop(TIE & R.M0[g])) / 2) * 100 / half
                if abs(d) >= 0.05: root.append([g, 1 if d > 0 else 0, round(abs(d), 1)])
            root.sort(key=lambda r: -r[2])
        out['teams'][o] = dict(w=teams[o]['w'], l=teams[o].get('l', 0), pf=round(teams[o]['pf'], 2), div=divname.get(teams[o]['div'], ''), po=po, bye=bye,
                               root=dict(k=race, g=root) if race else None, mine=R.mine[o])
    return out

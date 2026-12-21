# Saves everything ESPN's fantasy API holds for the league as raw JSON, under ../archive/espn/ (Kyle 2026-12-21).
# The league is leaving ESPN, and ESPN deletes a league's pages once it is gone, so this is the league's own copy:
# every season of the main league (92604, 2018 on) and of the separate league that hosted 2023 (604928347).
#
# Usage:  ESPN_S2=... ESPN_SWID=... python3 src/archive.py [--fresh] [--only 2025[,2026]] [--private DIR] [--corrections]
#   --fresh     download again even when a file is already saved (the season being played is always downloaded again)
#   --only      just these seasons
#   --private   also save league chat, message board and direct messages into DIR, plus every trade offer that was never
#               accepted. Those are people's own words and private dealings, so they never go into this public repo;
#               DIR must be outside it.
#   --corrections   only fetch the stat corrections files below and leave every league file as it is
# The cookies are read from the environment and are never written anywhere.
#
# What is saved, one gzipped JSON file per request (see archive/espn/index.json for the full list):
#   <league>/<season>/league_<view>.json.gz        every league view ESPN has (settings, teams, standings, draft, schedule ...)
#   <league>/<season>/week_NN_boxscore.json.gz     each week's matchups with both lineups and every player's stat line
#   <league>/<season>/week_NN_transactions.json.gz each week's adds, drops, waiver claims and trades
#   <league>/<season>/week_NN_roster.json.gz       every team's roster that week, kept when a team had no game (byes) and for week 0
#   <league>/<season>/players.json.gz              every player in the league's pool: weekly stats, weekly projections, ownership, ranks
#   <league>/<season>/activity_<type>.json.gz      the league's activity feed (only ESPN's current season has one)
#   nfl/<season>/*.json.gz                         the NFL schedule ESPN scored against (bye weeks, opponents)
#   nfl/<season>/stat_corrections.json.gz          the stats ESPN changed after the games, week by week, with the values they replaced
#                                                  (18 small requests a season kept in one file)
# What is changed before saving, because the repo is public: ESPN account ids become "{member:First Last}", ESPN
# usernames and notification settings are blanked, trade offers that were never accepted are left out (ESPN only ever
# showed those to the two teams involved), waiver claims that were cancelled or never processed are left out (only the
# team that made them saw them), votes on a trade lose the name of who cast them, and anything still pending in the
# season being played is left out. With --private, the complete transaction lists are saved there too.
import gzip,hashlib,io,json,os,re,sys,time,urllib.request,urllib.error
here=os.path.dirname(os.path.abspath(__file__)); root=os.path.dirname(here)
OUT=os.path.join(root,'archive','espn')
B='https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl'
LEAGUES=[92604,604928347]
FIRST,LAST=2018,2026            # seasons to try for each league; ones ESPN doesn't have are skipped
NOW=LAST                        # the season being played: always downloaded again
VIEWS=['mSettings','mTeam','mStatus','mStandings','mNav','mDraftDetail','mMatchupScore','mMatchup','mScoreboard','mLiveScoring',
       'mPositionalRatings','mPositionalRatingsStats','mTopPerformers','mRoster','mSchedule','modular','kona_game_state','players_wl','mMembers']
ACTIVITY=['ACTIVITY_TRANSACTIONS','ACTIVITY_SETTINGS','ACTIVITY_STATUS','ACTIVITY_SCHEDULE','REMINDER_ACTIVATE','REMINDER_SCHEDULE','NOTE','POLL','OTHER']
WORDS=['CHAT_ALL_MEMBERS','CHAT','CHAT_DIRECT_MESSAGE','MSG_BOARD','MSG_BOARD_GROUP','MSG_BOARD_MATCHUP','EMAIL']   # --private only

args=sys.argv[1:]
FRESH='--fresh' in args
CORR='--corrections' in args
ONLY={int(x) for x in args[args.index('--only')+1].split(',')} if '--only' in args else None
PRIV=os.path.abspath(args[args.index('--private')+1]) if '--private' in args else None
if PRIV and os.path.commonpath([PRIV,root])==root: sys.exit('--private must point outside the repo.')
S2,SW=os.environ.get('ESPN_S2',''),os.environ.get('ESPN_SWID','')
if not S2: sys.exit('Set ESPN_S2 (and ESPN_SWID) in the environment first. They are never written to a file.')
HDR={'Cookie':'; '.join([f'espn_s2={S2}']+([f'SWID={SW}'] if SW else [])),'Accept':'application/json','Accept-Encoding':'gzip','User-Agent':'Mozilla/5.0'}

def get(url,filt=None,tries=4):
    """-> (http status, parsed JSON or None)"""
    h=dict(HDR)
    if filt: h['X-Fantasy-Filter']=json.dumps(filt,separators=(',',':'))
    for i in range(tries):
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=120); b=r.read()
            if r.headers.get('Content-Encoding')=='gzip': b=gzip.decompress(b)
            time.sleep(0.25)
            return r.status,json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code in (401,403,404,400): return e.code,None
            err=f'HTTP {e.code}'
        except Exception as e: err=type(e).__name__
        time.sleep(2*(i+1))
    print(f'  ! gave up on {url.split("?",1)[-1][:80]} ({err})'); return 0,None

# ---- what must not be published ----
GUID=re.compile(r'\{[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\}')
NAMES={}                                    # ESPN account id -> "{member:First Last}"
def learn(obj):
    for m in (obj.get('members') or []) if isinstance(obj,dict) else []:
        g=m.get('id')
        if isinstance(g,str) and GUID.fullmatch(g) and g.upper() not in NAMES:
            nm=' '.join(x for x in [(m.get('firstName') or '').strip().title(),(m.get('lastName') or '').strip().title()] if x)
            tag='{member:'+(nm or 'unknown-'+hashlib.sha256(g.upper().encode()).hexdigest()[:8])+'}'
            while tag in NAMES.values(): tag=tag[:-1]+' II}'
            NAMES[g.upper()]=tag
def alias(g): return NAMES.get(g.upper()) or '{member:unknown-'+hashlib.sha256(g.upper().encode()).hexdigest()[:8]+'}'
def scrub(o,live=False):
    if isinstance(o,dict):
        out={}
        for k,v in o.items():
            if k=='displayName' and 'firstName' in o and 'notificationSettings' in o or k=='displayName' and isinstance(o.get('id'),str) and GUID.fullmatch(o['id']): out[k]=''
            elif k=='notificationSettings': out[k]=[]
            elif k in ('email','emailAddress','clientAddress'): out[k]=None
            elif live and k=='pendingTransactionIds': out[k]=None
            else: out[GUID.sub(lambda m:alias(m.group()),k) if isinstance(k,str) else k]=scrub(v,live)
        return out
    if isinstance(o,list): return [scrub(x,live) for x in o]
    if isinstance(o,str): return GUID.sub(lambda m:alias(m.group()),o)
    return o

AGREED=('TRADE_ACCEPT','TRADE_UPHOLD','TRADE_VETO')
def open_tx(ts,live,agreed):
    # The transactions fit to publish. A trade offer that was never accepted (and its cancel or decline) stayed between
    # the two teams on ESPN, so it is left out; so is a waiver claim that was cancelled or never processed (only the
    # team that made it ever saw it), and anything still waiting to process in the season being played.
    # A member's vote to veto or uphold a trade is kept, but not who cast it (ESPN never showed that either).
    out=[]
    for t in ts:
        ty=t.get('type') or ''
        if ty.startswith('TRADE'):
            if ty not in AGREED and t.get('id') not in agreed: continue
            if ty in ('TRADE_VETO','TRADE_UPHOLD') and not t.get('isLeagueManager') and not t.get('items') and (t.get('teamId') is not None or t.get('memberId')): t=dict(t,teamId=None,memberId=None)
        elif ty=='WAIVER' and t.get('status') in ('CANCELED','PENDING'): continue   # pulled back, or never ran: only that team ever saw it
        elif live and t.get('status')=='PENDING': continue
        out.append(t)
    return out

INDEX={}                                    # relative path -> facts about the file
def write(path,obj):
    raw=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
    low=raw.decode('utf-8','ignore').lower()
    if S2.lower() in low or (SW and SW.strip('{}').lower() in low): sys.exit(f'Refusing to write {path}: it holds a login value.')
    if any(g.strip('{}').lower() in low for g in NAMES): sys.exit(f'Refusing to write {path}: it still holds an ESPN account id.')
    os.makedirs(os.path.dirname(path),exist_ok=True)
    buf=io.BytesIO()
    with gzip.GzipFile(fileobj=buf,mode='wb',compresslevel=9,mtime=0) as z: z.write(raw)
    open(path,'wb').write(buf.getvalue())
    return len(raw),len(buf.getvalue())
def count(obj):
    c={}
    if isinstance(obj,dict):
        for k in ('teams','members','schedule','transactions','players','topics'):
            if isinstance(obj.get(k),list): c[k]=len(obj[k])
        if isinstance(obj.get('weeks'),dict): c['corrections']=sum(len(v) for v in obj['weeks'].values())
        if isinstance(obj.get('draftDetail'),dict) and obj['draftDetail'].get('picks'): c['picks']=len(obj['draftDetail']['picks'])
    elif isinstance(obj,list): c['items']=len(obj)
    return c
def keep(rel,what,obj,live=False,base=OUT):
    learn(obj); obj=scrub(obj,live); n,z=write(os.path.join(base,rel),obj)
    if base==OUT: INDEX[rel]=dict(what=what,bytes=n,gz=z,**count(obj))
def have(rel,y): return not FRESH and y!=NOW and os.path.exists(os.path.join(OUT,rel))
def reuse(rel,what):
    f=os.path.join(OUT,rel); obj=json.loads(gzip.open(f).read()); INDEX[rel]=dict(what=what,bytes=len(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()),gz=os.path.getsize(f),**count(obj))

def players_filter(y,last):
    extra=[f'00{y}',f'10{y}',f'00{y-1}']+[f'11{y}{w}' for w in range(1,last+1)]   # season totals and projections, last season, each week's projection
    return {'players':{'limit':5000,'sortPercOwned':{'sortPriority':1,'sortAsc':False},'filterStatsForTopScoringPeriodIds':{'value':last+2,'additionalValue':extra}}}
def topics_filter(t,off): return {'topics':{'filterType':{'value':[t]},'limit':100,'limitPerMessageSet':{'value':1000},'offset':off,'sortMessageDate':{'sortPriority':1,'sortAsc':False},'sortFor':{'sortPriority':2,'sortAsc':False}}}

def season(lid,y):
    base=f'{B}/seasons/{y}/segments/0/leagues/{lid}'; d=f'{lid}/{y}'; live=(y==NOW)
    st,S=get(base+'?view=mStatus')
    if st!=200 or not S: return print(f'{lid} {y}: not on ESPN (HTTP {st})') if st in (404,401,403) else sys.exit(f'{lid} {y}: could not read the league (HTTP {st}). Are the cookies still good?')
    learn(S); status=S.get('status') or {}
    last=max(status.get('finalScoringPeriod') or 0,18 if y>=2021 else 17)
    print(f'{lid} {y}: weeks 0-{last}'); sys.stdout.flush()
    for v in VIEWS:
        rel=f'{d}/league_{v}.json.gz'; what=f'League view {v}'
        if have(rel,y): reuse(rel,what); continue
        st,j=get(f'{base}?view={v}')
        if j is not None: keep(rel,what,j,live)
        else: print(f'  ! {v}: HTTP {st}')
    rel=f'{d}/players.json.gz'; what='Every player in the league pool: weekly stats and projections in league scoring, ownership, ranks, who rosters him'
    if have(rel,y): reuse(rel,what)
    else:
        st,j=get(f'{base}?view=kona_player_info&scoringPeriodId=0',players_filter(y,last))
        if j is not None: keep(rel,what,j,live)
        else: print(f'  ! players: HTTP {st}')
    try: nteams=len(json.loads(gzip.open(os.path.join(OUT,f'{d}/league_mTeam.json.gz')).read()).get('teams') or [])
    except Exception: nteams=-1
    TX={}
    for w in range(0,last+1):
        seen=None                                                   # teams whose roster that week is inside the box scores
        if w:
            rel=f'{d}/week_{w:02d}_boxscore.json.gz'; what=f"Week {w} box scores: every matchup, both lineups, each player's stats and projection"
            if have(rel,y): reuse(rel,what); j=json.loads(gzip.open(os.path.join(OUT,rel)).read())
            else:
                st,j=get(f'{base}?view=mBoxscore&view=mMatchupScore&scoringPeriodId={w}')
                if j is not None: keep(rel,what,j,live)
                else: print(f'  ! week {w} boxscore: HTTP {st}')
            if j is not None: seen=len({(m.get(s) or {}).get('teamId') for m in j.get('schedule') or [] for s in ('home','away') if (m.get(s) or {}).get('rosterForCurrentScoringPeriod')})
        rel=f'{d}/week_{w:02d}_transactions.json.gz'; what=f'Week {w} transactions: adds, drops, waiver claims, trades'
        if have(rel,y): TX[w]=(json.loads(gzip.open(os.path.join(OUT,rel)).read()),False)
        else:
            st,j=get(f'{base}?view=mTransactions2&scoringPeriodId={w}')
            if j is not None: TX[w]=(j,True)
            else: print(f'  ! week {w} transactions: HTTP {st}')
        if seen==nteams: continue                                   # the box scores already hold every team's roster that week
        rel=f'{d}/week_{w:02d}_roster.json.gz'; what=f'Week {w} rosters for every team (a week when not every team had a game)'
        if have(rel,y): reuse(rel,what)
        else:
            st,j=get(f'{base}?view=mRoster&scoringPeriodId={w}')
            if j is not None: keep(rel,what,j,live)
            else: print(f'  ! week {w} roster: HTTP {st}')
    # transactions are written once the whole season is in hand: an offer counts as agreed if any week accepts it
    agreed={t.get('relatedTransactionId') for j,_ in TX.values() for t in j.get('transactions') or [] if t.get('type') in AGREED}
    for w,(j,new) in sorted(TX.items()):
        rel=f'{d}/week_{w:02d}_transactions.json.gz'; what=f'Week {w} transactions: adds, drops, waiver claims, trades'
        allt=j.get('transactions') or []; pub=open_tx(allt,live,agreed)
        if pub!=allt:
            full=f'{d}/week_{w:02d}_transactions_all.json.gz'      # the complete list, private copy only
            if PRIV and (new or not os.path.exists(os.path.join(PRIV,full))): keep(full,'',j,base=PRIV)
            elif not PRIV and not new: sys.exit(f'{rel} still holds trade offers, cancelled claims or votes that are not for publishing. Run again with --private DIR so they are moved there, not lost.')
        if new or pub!=allt: keep(rel,what,dict(j,transactions=pub),live)
        else: reuse(rel,what)
    for t in ACTIVITY+(WORDS if PRIV else []):
        topics=[];off=0
        while True:
            st,j=get(f'{base}/communication/?view=kona_league_communication',topics_filter(t,off))
            if not j or not j.get('topics'): break
            topics+=j['topics'];off+=len(j['topics'])
            if len(j['topics'])<100 or off>20000: break
        if not topics: continue
        if t in WORDS: keep(f'{d}/words_{t}.json.gz','',dict(topics=topics),live,base=PRIV)
        else: keep(f'{d}/activity_{t}.json.gz',f'Activity feed: {t}',dict(topics=topics),live)

def nfl(y):
    for name,url,what in (('season',f'{B}/seasons/{y}','ESPN\'s season record: dates and current scoring period'),
                          ('pro_team_schedules',f'{B}/seasons/{y}?view=proTeamSchedules_wl','NFL teams and their schedules that season: opponents, dates, bye weeks')):
        rel=f'nfl/{y}/{name}.json.gz'
        if have(rel,y): reuse(rel,what); continue
        st,j=get(url)
        if j is not None: keep(rel,what,j)

def corrections(y):
    # ESPN's Stat Corrections page: every stat it changed after the games, with the value it replaced. Not league data
    # (the same for every league), so it sits with the NFL files. One request a week; all of a season goes in one file.
    rel=f'nfl/{y}/stat_corrections.json.gz'; what='Stat corrections for every week: each stat ESPN changed after the games, with the value it replaced'
    if have(rel,y): reuse(rel,what); return
    weeks={}
    for w in range(1,(18 if y>=2021 else 17)+1):
        st,j=get(f'{B}/seasons/{y}/players/?view=mStatCorrections',{'filterStatCorrectionsForScoringPeriodId':{'value':w},'filterStatsForCurrentSeasonScoringPeriodId':{'value':[w]},'filterStatsForSourceIds':{'value':[0]}})
        if st!=200 or not isinstance(j,list): return print(f'  ! {y} week {w} stat corrections: HTTP {st}; nothing written, so no file with holes')
        weeks[str(w)]=j
    keep(rel,what,dict(seasonId=y,weeks=weeks))
    print(f'nfl {y}: {sum(len(v) for v in weeks.values())} stat corrections'); sys.stdout.flush()

if __name__=='__main__':
    t0=time.time()
    # every member the league ever had, before anything is written, so ids in old files get a name
    for lid in ([] if CORR else LEAGUES):
        for y in range(FIRST,LAST+1):
            st,j=get(f'{B}/seasons/{y}/segments/0/leagues/{lid}?view=mTeam'); learn(j or {})
    old={};was=''
    try: oi=json.load(open(os.path.join(OUT,'index.json'))); old=oi.get('files',{}); was=oi.get('saved','')
    except Exception: pass
    for y in range(FIRST,LAST+1):
        if ONLY and y not in ONLY: continue
        if CORR: corrections(y); continue          # the league files, and the time they were saved, stay as they are
        nfl(y); corrections(y)
        for lid in LEAGUES: season(lid,y)
    files={**{k:v for k,v in old.items() if os.path.exists(os.path.join(OUT,k))},**INDEX}
    seasons={}
    for rel,v in files.items():
        a,y=rel.split('/')[:2]; s=seasons.setdefault(f'{a}/{y}',dict(files=0,bytes=0,gz=0)); s['files']+=1;s['bytes']+=v['bytes'];s['gz']+=v['gz']
    json.dump(dict(saved=was if CORR and was else time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),note='Raw ESPN fantasy API responses for the Flamingo Men, gzipped. See README.md.',
                   leagues={'92604':'The Flamingo Men, 2018 on','604928347':'The separate league that hosted the 2023 season'},seasons=dict(sorted(seasons.items())),files=dict(sorted(files.items()))),
              open(os.path.join(OUT,'index.json'),'w'),indent=1,ensure_ascii=False)
    print(f'{len(files)} files, {sum(v["bytes"] for v in files.values())/1e6:.1f} MB of JSON, {sum(v["gz"] for v in files.values())/1e6:.1f} MB gzipped, {time.time()-t0:.0f}s')

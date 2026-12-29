# Builds ../index.html from template.html + ../data/league.json, applying the owner corrections Kyle gave.
import json,os
here=os.path.dirname(os.path.abspath(__file__)); root=os.path.dirname(here)
t=open(os.path.join(here,'template.html')).read()
league=json.load(open(os.path.join(root,'data','league.json')))
# Kyle, 2026-09-29: Charles's 2016 regular season (12-1) is the only 2016 record saved
league['stats']['charles']['seasons'].setdefault('2016',dict(w=12,l=1,pts=None))
# Kyle, 2026-10-29: Duane went 7-6 in 2016, the year he won
league['stats']['duane']['seasons'].setdefault('2016',dict(w=7,l=6,pts=None))
# Kyle, 2026-10-30: his own 2016 ESPN team page shows 6-7, 7th of 8
league['stats']['kyle']['seasons'].setdefault('2016',dict(w=6,l=7,pts=None))
# Kyle, 2026-11-13: estimate the missing 2016 and 2017 records from the saved ones (est=True; rk = regular-season finish).
# Worked out from: every game has a winner (2016: 8 teams x 13 games = 52 wins; 2017: 10 x 12 = 60), the playoff
# brackets (1 v 4, 2 v 3), Kyle first out in 2016, Fluff 9-3 and in the 2017 playoffs with Squirm out (Kyle, 2026-11-23), and the Sacko coming from the losers' bracket (any non-playoff team).
# Each owner gets his most likely win total given those limits (every team equally good going in).
EST={'2016':{'charles':(12,1,1),'duane':(7,6,2),'squirm':(7,6,3),'peanut':(6,7,4),'kyle':(6,7,5),'lucas':(6,7,6),'dilapi':(5,8,7),'fluff':(4,9,8)},   # Kyle 2026-11-13: Fluff and DiLapi were worse than Lucas
     '2017':{'kyle':(10,2,1),'vicente':(9,3,2),'fluff':(9,3,3),'charles':(9,3,4),'squirm':(8,4,5),'lucas':(5,7,6),'rod':(3,9,7),'dilapi':(3,9,8),'peanut':(3,9,9),'keeves':(1,11,10)}}   # Kyle 2026-11-13: Keeves about 1 win, Peanut 3 (he finished below 6th). Kyle 2026-11-23: Fluff made the playoffs, not Squirm; Squirm 8-4 (first out) and Lucas 5-7 are guesses
for y,T in EST.items():
    for o,(w,l,rk) in T.items():
        S=league['stats'].setdefault(o,{'seasons':{},'titles':0,'sackos':0})['seasons']
        if y in S: S[y]['rk']=rk
        else: S[y]=dict(w=w,l=l,pts=None,est=True,rk=rk)

# Team name -> owner, from Kyle (2026-09-28) or by elimination against the stats sheet
TEAM_OWNER={
 'Bittersweet Distract0rs':'kyle',            # Kyle: the 2019 Zeke deal with Skelly was his
 'Sal’s 12 Chickens':'charles',"Sal's 12 Chickens":'charles',"Sal's 34 Chickens":'charles',
 "Sal's Chickens":'charles','Jerry Jewdys':'jordan',  # Jerry Jewdys = Jordan per 2022 ESPN page; Los Stogies = Lucas per 2021 ESPN page
 'Taylor Top Kyle Bottom':'charles','Texas A and M Aggies':'charles',
 'Chicago Titysquashers':'jerry','Chicago Tïttysquashers':'jerry',
 # from Kyle's filled-in clarifications sheet
 'DilapiSTILLaint Makingthe yoffs':'kyle','Pinky Sized Kyle':'peanut','The Yogurtlechefts':'peanut',
 'The Neurotic yogurtlechafts':'peanut','The Squimps':'peanut','busty hips chunky chips':'peanut',
 'Harlem Brown Men':'jordan','Let Dalvin Cook':'jordan','Let Russ Carry My Team':'jordan','Oh My BJ':'fluff',
 'Bishop Sycamore JV':'jordan',"Kelce's Kiddies":'jordan','Galaxy Liberators':'jordan',
 "Drake Maye's Aura":'quincy','FLOOFS RED TAINT':'peanut','RED ZONE':'peanut','THE LAND DOWN UNDER':'peanut','THE SOUTH':'peanut',
}
RENAME={'RodFather Marias lover':'RodFather','THE MGNLRS':'THE MNGLRS','The Virgin Chucks':'The Monglers','busty hips chunky chips':'The Yogurtlechefts','The Neurotic yogurtlechafts':'The Yogurtlechefts','Texas A and M Aggies':"Sal's 12 Chickens",'Sal’s 12 Chickens':"Sal's 12 Chickens",'Taylor Top Kyle Bottom':"Sal's 12 Chickens",'Pinky Sized Kyle':'The Yogurtlechefts'}
STATUS={22:('completed','Veto overturned by league vote')}   # Kyle: vetoed, then overturned by a league vote
# 2016 (ESPN "The LI League") and 2017 trade emails, forwarded by Charles on 2026-09-28
EARLY=[
 ('2016-10-05',('NYC Klugeys','kyle',['Julio Jones|WR','Jordan Reed|TE','Mark Ingram|RB']),('Little Bills','charles',['Calvin Johnson|WR','Marshawn Lynch|RB','Alshon Jeffery|WR'])),
 # Kyle, 2026-10-03: these three are legs of one three-team trade (Kyle, Fluff, Charles); the site groups them (TRI in template.html)
 ('2016-10-24',('NYC Klugeys','kyle',['Jonathan Stewart|RB']),('Team Duffy','fluff',['Tyler Lockett|WR'])),  # ESPN email (Kyle sent 2026-10-30): Fluff gave Lockett, Kyle gave Stewart; both match the 2016 draft
 ('2016-10-24',('Team Duffy','fluff',['Greg Olsen|TE']),('Little Bills','charles',['Coby Fleener|TE'])),
 ('2016-10-24',('NYC Klugeys','kyle',[]),('Little Bills','charles',['Jordan Reed|TE'])),
 ('2016-11-03',('Team Duffy','fluff',['Amari Cooper|WR','Chiefs D/ST|D/ST']),('NYC Klugeys','kyle',['Terrance West|RB','Ravens D/ST|D/ST','Carson Palmer|QB','Stephen Gostkowski|K'])),
 ('2017-08-08',('Heaven Peanus','peanut',['Jameis Winston|QB']),('The Dominican DS','rod',['Andrew Luck|QB'])),
 ('2017-08-08',('The Brooklyn Noses','dilapi',['Justin Tucker|K']),('N Town Dolphins','kyle',['Wil Lutz|K','Mike Gillislee|RB'])),
 ('2017-09-01',('Heaven Peanus','peanut',['Andrew Luck|QB']),('Sensitive Lesbians','charles',['Willie Snead|WR'])),
 # 2026 trades Kyle reported on 2026-09-29 (pick numbers checked against the 2026 board: Dylan drafted 4th, DiLapi 9th)
 ('2026-08-24',('Sultans of Squirm','dylan',['No. 9 overall pick, 2026 draft|Pick']),('New York Noses','dilapi',['No. 4 overall pick, 2026 draft|Pick'])),
 ('2026-09-25',('THE MONGLERS','kyle',['Hunter Henry|TE','Sam Darnold|QB']),('Galaxy Liberators','jordan',['Romeo Doubs|WR'])),
 # Kyle, 2026-09-29: before the 2017 draft Charles traded Peanut a secret for his pick (exact date not saved; dated to draft day)
 ('2017-08-06',('Little Bills','charles',['A secret|Secret']),('Team Peanus','peanut',["Peanut's 2017 draft pick|Pick"])),
 # 2018 trades from ESPN's transaction history (pulled 2026-09-29 with Kyle's cookies; none were in the email archive)
 ('2018-08-18', ('Hempstead Cummings', 'peanut', ['Mike Evans|WR', 'Cam Newton|QB']), ('The Sal Claps On Planes', 'charles', ['Demaryius Thomas|WR', 'Sony Michel|RB', 'Matt Ryan|QB'])),
 ('2018-09-21', ('New York Noses', 'dilapi', ['Kareem Hunt|RB', 'Patrick Mahomes|QB']), ('The Sal Claps On Planes', 'charles', ['James Conner|RB', 'Matt Breida|RB'])),
 ('2018-09-25', ('New York Noses', 'dilapi', ['Quincy Enunwa|WR']), ('Dilapi aint Makingthe yoffs', 'kyle', ['DeSean Jackson|WR'])),
 ('2018-10-05', ('Dilapi aint Makingthe yoffs', 'kyle', ['James White|RB']), ('Hempstead Cummings', 'peanut', ['JuJu Smith-Schuster|WR'])),
 ('2018-10-27', ('Team Quincy', 'quincy', ['Tevin Coleman|RB']), ('Dilapi aint Makingthe yoffs', 'kyle', ['Kenny Golladay|WR', 'Stephen Gostkowski|K'])),
 ('2018-11-02', ('Hempstead Cummings', 'peanut', ['Phillip Lindsay|RB', 'Demaryius Thomas|WR']), ('The Sal Claps On Planes', 'charles', ['O.J. Howard|TE', 'Mark Ingram II|RB'])),
 ('2018-11-09', ('Dilapi aint Makingthe yoffs', 'kyle', ['Todd Gurley II|RB']), ('The Sal Claps On Planes', 'charles', ['Nick Chubb|RB'])),
 ('2018-11-15', ('The Sal Claps On Planes', 'charles', ['Sony Michel|RB', 'Phillip Lindsay|RB']), ('Dilapi aint Makingthe yoffs', 'kyle', [])),
 ('2018-11-22', ('Hempstead Cummings', 'peanut', ['Saquon Barkley|RB']), ('The Sal Claps On Planes', 'charles', ['Todd Gurley II|RB'])),
 # always append new trades here: site text refers to trades by id, so ids must not shift
 # 2026 trades from ESPN's transaction log (pulled 2026-10-17); optional 4th/5th items are status and flag
 ('2026-09-25',('THE MONGLERS','kyle',['Trey McBride|TE','Garrett Wilson|WR','Christian Watson|WR','Omarion Hampton|RB','Jonathan Taylor|RB']),("Sal's 4 Chickens",'charles',['Kenyon Sadiq|TE']),'vetoed'),
 ('2026-10-01',('THE MONGLERS','kyle',['Ravens D/ST|D/ST']),("Sal's 4 Chickens",'charles',['Jadarian Price|RB','Packers D/ST|D/ST'])),
 ('2026-10-13',('THE MONGLERS','kyle',['Omarion Hampton|RB','Jacory Croskey-Merritt|RB']),("Quincy Jonesin' for a TD",'quincy',['Josh Downs|WR','Bhayshul Tuten|RB']),'completed','Four veto votes; it went through'),
('2026-10-20',('THE MONGLERS','kyle',['Jordan Love|QB']),('Chicago Tiddysquashers','jerry',['Khalil Shakir|WR'])),
('2026-10-20',('Galaxy Liberators','jordan',['DJ Moore|WR']),('Chicago Tiddysquashers','jerry',['Jordan Love|QB','Jameson Williams|WR'])),
('2026-10-22',('THE MONGLERS','kyle',['Tyjae Spears|RB','Garrett Wilson|WR']),("Vick's Vet Clinic",'ghost',['Aaron Jones Sr.|RB','Jalen Coker|WR'])),
('2026-10-27',('Galaxy Liberators','jordan',['Amon-Ra St. Brown|WR']),('New York Noses','dilapi',['Ashton Jeanty|RB','Omar Cooper Jr.|WR','Bucky Irving|RB'])),
# 2026-11-07 refresh: ESPN shows only the accept and uphold; players inferred from roster changes since week 8
('2026-11-06',('#dicksoutfor Dolan','squirm',['Rico Dowdle|RB']),("Sal's 4 Chickens",'charles',['Dylan Sampson|RB'])),
# 2026-11-24 refresh: from ESPN's transaction log (both upheld)
('2026-11-15',('THE MONGLERS','kyle',['Josh Downs|WR','Jadarian Price|RB','Jonathan Taylor|RB']),('Sultans of Squirm','dylan',['Javonte Williams|RB'])),
('2026-11-17',('THE MONGLERS','kyle',['Makai Lemon|WR','Aaron Jones Sr.|RB']),("Vick's Vet Clinic",'ghost',['DK Metcalf|WR'])),
# 2026-12-08 refresh: ESPN shows only the accept and uphold (Dec 6); players from both rosters' TRADE acquisitions
('2026-12-06',('SQUIRMYS SLUTZS','fluff',['Rhamondre Stevenson|RB']),('New York Noses','dilapi',['T.J. Hockenson|TE'])),
]
EFLAG={}
for e in EARLY:
    d,(ta,oa,ga),(tb,ob,gb)=e[:3]
    league['trades'].append(dict(id=len(league['trades']),d=d,s=int(d[:4]),st=e[3] if len(e)>3 else 'completed',a=dict(team=ta,o=oa,gave=ga),b=dict(team=tb,o=ob,gave=gb)))
    if len(e)>4: EFLAG[league['trades'][-1]['id']]=e[4]
flags=dict(EFLAG)
for tr in league['trades']:
    for s in (tr['a'],tr['b']):
        if s['team'] in TEAM_OWNER: s['o']=TEAM_OWNER[s['team']]
        s['team']=RENAME.get(s['team'],s['team'])
    if tr['id'] in STATUS:
        tr['st'],flags[tr['id']]=STATUS[tr['id']]

# 2026 in progress: standings screenshot after week 2 (owner names from the ESPN season stats table)
S2026={'jordan':(2,0,285.9,'Galaxy Liberators',4),'lucas':(2,0,269.64,'Student Ath-o-letes',3),'dylan':(2,0,243.76,'Sultans of Squirm',1),
 'kyle':(1,1,290.48,'THE MONGLERS',12),'dilapi':(1,1,258.46,'New York Noses',6),'charles':(1,1,234.04,"Sal's 4 Chickens",7),
 'jerry':(1,1,232.38,'Chicago Tiddysquashers',12),'rod':(1,1,210.0,'2girls 1Kupp',5),'fluff':(1,1,187.76,'SQUIRMYS SLUTZS',7),
 'squirm':(0,2,223.08,'#dicksoutfor Dolan',3),'ghost':(0,2,175.86,"Vick's Vet Clinic",2),'quincy':(0,2,136.04,"Quincy Jonesin' for a TD",8)}
# newer: rebuild the 2026 table from ESPN's weekly results (data/weeks/2026.json, completed weeks only)
wf=os.path.join(root,'data','weeks','2026.json')
if os.path.exists(wf):
    W=json.load(open(wf));cur=W.get('cur') or 99;mv=json.load(open(os.path.join(root,'data','moves.json')))
    new={}
    for wk,gs in W['weeks'].items():
        if int(wk)>=cur: continue
        for g in gs:
            if g.get('tier') or not g.get('b'): continue   # regular season only, so playoff weeks never reach the standings
            for me,op in ((g['a'],g['b']),(g['b'],g['a'])):
                o,tn=W['teams'][str(me['t'])];r=new.setdefault(o,[0,0,0.0,tn,0])
                r[0 if me['p']>op['p'] else 1]+=1;r[2]=round(r[2]+me['p'],2)
    for m in mv['moves']:
        if m['y']==2026 and m['o'] in new: new[m['o']][4]+=1
    if new: S2026={o:tuple(v) for o,v in new.items()}
live={}
for o,(w,l,pts,team,moves) in S2026.items():
    league['stats'].setdefault(o,{'seasons':{},'titles':0,'sackos':0})['seasons']['2026']=dict(w=w,l=l,pts=pts,live=True)
    live[o]=dict(team=team,moves=moves)
imgs={os.path.splitext(f)[0]:'img/'+f for f in os.listdir(os.path.join(root,'img')) if os.path.isfile(os.path.join(root,'img',f)) and not f.startswith(('draft-','roster-','awards-'))}
# transparent cutouts for the Champions and Sackos cards
cuts={os.path.splitext(f)[0]:'img/cut/'+f for f in os.listdir(os.path.join(root,'img','cut'))}
# points against (Kyle 2026-12-21): what each owner's opponents scored in the regular season, completed weeks only. ESPN's weekly games start in 2018.
for y in range(2018,2027):
    W=json.load(open(os.path.join(root,'data','weeks',f'{y}.json')));pa={}
    for wk,gs in W['weeks'].items():
        if W.get('cur') and int(wk)>=W['cur']: continue
        for g in gs:
            if g.get('tier') or not g.get('b'): continue
            for me,opp in (('a','b'),('b','a')):
                o=W['teams'][str(g[me]['t'])][0];pa[o]=pa.get(o,0)+g[opp]['p']
    for o,v in pa.items():
        r=league['stats'].get(o,{}).get('seasons',{}).get(str(y))
        if r: r['pa']=round(v,2)
t=t.replace('/*DATA*/',json.dumps(league,ensure_ascii=False,separators=(',',':'))).replace('/*IMGS*/',json.dumps(imgs)).replace('/*FLAGS*/',json.dumps(flags)).replace('/*LIVE*/',json.dumps(live)).replace('/*CUTS*/',json.dumps(cuts)).replace('/*DRAFTS*/',open(os.path.join(root,'data','drafts.json')).read())
# ESPN waiver/roster history and the rebuilt seasons, from src/moves.py
t=t.replace('/*MOVES*/',open(os.path.join(root,'data','moves.json')).read())
t=t.replace('/*PLAYOFFS*/',open(os.path.join(root,'data','playoffs.json')).read())
# every team's logo by season, from src/logos.py
t=t.replace('/*LOGOS*/',open(os.path.join(root,'data','logos.json')).read() if os.path.exists(os.path.join(root,'data','logos.json')) else '{}')
# a photo for every player (sprite sheet slots and each name's slot), from src/headshots.py
t=t.replace('/*HEADS*/',open(os.path.join(root,'data','heads.json')).read() if os.path.exists(os.path.join(root,'data','heads.json')) else '{}')
t=t.replace('/*RECORDS*/',open(os.path.join(root,'data','records.json')).read())
t=t.replace('/*RANKINGS*/',open(os.path.join(root,'data','rankings.json')).read() if os.path.exists(os.path.join(root,'data','rankings.json')) else '{}')
t=t.replace('/*STORIES*/',open(os.path.join(root,'data','stories.json')).read() if os.path.exists(os.path.join(root,'data','stories.json')) else '{}')
# biggest rival per owner and the head-to-head bouts behind the boxing story, from src/rivals.py
t=t.replace('/*RIVALS*/',open(os.path.join(root,'data','rivals.json')).read() if os.path.exists(os.path.join(root,'data','rivals.json')) else '{}')
# every finished game of the Mianite Bowl (Rod vs Quincy) and the Fordham Bowl (Dylan vs Lucas), Kyle 2026-12-24, and the Sonning Bowl (Rod vs DiLapi), 2026-12-29:
#  [year, week, kind, first owner's points, second owner's points]; a two-week round is one game on the two-week total, like src/rivals.py
def bowlg():
    import glob
    PO=json.load(open(os.path.join(root,'data','playoffs.json')));out={}
    for k,(a,b) in {'mianite':('rod','quincy'),'fordham':('dylan','lucas'),'sonning':('rod','dilapi')}.items():
        G={}
        for f in sorted(glob.glob(os.path.join(root,'data','weeks','*.json'))):
            y=int(os.path.basename(f)[:4]);d=json.load(open(f));T=d['teams'];cur=d.get('cur');rds=PO.get(str(y),{}).get('rounds',[])
            for w,gs in d['weeks'].items():
                if cur and int(w)>=cur:continue
                for g in gs:
                    if not g['a'] or not g['b'] or g['a']['p'] is None or g['b']['p'] is None:continue
                    p={T[str(g[s]['t'])][0]:g[s]['p'] for s in 'ab'}
                    if set(p)!={a,b}:continue
                    fin=bool(rds) and any({m['a'].get('o'),m['b'].get('o')}=={a,b} for m in rds[-1])
                    kind='reg' if g['tier']=='' else ('final' if fin else 'po') if g['tier']=='Playoffs' else 'third' if {a,b}<={m[s].get('o') for rd in rds for m in rd for s in 'ab'} else 'sacko'
                    r=G.setdefault((y,g['mp']),[y,int(w),kind,0,0]);r[3]=round(r[3]+p[a],2);r[4]=round(r[4]+p[b],2)
        out[k]=sorted(G.values())
    return out
t=t.replace('/*BOWLG*/',json.dumps(bowlg(),separators=(',',':')))
# each season's divisions (full / by-division standings toggle), from src/divisions.py
t=t.replace('/*DROPS*/',open(os.path.join(root,'data','drops.json')).read() if os.path.exists(os.path.join(root,'data','drops.json')) else '[]')
t=t.replace('/*SACKOBR*/',open(os.path.join(root,'data','sacko.json')).read() if os.path.exists(os.path.join(root,'data','sacko.json')) else '{}')
t=t.replace('/*DIVISIONS*/',open(os.path.join(root,'data','divisions.json')).read() if os.path.exists(os.path.join(root,'data','divisions.json')) else '{}')
# week-by-week facts behind the Game of Thrones title stories and the Sacko walks of shame, from src/thrones.py
t=t.replace('/*THRONES*/',open(os.path.join(root,'data','thrones.json')).read() if os.path.exists(os.path.join(root,'data','thrones.json')) else '{}')
# The players each owner kept coming back to (Kyle 2026-12-20), for the Teams tab's players pop-up: most weeks on the roster (a 2016 or 2017
#  season, which has no weekly rosters, counts as 13 weeks),
#  acquired more than once in trades and pickups, and the numbers behind each favorite player listed in OWNERS. Kickers and defenses are left out.
#  Each row is [espn id, name, seasons on the roster, weeks on it, starts, trades in, pickups, draft years, years acquired].
def ptop():
    import collections,unicodedata,re
    f=os.path.join(root,'data','players.json')
    if not os.path.exists(f):return {}
    PJ=json.load(open(f));P=PJ['p'];NM=PJ.get('names',{})
    def pnorm(n):  # the page's pnorm
        s=re.sub(r'[^\x00-\x7f]','',unicodedata.normalize('NFKD',str(n or ''))).lower()
        s=re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?','',s);s=re.sub(r'[^a-z ]','',s);return re.sub(r'\s+',' ',s).strip()
    st=collections.defaultdict(dict)
    def rec(o,pid):
        if pid not in st[o]:st[o][pid]={'s':set(),'w':0,'g':0,'ro':0,'t':0,'a':0,'d':[],'ay':set(),'pk':9999}
        return st[o][pid]
    for pid,p in P.items():
        if p.get('pos') in ('K','D/ST'):continue
        for y,Y in p['y'].items():
            for o,g in (Y.get('own') or {}).values():
                r=rec(o,pid);r['s'].add(int(y));r['w']+=1;r['g']+=g or 0
            for o in Y.get('roster') or []:r=rec(o,pid);r['s'].add(int(y));r['ro']+=1
        for m in p['mv']:
            if m['k']=='trade' and m.get('st')=='completed':r=rec(m['to'],pid);r['t']+=1;r['ay'].add(m['y'])
            elif m['k']=='add':r=rec(m['o'],pid);r['a']+=1;r['ay'].add(m['y'])
            elif m['k']=='draft':r=rec(m['o'],pid);r['d'].append(m['y']);r['pk']=min(r['pk'],m.get('pick') or 9999)
    row=lambda pid,r:[int(pid),P[pid]['n'],sorted(r['s']),r['w'],r['g'],r['t'],r['a'],sorted(r['d']),sorted(r['ay'])]
    favs={m.group(1):re.findall(r'"([^"]*)"',m.group(2)) for m in re.finditer(r'\n\s*(\w+):\{name:"[^"\n]*"[^\n]*?\bfavs:\[([^\]]*)\]',t)}
    out={}
    for o,R in st.items():
        ros=sorted((x for x in R.items() if x[1]['s']),key=lambda x:(-(x[1]['w']+13*x[1]['ro']),-x[1]['g'],x[1]['pk'],P[x[0]]['n']))[:8]
        acq=sorted((x for x in R.items() if x[1]['t']+x[1]['a']>1),key=lambda x:(-(x[1]['t']+x[1]['a']),-x[1]['t'],P[x[0]]['n']))[:8]
        fv=[]
        for n in favs.get(o,[]):
            pid=str(NM.get(pnorm(n),''))
            fv.append(row(pid,R[pid]) if pid in R else [None,n,[],0,0,0,0,[],[]])
        out[o]={'r':[row(*x) for x in ros],'a':[row(*x) for x in acq],'f':fv}
    return out
t=t.replace('/*PTOP*/',json.dumps(ptop(),ensure_ascii=False,separators=(',',':')))
open(os.path.join(root,'index.html'),'w').write(t)
print('ok',len(t))

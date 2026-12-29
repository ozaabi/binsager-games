"""A league wraps existing room state machines rather than changing their scoring."""
from fractions import Fraction
import quiz, falcon, difficulty, rare
MODES=('auto','undercover','bara','closest','compose','falcon','rare')
MINIMUM={'auto':2,'undercover':3,'bara':3,'closest':2,'compose':3,'falcon':2,'rare':rare.MINIMUM}
MAXIMUM={'auto':100,'undercover':100,'bara':100,**quiz.MAXIMUM,'falcon':falcon.MAXIMUM,'rare':rare.MAXIMUM}
def validate(d):
    modes=d.get('games')
    assert isinstance(modes,list) and 2<=len(modes)<=7 and all(m in MODES for m in modes) and len(set(modes))==len(modes),'اختر لعبتين إلى سبع ألعاب مختلفة'
    assert d.get('categoryPolicy','fixed') in ('fixed','players'),'طريقة اختيار الفئة غير صالحة'
    assert d.get('difficulty',difficulty.DEFAULT) in difficulty.LEVELS,'مستوى الصعوبة غير صالح'
    if 'falcon' in modes:assert int(d.get('rounds',10))<=len(falcon.BANK),'عدد الجولات يتجاوز بنك الصور'
    if 'rare' in modes:assert int(d.get('rounds',10))<=len([q for q in rare.BANK if q['category']!='ذكاء وحساب' or d.get('categoryPolicy')=='players']),'عدد الجولات يتجاوز بنك الجواب النادر'
    return {'games':modes[:],'index':0,'results':{},'totals':{},'roster':None,'withdrawn':set(),
            'rounds':max(1,min(100,int(d.get('rounds',10)))), 'seconds':max(10,min(60,int(d.get('seconds',30)))),
            'difficulty':d.get('difficulty',difficulty.DEFAULT),'policy':d.get('categoryPolicy','fixed')}

def configure(r):
    l=r['league'];mode=l['games'][l['index']]
    # Reset only per-game data, preserving identity and insertion order.
    keep={k:r[k] for k in ('host','hostName','players','league')};keep['matchKeys']=r.get('matchKeys',set());r.clear();r.update(keep)
    r.update(mode=mode,phase='lobby',round=0,deadline=0,seconds=l['seconds'],maxRounds=l['rounds'],
             void=False,answers={},leaderAnswer='',oddCounts={},penalties=[])
    difficulty.setup(r,l['difficulty'])
    for k,p in r['players'].items():
        p.clear();p.update(id=k,name=l['names'][k],alive=k not in l['withdrawn'],out=0,score=0)
    opts={'seconds':rare.DAILY_SECONDS if mode=='rare' else 30 if mode=='closest' else 45,'categoryPolicy':l['policy']}
    if mode in quiz.MODES:quiz.setup(r,opts)
    elif mode=='falcon':falcon.setup(r,opts)
    elif mode=='rare':rare.setup(r,opts)
    l['roster']=None

def roster(r):
    l=r['league']
    return l['roster'] if l['roster'] is not None else [k for k,p in r['players'].items() if p['alive'] and k not in l['withdrawn']]

def freeze_roster(r):
    l=r['league']
    if l['roster'] is None:l['roster']=roster(r)[:]

def can_skip(r):
    l=r['league']
    if r['phase'] not in ('lobby','result','category') or (l['index']==0 and l['roster'] is None):return False
    return sum(k not in l['withdrawn'] for k in roster(r))<MINIMUM[r['mode']]

def skip_game(r):
    l=r['league'];assert can_skip(r),'لا يمكن إلغاء لعبة قابلة للاستمرار'
    l['results'][l['index']]={k:Fraction(0) for k in roster(r)}
    l.setdefault('skipped',[]).append(l['index'])
    if l['index']+1<len(l['games']):
        l['index']+=1;configure(r)

def stage_scores(r):
    l=r['league'];ids=roster(r);n=len(ids)
    if not n:return {}
    def merit(k):
        p=r['players'][k]
        if k in l['withdrawn']:return (-1,0,0)
        if r['mode']=='auto':return (int(p['alive']),p.get('out',0),0)
        if r['mode']=='falcon':return (1,*falcon.merit(r,k))
        return (1,p['score'],0)
    ranked=sorted(ids,key=merit,reverse=True)
    out={};i=0
    while i<n:
        j=i+1
        while j<n and merit(ranked[j])==merit(ranked[i]):j+=1
        # N=10 → 100,90,…,10. Share mean of all occupied ranks.
        v=Fraction(100*(2*n-i-j+1),2*n)
        for k in ranked[i:j]:out[k]=0 if k in l['withdrawn'] else v
        i=j
    return out

def commit_stage(r):
    l=r['league'];i=l['index'];assert r['phase']=='finished','لم تنته اللعبة'
    if i in l['results']:return
    scores=stage_scores(r);l['results'][i]=scores
    for k,v in scores.items():l['totals'][k]=l['totals'].get(k,0)+v

def next_game(r):
    l=r['league'];assert r['phase']=='finished','لم تنته اللعبة'
    assert l['index'] not in l['results'],'تم اعتماد النتيجة'
    commit_stage(r)
    if l['index']+1<len(l['games']):
        l['index']+=1;configure(r)

def view(r):
    l=r['league'];i=l['index'];complete=i in l['results'] and i==len(l['games'])-1
    preview=stage_scores(r) if r['phase']=='finished' and i not in l['results'] else {}
    totals={k:l['totals'].get(k,0)+preview.get(k,0) for k in r['players']}
    ids=list(r['players']);eligible=[k for k in ids if k not in l['withdrawn']]
    order=sorted(ids,key=lambda k:(k not in l['withdrawn'],totals[k]),reverse=True)
    rows=[dict(id=str(ids.index(k)),name=r['players'][k]['name'],points=quiz.score(totals[k]),
               stage=quiz.score(preview.get(k,l['results'].get(i,{}).get(k,0))),
               withdrawn=k in l['withdrawn'],rank=1+sum(totals[j]>totals[k] for j in eligible) if k in eligible else None) for k in order]
    return dict(games=l['games'],index=i,complete=complete,pending=bool(preview),maxPoints=100*len(l['games']),canSkip=can_skip(r),skipped=l.get('skipped',[]),
                rows=rows,winners=[x['name'] for x in rows if x['rank']==1] if complete else [])

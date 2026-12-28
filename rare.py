"""Original rarity quiz: fixed editorial rarity, secret submissions, and a shared daily schedule."""
from collections import Counter
from datetime import datetime, timezone, timedelta, date
import hashlib, random, time, re
import inventory
import difficulty, falcon, quiz
from storage import reserve, scoped_candidates
from rare_bank import BANK
MODE='rare'
MINIMUM=2
MAXIMUM=30
DAILY_ROUNDS=5
DAILY_SECONDS=30
MAX_POINTS=80
TIERS=(('متداول',10),('مميز',25),('نادر',50),('استثنائي',MAX_POINTS))
CATEGORIES=list(dict.fromkeys(q['category'] for q in BANK))
def normalize(value):
    # Keep spaces and distinguish genuinely different letters/words. Only
    # orthography + Arabic digit variants, not edit distance or global synonyms.
    return falcon.normalize(value)
def mapping(q):
    out={}
    for i,a in enumerate(q['answers']):
        for form in [a['name'],*a['aliases']]:
            n=normalize(form)
            old=out.setdefault(n,i)
            assert old==i, 'تضارب مرادفات في بنك الجواب النادر'
    # Optional Arabic definite article on the first word, only if uniquely
    # resolvable inside this question. Explicit entries always take priority.
    if q['category'] in ('لغة وثقافة','إسلاميات','ذكاء وحساب'):return out
    variants={}
    for form,i in out.items():
        first,*rest=form.split()
        if first.startswith('ال') and len(first)>4:
            other=' '.join([first[2:],*rest])
        elif len(first)>2 and first.isalpha() and not first.startswith('ال'):
            other=' '.join(['ال'+first,*rest])
        else:continue
        variants.setdefault(other,set()).add(i)
    for form,indices in variants.items():
        if form not in out and len(indices)==1:out[form]=next(iter(indices))
    return out
for _q in BANK:mapping(_q)
def bucket(q,text):
    return mapping(q).get(normalize(text))
def rarity(q,index):
    """Editorial rank, not measured answers or a statistical survey.

    The existing bank orders answers from likely familiar to less familiar.
    Its rank selects one of four tiers. A normalized quadratic weight shows
    a synthetic share of valid answers, explicitly marked estimated in UI.
    """
    n=len(q['answers'])
    tier,points=TIERS[3 if index==n-1 else min(3,4*index//n)]
    weights=sum(k*k for k in range(1,n+1))
    return dict(tier=tier,points=points,estimatedShare=round(100*(n-index)**2/weights,1))
def catalog(q):
    return [dict(name=a['name'],**rarity(q,i)) for i,a in enumerate(q['answers'])]
def today():
    return datetime.now(timezone(timedelta(hours=4))).date().isoformat()
_DAILY_CACHE={}
def daily_questions(day):
    """Deterministic UAE-date schedule, diverse topics and no repeats in 7 days.
    Mix two easy, two medium and one hard question; final is hard.
    """
    epoch=date(2026,1,1);target=date.fromisoformat(day)
    assert target>=epoch,'تاريخ التحدي غير صالح'
    pool=[q for q in BANK if q['category']!='ذكاء وحساب']
    day_index=(target-epoch).days
    for d in range(day_index+1):
        if d in _DAILY_CACHE:continue
        used={q.get('topic',q['id']) for j in range(max(0,d-6),d) for q in _DAILY_CACHE[j]}
        cats=set();rows=[]
        for level in ('easy','medium','easy','medium','hard'):
            options=[q for q in pool if q['difficulty']==level and q.get('topic',q['id']) not in used and q['category'] not in cats]
            if not options:options=[q for q in pool if q['difficulty']==level and q.get('topic',q['id']) not in used]
            if not options:raise ValueError('مخزون التحدي اليومي غير كافٍ')
            q=min(options,key=lambda q:hashlib.sha256(f'binsager-daily-v2:{d}:{q["id"]}'.encode()).digest())
            rows.append(q);used.add(q.get('topic',q['id']));cats.add(q['category'])
        _DAILY_CACHE[d]=rows
    return _DAILY_CACHE[day_index][:]
def minimum(r):
    return 1 if r.get('solo') else MINIMUM
def valid(q,value):
    return (isinstance(value,str) and 1<=len(value.strip())<=80
            and len(value.strip().split())<=8
            and (falcon.arabic_answer(value.strip()) or
                 (q['category']=='ذكاء وحساب' and bool(re.fullmatch(r'[0-9٠-٩۰-۹]+',value.strip())))))
def setup(r,d):
    cats=d.get('categories',[])
    assert isinstance(cats,list) and all(c in CATEGORIES for c in cats),'تصنيف غير صالح'
    policy=d.get('categoryPolicy','fixed');assert policy in ('fixed','players'),'طريقة اختيار الفئة غير صالحة'
    seconds=int(d.get('seconds',30));assert seconds in (15,30,45,60,90),'مدة غير صالحة'
    available=[q for q in BANK if q['category'] in (cats or (CATEGORIES if policy=='players' else [x for x in CATEGORIES if x!='ذكاء وحساب']))]
    assert 1<=r['maxRounds']<=len(BANK),'عدد الجولات أكبر من بنك الأسئلة'
    assert available,'اختر فئة صحيحة'
    r.update(seconds=seconds,categories=list(dict.fromkeys(q['category'] for q in available)),
             categoryPolicy=policy,categoryUsed=set(),categoryRotation=None,categoryChooser=None,
             paused=False,remaining=0,seen=set(),roundIds=[],answers={},points={},resultRows=[],rareHistory=[])
    for p in r['players'].values():p['score']=0
def eligible(r):
    return [k for k,p in r['players'].items() if p['alive'] and not p.get('leagueWaiting')]
def keys(q):
    return ['rare:'+q['id'],'prompt:'+q['text'].strip(),'rare-topic:'+q.get('topic',q['id'])]
def pool(r):
    return [q for q in BANK if q['id'] not in r['seen'] and (q['category']!='ذكاء وحساب' or 'ذكاء وحساب' in r['categories'])]
def category_options(r):
    return r.get('availableCategories',[])
def pick(r,category=None):
    if r.get('dailyDate'):
        q=daily_questions(r['dailyDate'])[r['round']]
        r['seen'].add(q['id']);return q
    q=inventory.choose(r,pool(r),keys,r['categories'],category)
    r['seen'].add(q['id']);r['lastCategory']=q['category'];return q
def start(r,category=None):
    assert r['phase'] in ('lobby','result','category') and r['round']<r['maxRounds'],'لا يمكن بدء الجولة'
    ids=eligible(r);assert len(ids)>=minimum(r),'تحتاج لاعبين على الأقل'
    q=pick(r,category)
    for k in ids:r['players'][k]['waiting']=False
    r.update(phase='play',round=r['round']+1,question=q,deadline=time.time()+r['seconds'],
             paused=False,remaining=0,roundIds=ids,answers={},points={},resultRows=[])
def advance(r):
    if r['phase']!='play' or r['paused'] or time.time()<r['deadline']:return
    q=r['question'];ids=r['roundIds'];answers=r['answers'];m=mapping(q)
    groups={k:m.get(normalize(answers[k])) for k in ids if k in answers}
    correct_counts=Counter(v for v in groups.values() if v is not None)
    wrong_counts=Counter(normalize(answers[k]) for k,v in groups.items() if v is None)
    rows=[]
    for k in ids:
        a=answers.get(k);g=groups.get(k)
        n=correct_counts[g] if g is not None else wrong_counts[normalize(a)] if a is not None else 0
        stats=rarity(q,g) if g is not None else dict(tier=None,points=0,estimatedShare=None)
        p=stats['points']
        r['points'][k]=p;r['players'][k]['score']+=p
        rows.append(dict(key=k,answer=a,canonical=q['answers'][g]['name'] if g is not None else None,
                         correct=g is not None,repeat=n,**stats))
    # Equal scores retain roster order, NOT arrival order. Exact tie stays shared.
    r['resultRows']=sorted(rows,key=lambda x:(not x['correct'],-x['points'],x['answer'] is None))
    if r.get('solo'):
        own=next(row for row in rows if row['key']==r['host'])
        r['rareHistory'].append(dict(question=q['text'],round=r['round'],**{k:v for k,v in own.items() if k!='key'}))
    r.update(phase='finished' if r['round']>=r['maxRounds'] else 'result',paused=False,remaining=0,deadline=0)
def action(r,t,a,d):
    advance(r);host=t==r['host'];phase=r['phase']
    if a=='state':return
    if a=='next':
        assert host and phase in ('lobby','result') and r['round']<r['maxRounds'],'للقائد فقط'
        ids=eligible(r);assert len(ids)>=minimum(r),'تحتاج لاعبين على الأقل'
        if r['categoryPolicy']=='players':
            inventory.offer(r,pool(r),keys,r['categories'])
            if r['categoryRotation'] is None:r['categoryRotation']='host' if r['maxRounds']<len(ids) or r.get('solo') else 'players'
            unused=[k for k in ids if k not in r['categoryUsed']]
            r.update(phase='category',categoryChooser=r['host'] if r['categoryRotation']=='host' else random.choice(unused or ids))
        else:start(r)
    elif a=='chooseCategory':
        assert phase=='category' and (host or t==r['categoryChooser']),'ليس دورك'
        cat=d.get('category');assert cat in category_options(r),'الفئة غير متاحة'
        chooser=r['categoryChooser'];start(r,cat);r['categoryUsed'].add(chooser);r['categoryChooser']=None
    elif a in ('pause','resume'):
        assert host and phase=='play' and not r.get('dailyDate'),'الإيقاف غير متاح في التحدي اليومي'
        if a=='pause':
            assert not r['paused'],'المؤقت متوقف';r['remaining']=max(0,r['deadline']-time.time());r['paused']=True
        else:
            assert r['paused'],'المؤقت يعمل';r['deadline']=time.time()+r['remaining'];r['paused']=False;r['remaining']=0
    elif a=='answer':
        assert phase=='play' and not r['paused'] and t in r['roundIds'] and t not in r['answers'],'لا يمكن الإرسال مرة أخرى أو بعد الوقت'
        value=d.get('answer','');assert valid(r['question'],value),'اكتب إجابة عربية واحدة قصيرة (الأرقام فقط في الحساب)'
        assert time.time()<r['deadline'],'انتهى الوقت'
        r['answers'][t]=value.strip()
    elif a=='kick':
        assert host and phase in ('lobby','result'),'الاستبعاد بين الجولات فقط'
        k=quiz.player_at(r,d);assert k!=t and r['players'][k]['alive'],'لا يمكن استبعاد اللاعب'
        r['players'][k].update(alive=False,reason='استبعاد بقرار القائد')
    else:raise ValueError('طلب غير معروف')
def result_rows(r,public=False):
    assert r['phase'] in ('result','finished')
    pid={k:str(i) for i,k in enumerate(r['players'])}
    return [dict({k:v for k,v in row.items() if k!='key'},
                 name=r['players'][row['key']]['name'],**({} if public else {'id':pid[row['key']]}))
            for row in r['resultRows']]
def view(r,t):
    advance(r);phase=r['phase'];keys=list(r['players']);pid={k:str(i) for i,k in enumerate(keys)}
    order=sorted([k for k in keys if r['players'][k]['alive'] and not r['players'][k].get('waiting')],
                 key=lambda k:r['players'][k]['score'],reverse=True)
    ranking=[dict(id=pid[k],rank=1+sum(r['players'][j]['score']>r['players'][k]['score'] for j in order),score=quiz.score(r['players'][k]['score'])) for k in order]
    v={k:r[k] for k in ('phase','mode','round','maxRounds','deadline','seconds','paused','remaining','categories','categoryPolicy')}
    v.update(players=[dict(p,score=quiz.score(p['score'])) for p in r['players'].values()],host=t==r['host'],me=t,
             serverNow=time.time(),minimum=minimum(r),scoreCap=MAX_POINTS*r['maxRounds'],dailyDate=r.get('dailyDate'),eligible=t in r['roundIds'],submitted=t in r['answers'],
             count=len(r['answers']),total=len(r['roundIds']),ranking=ranking)
    if phase=='category':v.update(categoryChooser=pid.get(r['categoryChooser']),categoryOptions=category_options(r))
    if phase in ('play','result','finished'):
        q=r['question'];v.update(question=q['text'],category=q['category'],difficulty=q['difficulty'])
        if phase in ('result','finished'):
            v.update(roundRows=result_rows(r),accepted=[a['name'] for a in q['answers']],answerCatalog=catalog(q),source=q['source'],
                     winners=[x['id'] for x in ranking if x['rank']==1] if phase=='finished' else [])
    if phase=='finished' and r.get('solo'):v['rareHistory']=r['rareHistory']
    return v

"""The rare answer: exact semantic buckets, secret submissions, fair rational scoring."""
from collections import Counter
from fractions import Fraction
import random, time, re
import difficulty, falcon, quiz
from storage import reserve, scoped_candidates
from rare_bank import BANK
MODE='rare'
MINIMUM=2
MAXIMUM=30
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
    return out
for _q in BANK:mapping(_q)
def bucket(q,text):
    return mapping(q).get(normalize(text))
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
    assert 1<=r['maxRounds']<=len(available),'عدد الجولات أكبر من أسئلة الفئات المختارة'
    assert any(q['difficulty']=='hard' for q in available),'اختر فئة فيها سؤال صعب للجولة الأخيرة'
    r.update(seconds=seconds,categories=list(dict.fromkeys(q['category'] for q in available)),
             categoryPolicy=policy,categoryUsed=set(),categoryRotation=None,categoryChooser=None,
             paused=False,remaining=0,seen=set(),roundIds=[],answers={},points={},resultRows=[])
    for p in r['players'].values():p['score']=Fraction(0)
def eligible(r):
    return [k for k,p in r['players'].items() if p['alive'] and not p.get('leagueWaiting')]
def pool(r):
    qs=[q for q in BANK if q['id'] not in r['seen'] and q['category'] in r['categories']]
    if difficulty.final_round(r):return [q for q in qs if q['difficulty']=='hard']
    if sum(q['difficulty']=='hard' for q in qs)==1:return [q for q in qs if q['difficulty']!='hard']
    return qs
def category_options(r):
    possible={q['category'] for q in pool(r)}
    return [x for x in r['categories'] if x in possible]
def pick(r,category=None):
    qs=[q for q in pool(r) if category is None or q['category']==category]
    assert qs,'انتهت أسئلة التصنيف المختار'
    random.shuffle(qs);qs=difficulty.prioritize(r,qs)
    i=reserve(scoped_candidates(r,[dict(id=i,keys=['rare:'+q['id'],'prompt:'+q['text'].strip()]) for i,q in enumerate(qs)]))
    q=difficulty.selected(r,qs[i]);r['seen'].add(q['id']);return q
def start(r,category=None):
    assert r['phase'] in ('lobby','result','category') and r['round']<r['maxRounds'],'لا يمكن بدء الجولة'
    ids=eligible(r);assert len(ids)>=MINIMUM,'تحتاج لاعبين على الأقل'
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
        p=Fraction(12,n) if g is not None else Fraction(0)
        r['points'][k]=p;r['players'][k]['score']+=p
        rows.append(dict(key=k,answer=a,canonical=q['answers'][g]['name'] if g is not None else None,
                         correct=g is not None,repeat=n,points=quiz.score(p)))
    # Equal scores retain roster order, NOT arrival order. Exact tie stays shared.
    r['resultRows']=sorted(rows,key=lambda x:(not x['correct'],x['repeat'] if x['correct'] else 0,x['answer'] is None))
    r.update(phase='finished' if r['round']>=r['maxRounds'] else 'result',paused=False,remaining=0,deadline=0)
def action(r,t,a,d):
    advance(r);host=t==r['host'];phase=r['phase']
    if a=='state':return
    if a=='next':
        assert host and phase in ('lobby','result') and r['round']<r['maxRounds'],'للقائد فقط'
        ids=eligible(r);assert len(ids)>=MINIMUM,'تحتاج لاعبين على الأقل'
        if r['categoryPolicy']=='players':
            assert category_options(r),'انتهت الأسئلة المتاحة'
            if r['categoryRotation'] is None:r['categoryRotation']='host' if r['maxRounds']<len(ids) or r.get('solo') else 'players'
            unused=[k for k in ids if k not in r['categoryUsed']]
            r.update(phase='category',categoryChooser=r['host'] if r['categoryRotation']=='host' else random.choice(unused or ids))
        else:start(r)
    elif a=='chooseCategory':
        assert phase=='category' and (host or t==r['categoryChooser']),'ليس دورك'
        cat=d.get('category');assert cat in category_options(r),'الفئة غير متاحة'
        chooser=r['categoryChooser'];start(r,cat);r['categoryUsed'].add(chooser);r['categoryChooser']=None
    elif a in ('pause','resume'):
        assert host and phase=='play','للقائد أثناء الجولة فقط'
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
             serverNow=time.time(),minimum=MINIMUM,eligible=t in r['roundIds'],submitted=t in r['answers'],
             count=len(r['answers']),total=len(r['roundIds']),ranking=ranking)
    if phase=='category':v.update(categoryChooser=pid.get(r['categoryChooser']),categoryOptions=category_options(r))
    if phase in ('play','result','finished'):
        q=r['question'];v.update(question=q['text'],category=q['category'],difficulty=q['difficulty'])
        if phase in ('result','finished'):
            v.update(roundRows=result_rows(r),accepted=[a['name'] for a in q['answers']],source=q['source'],
                     winners=[x['id'] for x in ranking if x['rank']==1] if phase=='finished' else [])
    return v

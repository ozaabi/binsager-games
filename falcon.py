"""عين الصقر: server-only image bank, guesses, timing and scoring."""
import json, random, re, secrets, time, unicodedata
from pathlib import Path
import difficulty
from storage import reserve, scoped_candidates

ROOT = Path(__file__).with_name('falcon_assets')
BANK = json.loads(Path(__file__).with_name('falcon_bank.json').read_text())
MODE = 'falcon'
MINIMUM, MAXIMUM = 2, 30
CATEGORIES = list(dict.fromkeys(q['category'] for q in BANK))
# Only orthographic variants; no edit-distance substitution between real words.
def normalize(s):
    s = unicodedata.normalize('NFKC', str(s)).casefold()
    s = re.sub(r'[\u064b-\u065f\u0670ـ\u200b-\u200f\u202a-\u202e\ufeff]', '', s)
    s = s.translate(str.maketrans('أإآٱى٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹','ااااي01234567890123456789'))
    return ' '.join(s.split())

def arabic_answer(value):
    # Arabic letters and their marks, with digits for model names (e.g. جي 500).
    def arabic_letter(c):
        return c.isalpha() and 'ARABIC' in unicodedata.name(c,'')
    def arabic_mark(c):
        return unicodedata.category(c).startswith('M') and 'ARABIC' in unicodedata.name(c,'')
    digits='0123456789٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹'
    return (any(arabic_letter(c) and c!='ـ' for c in value)
            and all(arabic_letter(c) or arabic_mark(c) or c in digits or c in ' -'
                    for c in value))

def forms(q):
    return {normalize(x) for x in [q['answer'], *q.get('aliases', []), *q.get('typos', [])]}

def correct(q, value):
    return normalize(value) in forms(q)

def setup(r, d):
    cats=d.get('categories', [])
    assert isinstance(cats,list) and all(c in CATEGORIES for c in cats), 'تصنيف غير صالح'
    policy=d.get('categoryPolicy','fixed')
    assert policy in ('fixed','players'), 'طريقة اختيار الفئة غير صالحة'
    available=[q for q in BANK if not cats or q['category'] in cats]
    assert len(available)>=r['maxRounds'],'عدد الجولات أكبر من عدد الصور في الفئات المختارة'
    assert any(q['difficulty']=='hard' for q in available),'اختر فئة فيها صورة صعبة للجولة الأخيرة'
    r.update(seconds=30, categories=list(dict.fromkeys(cats)) or CATEGORIES[:],
             categoryPolicy=policy, categoryUsed=set(), categoryRotation=None,
             categoryChooser=None, paused=False, remaining=0, seen=set(),
             roundIds=[], attempts={}, solved={}, points={}, times={}, imageNonce=None)

def eligible(r):
    return [k for k,p in r['players'].items() if p['alive'] and not p.get('leagueWaiting')]

def available_pool(r):
    pool=[q for q in BANK if q['id'] not in r['seen'] and q['category'] in r['categories']]
    if difficulty.final_round(r):return [q for q in pool if q['difficulty']=='hard']
    # Preserve the last locally unused hard image for the final round.
    if sum(q['difficulty']=='hard' for q in pool)==1:return [q for q in pool if q['difficulty']!='hard']
    return pool

def category_options(r):
    possible={q['category'] for q in available_pool(r)}
    return [x for x in r['categories'] if x in possible]

def pick(r, category):
    pool=[q for q in available_pool(r) if category is None or category==q['category']]
    assert pool, 'لا توجد صور متاحة في الفئة المختارة'
    random.shuffle(pool)
    pool=difficulty.prioritize(r,pool)
    i=reserve(scoped_candidates(r,[{'id':i,'keys':['falcon:'+q['id']]} for i,q in enumerate(pool)]))
    q=difficulty.selected(r,pool[i]);r['seen'].add(q['id'])
    return q

def start(r, category=None):
    assert r['phase'] in ('lobby','result','category') and r['round']<r['maxRounds'], 'لا يمكن بدء الجولة'
    ids=eligible(r);assert len(ids)>=(1 if r.get('solo') else MINIMUM),'تحتاج لاعبين على الأقل'
    q=pick(r,category)
    for k in ids:r['players'][k]['waiting']=False
    r.update(phase='play',round=r['round']+1,question=q,deadline=time.time()+30,
             paused=False,remaining=0,roundIds=ids,attempts={},solved={},points={},
             imageNonce=secrets.token_urlsafe(24))

def advance(r):
    if r['phase']!='play' or r['paused'] or time.time()<r['deadline']:return
    # Insertion order under the server lock is authoritative arrival order.
    r['points']={k:0 for k in r['roundIds']}
    for i,(k,elapsed) in enumerate(r['solved'].items()):
        points=(5,3,2)[i] if i<3 else 1
        r['points'][k]=points;r['players'][k]['score']+=points
        r['times'][k]=r['times'].get(k,0)+elapsed
    r.update(phase='finished' if r['round']>=r['maxRounds'] else 'result',
             paused=False,remaining=0,deadline=0)

def action(r,t,a,d):
    advance(r)
    host=t==r['host'];phase=r['phase']
    if a=='state':return
    if a=='next':
        assert host and phase in ('lobby','result'),'للقائد فقط'
        ids=eligible(r);assert len(ids)>=(1 if r.get('solo') else MINIMUM),'تحتاج لاعبين على الأقل'
        if r['categoryPolicy']=='players':
            assert category_options(r),'انتهت الصور المتاحة'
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
        assert phase=='play' and not r['paused'] and t in r['roundIds'],'لا يمكن الإرسال الآن'
        # Lock the first valid answer, regardless of whether it is correct.
        assert not r['attempts'].get(t),'أرسلت إجابتك بالفعل، إجابة واحدة فقط لكل جولة'
        # A neutral acknowledgment avoids a correctness oracle.
        value=d.get('answer','');assert isinstance(value,str) and 1<=len(value.strip())<=80,'اكتب تخميناً قصيراً'
        assert arabic_answer(value.strip()),'اكتب إجابتك بالحروف العربية فقط (الأرقام مسموحة)'
        n=normalize(value);assert len(n.split())<=8,'اكتب اسماً واحداً أو عبارة قصيرة'
        now=time.time();assert now<r['deadline'],'انتهى الوقت'
        r['attempts'][t]=[(n,value.strip())]
        if t not in r['solved'] and correct(r['question'],value):
            r['solved'][t]=max(0,round((30-(r['deadline']-now))*1000))
    elif a=='kick':
        assert host and phase in ('lobby','result'),'الاستبعاد بين الجولات فقط'
        keys=list(r['players']);i=int(d.get('player',-1));assert 0<=i<len(keys) and keys[i]!=t and r['players'][keys[i]]['alive'],'اختيار غير صالح'
        r['players'][keys[i]].update(alive=False,reason='استبعاد بقرار القائد')
    else:raise ValueError('طلب غير معروف')

def merit(r,k):
    # A lower sum of active milliseconds breaks equal scores.
    return (r['players'][k]['score'],-r['times'].get(k,0))

def result_rows(r):
    # Shared, public-safe result payload. Never expose guesses before the timer ends.
    assert r['phase'] in ('result','finished')
    ids={k:str(i) for i,k in enumerate(r['players'])}
    ordered=list(r['solved'])
    wrong=[k for k in r['attempts'] if k not in r['solved']]
    absent=[k for k in r['roundIds'] if k not in r['attempts']]
    return [dict(id=ids[k],name=r['players'][k]['name'],
                 answer=r['attempts'][k][0][1] if r['attempts'].get(k) else None,
                 rank=ordered.index(k)+1 if k in r['solved'] else None,
                 points=r['points'][k],elapsed=r['solved'].get(k))
            for k in ordered+wrong+absent]

def view(r,t):
    advance(r);phase=r['phase'];keys=list(r['players']);pid={k:str(i) for i,k in enumerate(keys)}
    ranklist=sorted([k for k in keys if r['players'][k]['alive'] and not r['players'][k].get('waiting')],key=lambda k:merit(r,k),reverse=True)
    ranking=[dict(id=pid[k],rank=1+sum(merit(r,j)>merit(r,k) for j in ranklist),score=r['players'][k]['score']) for k in ranklist]
    v={k:r[k] for k in ('phase','mode','round','maxRounds','deadline','seconds','paused','remaining','categories','categoryPolicy')}
    v.update(players=list(r['players'].values()),host=t==r['host'],me=t,serverNow=time.time(),minimum=1 if r.get('solo') else MINIMUM,
             eligible=t in r['roundIds'],attemptCount=len(r['attempts'].get(t,[])),ranking=ranking,
             count=sum(len(x) for x in r['attempts'].values()))
    if phase=='category':
        v.update(categoryChooser=pid.get(r['categoryChooser']),categoryOptions=category_options(r))
    if phase in ('play','result','finished'):
        q=r['question'];v.update(question=q['prompt'],category=q['category'],difficulty=q['difficulty'],image='/falcon-image/'+r['imageNonce'])
        if phase in ('result','finished'):
            v.update(correct=q['answer'],source=q['source'],credit=q['credit'],license=q['license'],
                     roundRows=result_rows(r),
                     winners=[x['id'] for x in ranking if x['rank']==1])
    return v

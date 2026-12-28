"""Server-owned state machines for أقرب واحد and ألّف وجاوب."""
import json, random, re, time, unicodedata, hashlib
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from storage import reserve, scoped_candidates
import difficulty

from quiz_bank import BANK
MODES = ('closest', 'compose')
CATEGORIES = list(dict.fromkeys(q['category'] for bank in BANK.values() for q in bank))
MINIMUM = {'closest': 2, 'compose': 3}
MAXIMUM = {'closest': 30, 'compose': 20}
DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫−','01234567890123456789.-')
AR = str.maketrans('أإآٱىةؤئ','اااايهوي')

def normalize(value):
    s = unicodedata.normalize('NFKC', str(value)).casefold().translate(DIGITS).translate(AR)
    s = re.sub(r'[\u064b-\u065f\u0670ـ\u200b-\u200f\u202a-\u202e\ufeff]', '', s)
    return ''.join(c for c in s if c.isalnum())

def number(value):
    s = str(value).strip().translate(DIGITS).replace('٬',',')
    if ',' in s:
        if re.fullmatch(r'[+-]?\d{1,3}(,\d{3})+(\.\d+)?',s):s=s.replace(',','')
        elif s.count(',')==1 and '.' not in s:s=s.replace(',','.')
    assert len(s) <= 48 and re.fullmatch(r'[+-]?(?:\d+(?:\.\d{1,6})?|\.\d{1,6})',s), 'اكتب رقماً فقط'
    try: v = Decimal(s)
    except InvalidOperation: raise ValueError('اكتب رقماً صحيحاً')
    assert abs(v) <= Decimal('1000000000000000'), 'الرقم كبير جداً'
    return v

WORDS_NUMBERS={}
for i,forms in enumerate(['صفر zero','واحد واحدة واحده one','اثنان اثنين اثنتان اثنتين two','ثلاث ثلاثة three','اربع اربعة four','خمس خمسة five','ست ستة six','سبع سبعة seven','ثمان ثمانية ثماني eight','تسع تسعة nine','عشر عشرة ten','احدعشر احدعشرة eleven','اثناعشر اثنيعشر twelve','ثلاثةعشر ثلاثعشرة thirteen','اربعةعشر اربععشرة fourteen','خمسةعشر خمسعشرة fifteen','ستةعشر ستعشرة sixteen','سبعةعشر سبععشرة seventeen','ثمانيةعشر ثمانعشرة eighteen','تسعةعشر تسععشرة nineteen','عشرون عشرين twenty']):
    for form in forms.split():WORDS_NUMBERS[normalize(form)]=i
for i,forms in [(30,'ثلاثون ثلاثين thirty'),(40,'اربعون اربعين forty'),(50,'خمسون خمسين fifty'),(60,'ستون ستين sixty'),(70,'سبعون سبعين seventy'),(80,'ثمانون ثمانين eighty'),(90,'تسعون تسعين ninety'),(100,'مئة مائة مية hundred'),(1000,'الف ألف thousand')]:
    for form in forms.split():WORDS_NUMBERS[normalize(form)]=i
def semantic_number(v):
    n=normalize(v)
    return Decimal(WORDS_NUMBERS[n]) if n in WORDS_NUMBERS else number(v)
def numeric_equal(a,b):
    try: return semantic_number(a) == semantic_number(b)
    except (ValueError, AssertionError): return False

def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1): nxt.append(min(nxt[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]

def equivalent(a,b):
    if numeric_equal(a,b): return True
    a,b=normalize(a),normalize(b)
    if not a or not b: return False
    if a==b or a.removeprefix('ال')==b.removeprefix('ال'): return True
    # No fuzzy matching for digits or short names/symbols.
    return not (any(c.isdigit() for c in a+b) or any(c.isascii() for c in a+b)) and min(len(a),len(b))>=5 and distance(a,b)<=1

def is_correct(q,v):
    return any(equivalent(v,a) for a in [q['answer'],*q.get('aliases',[])])

def active(r):
    return [k for k,p in r['players'].items() if p['alive'] and not p.get('waiting')]

def categories(mode):
    return list(dict.fromkeys(q['category'] for q in BANK[mode]))

def setup(r,d):
    mode=r['mode']
    allowed=categories(mode)
    chosen=d.get('categories',[])
    assert isinstance(chosen,list) and all(isinstance(x,str) for x in chosen),'تصنيف غير صالح'
    chosen=['ذكاء وحساب' if x=='منطق وألغاز' else x for x in chosen]
    assert all(x in allowed for x in chosen),'تصنيف غير صالح'
    policy=d.get('categoryPolicy','fixed')
    assert policy in ('fixed','players'),'طريقة اختيار الفئة غير صالحة'
    r['categoryPolicy']=policy
    r['categoryCustomized']=bool(chosen)
    # Logic is opt-in. In the rotating mode players may choose any category.
    r['categories']=list(dict.fromkeys(chosen)) or (allowed if policy=='players' else [c for c in allowed if c!='ذكاء وحساب'])
    r.update(categoryChooser=None,categoryUsed=set(),categoryRotation=None)
    r['seconds']=int(d.get('seconds',30 if mode=='closest' else 45))
    assert r['seconds'] in ([15,30,45,60] if mode=='closest' else [30,45,60,90]),'مدة غير صالحة'
    r['voteSeconds']=int(d.get('voteSeconds',30))
    assert r['voteSeconds'] in [15,30,45,60],'مدة تصويت غير صالحة'
    assert 1<=r['maxRounds']<=100,'عدد الجولات غير صالح'
    if 'difficultyPreference' not in r:difficulty.setup(r,d.get('difficulty',difficulty.DEFAULT))
    r.update(paused=False,remaining=0,risks=set(),riskUsed=set(),votes={},options=[],roundIds=[],points={},penalties=set(),seen=set(),lastCategory=None,lastFamily=None)
    # Fractions keep merged-option points exact until display.
    for p in r['players'].values():p['score']=Fraction(0)

# Default mixes favor football, history and Islamic knowledge, but do not
# compromise the existing 80/10/10 difficulty queue or hard final.
CULTURE_WEIGHT={'كرة القدم':35,'تاريخ وأحداث':20,'إسلاميات':16,'رياضة':7,
                'جغرافيا':4,'الإمارات':3,'علوم وطبيعة':3,'فضاء':2,
                'لغة وكلمات':1,'وقت وأرقام':1,'طبخ وضيافة':1,
                'سفر ومواصلات':1,'تقنية':1,'تسوق':1,'طبيعة وبيئة':1}
def pick(r, category=None):
    pool=[q for q in BANK[r['mode']] if q['category'] in r['categories'] and q['id'] not in r['seen'] and (category is None or q['category']==category)]
    assert pool,'انتهت أسئلة التصنيف المختار، اختر فئة أخرى'
    random.shuffle(pool)
    groups={}
    for q in pool:groups.setdefault(q['category'],[]).append(q)
    for g in groups.values():g.sort(key=lambda q:q.get('family')!=r['lastFamily'])
    pool=[];last=r['lastCategory']
    while groups:
        choices=[c for c in groups if c!=last] or list(groups)
        weights=None if r.get('categoryCustomized') or category else [CULTURE_WEIGHT.get(c,1) for c in choices]
        cat=random.choices(choices,weights=weights,k=1)[0]
        pool.append(groups[cat].pop());last=cat
        if not groups[cat]:del groups[cat]
    pool=difficulty.prioritize(r,pool)
    def keys(q):
        out=['prompt:'+q['text'].strip()]
        # Related questions about the same final or club record share history,
        # not just exact wording, even across the two games.
        if q['family'].startswith('football-'):
            out.append('culture-event:'+hashlib.sha256(q['explanation'].encode()).hexdigest()[:24])
        return out
    i=reserve(scoped_candidates(r,[{'id':i,'keys':keys(q)} for i,q in enumerate(pool)]))
    q=difficulty.selected(r,pool[i])
    r['seen'].add(q['id']);r['lastCategory']=q['category'];r['lastFamily']=q.get('family')
    return q

def category_options(r):
    final=difficulty.final_round(r)
    possible={q['category'] for q in BANK[r['mode']] if q['id'] not in r['seen'] and (not final or q['difficulty']=='hard')}
    return [c for c in r['categories'] if c in possible]

def choose_turn(r):
    assert r['phase'] in ('lobby','result') and r['round']<r['maxRounds'],'لا يمكن بدء الجولة'
    ids=[k for k,p in r['players'].items() if p['alive']]
    assert len(ids)>=MINIMUM[r['mode']],f"تحتاج {MINIMUM[r['mode']]} لاعبين على الأقل"
    if r['categoryRotation'] is None:
        r['categoryRotation']='host' if r['maxRounds']<len(ids) or r.get('solo') else 'players'
    if r['categoryRotation']=='host':
        chooser=r['host']
    else:
        unused=[k for k in ids if k not in r['categoryUsed']]
        chooser=random.choice(unused or ids)
    assert category_options(r),'انتهت الأسئلة المتاحة'
    r.update(phase='category',categoryChooser=chooser,deadline=0,paused=False,remaining=0)

def multiplier(r): return 2 if r['round']==r['maxRounds'] else 1

def start(r,category=None):
    assert r['phase'] in ('lobby','result','category') and r['round']<r['maxRounds'],'لا يمكن بدء الجولة'
    ids=[k for k,p in r['players'].items() if p['alive']]
    assert len(ids)>=MINIMUM[r['mode']],f"تحتاج {MINIMUM[r['mode']]} لاعبين على الأقل"
    q=pick(r,category) if category is not None else pick(r)
    for p in r['players'].values():p['waiting']=False
    r.update(question=q,round=r['round']+1,phase='play',deadline=time.time()+r['seconds'],
             paused=False,remaining=0,answers={},votes={},options=[],roundIds=ids,risks=set(),points={},penalties=set())

def finish(r):
    r['phase']='finished' if r['round']>=r['maxRounds'] else 'result'
    r['paused']=False;r['remaining']=0;r['deadline']=0

def closest_result(r):
    correct=number(r['question']['answer'])
    differences={k:abs(number(v)-correct) for k,v in r['answers'].items() if k in r['roundIds']}
    ordered=sorted(differences.values())
    r['details']={}
    for k in r['roundIds']:
        diff=differences.get(k)
        rank=1+sum(other<diff for other in ordered) if diff is not None else None
        base=5 if diff==0 else {1:3,2:2,3:1}.get(rank,0)
        risk=k in r['risks']
        pts=(base*2 if base else -2) if risk else base
        if risk:r['riskUsed'].add(k)
        pts*=multiplier(r)
        r['points'][k]=Fraction(pts);r['players'][k]['score']+=pts
        r['details'][k]={'difference':str(diff) if diff is not None else None,'rank':rank,'risk':risk}
    finish(r)

def prepare_discussion(r):
    # Fold equivalent made-up answers into anonymous shared options.
    options=[{'text':r['question']['answer'],'authors':[],'correct':True}]
    for k,a in r['answers'].items():
        if k not in r['roundIds']:continue
        match=next((o for o in options if not o['correct'] and equivalent(o['text'],a)),None)
        if match:match['authors'].append(k)
        else:options.append({'text':a,'authors':[k],'correct':False})
    for a in r['question']['fakes']:
        if len(options)>=4:break
        if not is_correct(r['question'],a) and not any(equivalent(a,o['text']) for o in options):
            options.append({'text':a,'authors':[],'correct':False})
    assert len(options)>=4,'خيارات السؤال غير كافية'
    random.shuffle(options)
    for i,o in enumerate(options):o['id']=str(i)
    r.update(phase='discussion',options=options,deadline=0,paused=False,remaining=0)

def compose_points(r):
    """Pure scoring, also used when a host moderates/undoes an answer."""
    pts={k:Fraction(0) for k in r['roundIds']}
    opts={o['id']:o for o in r['options']}
    for voter,option in r['votes'].items():
        if voter not in pts or option not in opts:continue
        o=opts[option]
        if o['correct']:pts[voter]+=2
        else:
            # A disqualified author forfeits their share, never boosting another author.
            for k in o['authors']:
                if k not in r['penalties']:pts[k]+=Fraction(1,len(o['authors']))
    for k in r['penalties']:pts[k]-=1
    return {k:v*multiplier(r) for k,v in pts.items()}

def recalc(r):
    pts=compose_points(r)
    for k,v in pts.items():r['players'][k]['score']+=v-r['points'].get(k,0)
    r['points']=pts

def advance(r):
    if r['paused']:return
    ids=r['roundIds']
    if r['phase']=='play' and (time.time()>=r['deadline'] or all(k in r['answers'] for k in ids)):
        if r['mode']=='closest':closest_result(r)
        else:prepare_discussion(r)
    if r['phase']=='vote' and (time.time()>=r['deadline'] or all(k in r['votes'] for k in ids)):
        recalc(r);finish(r)

def action(r,t,a,d):
    host=t==r['host'];phase=r['phase'];ids=r['roundIds'];mode=r['mode']
    if a=='state':return
    if a=='next':
        assert host,'للقائد فقط'
        if r['categoryPolicy']=='players':choose_turn(r)
        else:start(r)
    elif a=='chooseCategory':
        assert phase=='category' and (t==r['categoryChooser'] or host),'ليس دورك لاختيار الفئة'
        cat=d.get('category')
        assert cat in category_options(r),'التصنيف غير متاح في هذه الجولة'
        chooser=r['categoryChooser']
        # Start only after a successful global reservation; retry another category if exhausted.
        start(r,cat)
        r['categoryUsed'].add(chooser)
        r['categoryChooser']=None
    elif a=='startvote':
        assert mode=='compose' and host and phase=='discussion','للقائد فقط بعد النقاش'
        r.update(phase='vote',deadline=time.time()+r['voteSeconds'],paused=False,remaining=0)
    elif a in ('pause','resume'):
        assert host and phase in ('play','vote'),'للقائد فقط أثناء الجولة'
        if a=='pause':
            assert not r['paused'],'المؤقت متوقف'
            r['remaining']=max(0,r['deadline']-time.time());r['paused']=True
        else:
            assert r['paused'],'المؤقت يعمل'
            r['deadline']=time.time()+r['remaining'];r['paused']=False;r['remaining']=0
    elif a=='risk':
        assert mode=='closest' and phase=='play' and not r['paused'] and t in ids and t not in r['answers'],'لا يمكن تغيير المخاطرة'
        assert t not in r['riskUsed'],'استخدمت المخاطرة مسبقاً في هذه المباراة'
        if d.get('enabled'):r['risks'].add(t)
        else:r['risks'].discard(t)
    elif a=='answer':
        assert phase=='play' and not r['paused'] and t in ids and t not in r['answers'],'لا يمكن الإرسال الآن'
        value=str(d.get('answer','')).strip()
        assert value and len(value)<=120,'اكتب إجابة قصيرة'
        if mode=='closest':
            v=number(value)
            assert r['question'].get('signed',False) or v>=0,'اكتب رقماً غير سالب'
            r['answers'][t]=format(v,'f')
            if t in r['risks']:r['riskUsed'].add(t)
        else:
            assert 1<=len(value.split())<=10 and normalize(value),'الإجابة لا تتجاوز 10 كلمات'
            assert not is_correct(r['question'],value),'هذه الإجابة صحيحة أو قريبة جداً منها. ألّف إجابة أخرى.'
            r['answers'][t]=' '.join(value.split())
    elif a=='vote':
        assert mode=='compose' and phase=='vote' and not r['paused'] and t in ids and t not in r['votes'],'لا يمكن التصويت الآن'
        o=next((o for o in r['options'] if o['id']==str(d.get('option'))),None)
        assert o and t not in o['authors'],'لا يمكنك التصويت لإجابتك'
        r['votes'][t]=o['id']
    elif a in ('penalty','undoPenalty'):
        assert mode=='compose' and host and phase in ('result','finished'),'الخصم بعد كشف الإجابات فقط'
        k=player_at(r,d);assert k in ids and k in r['answers'],'اللاعب لم يرسل إجابة'
        if a=='penalty':
            assert k not in r['penalties'],'تم الخصم';r['penalties'].add(k)
        else:
            assert k in r['penalties'],'لا يوجد خصم';r['penalties'].remove(k)
        recalc(r)
    elif a=='kick':
        assert host and phase in ('lobby','result'),'الاستبعاد بين الجولات فقط'
        k=player_at(r,d);assert k!=t and r['players'][k]['alive'],'لا يمكن استبعاد اللاعب'
        r['players'][k]['alive']=False;r['players'][k]['reason']='استبعاد بقرار القائد'
    else:raise ValueError('طلب غير معروف')

def player_at(r,d):
    keys=list(r['players']);i=int(d.get('player',-1))
    assert 0<=i<len(keys),'لاعب غير موجود'
    return keys[i]

def score(v):
    # JSON-friendly; ranking computed on exact Fractions server side.
    return int(v) if v==int(v) else round(float(v),8)

def view(r,t):
    advance(r)
    phase=r['phase'];keys=list(r['players']);pid={k:str(i) for i,k in enumerate(keys)}
    ranklist=sorted([k for k in keys if r['players'][k]['alive'] and not r['players'][k].get('waiting')],key=lambda k:r['players'][k]['score'],reverse=True)
    ranking=[{'id':pid[k],'rank':1+sum(r['players'][j]['score']>r['players'][k]['score'] for j in ranklist),'score':score(r['players'][k]['score'])} for k in ranklist]
    v={k:r[k] for k in ('phase','round','mode','deadline','seconds','maxRounds','voteSeconds','categories','paused','remaining')}
    v.update(serverNow=time.time(),players=[dict(p,score=score(p['score'])) for p in r['players'].values()],host=t==r['host'],me=t,
             count=len(r['votes']) if phase=='vote' else len(r['answers']),total=len(r['roundIds']),
             submitted=t in r['answers'],voted=t in r['votes'],risk=t in r['risks'],riskUsed=t in r['riskUsed'],
             eligible=t in r['roundIds'],ranking=ranking,minimum=MINIMUM[r['mode']],multiplier=multiplier(r))
    v.update(categoryPolicy=r['categoryPolicy'],categoryRotation=r['categoryRotation'])
    if phase=='category':
        v.update(categoryChooser=pid.get(r['categoryChooser']),categoryOptions=category_options(r))
    if 'question' in r:
        q=r['question']
        v.update(question=q['text'],category=q['category'],difficulty=q['difficulty'],unit=q.get('unit',''))
    if r['mode']=='compose' and phase in ('discussion','vote'):
        v['options']=[{'id':o['id'],'text':o['text'],'own':t in o['authors']} for o in r['options']]
    if phase in ('result','finished'):
        v.update(correct=q['answer'],explanation=q['explanation'],source=q['source'],
                 roundRows=[{'id':pid[k],'answer':r['answers'].get(k),'points':score(r['points'].get(k,0)),**(r['details'][k] if r['mode']=='closest' else {})} for k in r['roundIds']],
                 penalized=[pid[k] for k in r['penalties']])
        if r['mode']=='compose':
            v['options']=[dict(id=o['id'],text=o['text'],correct=o['correct'],authors=[pid[k] for k in o['authors']],votes=sum(x==o['id'] for x in r['votes'].values())) for o in r['options']]
            v['voteRows']=[{'id':pid[k],'option':r['votes'].get(k)} for k in r['roundIds']]
        if phase=='finished':
            v['winners']=[x['id'] for x in ranking if x['rank']==1]
    return v

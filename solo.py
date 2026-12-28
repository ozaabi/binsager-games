"""Server-controlled, explicitly labeled practice opponents.

No bot receives the human's submitted answer in a simultaneous answer phase;
votes/guesses are simulated using revealed choices/clues and difficulty.
"""
import random, secrets
from decimal import Decimal
import quiz, rare, undercover, bara, solo_bank
MODES=('auto','undercover','bara','closest','compose','falcon','rare')
BOT_COUNTS={'auto':4,'undercover':3,'bara':3,'closest':4,'compose':3,'falcon':0,'rare':5}
def install(r):
    for i in range(BOT_COUNTS[r['mode']]):
        k=secrets.token_urlsafe(24)
        r['players'][k]=dict(id=k,name='خصم افتراضي '+str(i+1),bot=True,alive=True,out=0,score=0)
def bots(r):
    return [k for k,p in r['players'].items() if p.get('bot') and p['alive'] and not p.get('waiting')]
def strength(r):
    return {'easy':0.35,'medium':0.60,'hard':0.82}[r['difficultyPreference']]
def rare_guess(r):
    q=r['question'];a=q['answers'];n=len(a)
    # Editorial simulated frequency bias, not real-world popularity.
    if random.random()<(.22-.15*strength(r)):return 'لا أعرف'
    power={'easy':2.5,'medium':1.45,'hard':.75}[r['difficultyPreference']]
    return random.choices(a,weights=[(n-i)**power for i in range(n)],k=1)[0]['name']
def estimate(r):
    q=r['question'];v=quiz.number(q['answer'])
    if random.random()<.07*strength(r):return format(v,'f')
    scale=max(abs(v),Decimal(1))*Decimal(str(1.0-strength(r)))
    err=Decimal(str(random.uniform(-1,1)))*scale
    val=v+err
    if not q.get('signed',False):val=max(Decimal(0),val)
    val=min(Decimal('1000000000000000'),max(Decimal('-1000000000000000'),val))
    places=min(3,max(0,-v.as_tuple().exponent))
    return format(round(val,places),'f')
def vote_odd(r,k,mode):
    # Guess from own prompt/clue vocabulary and revealed answers, not r['odd'].
    ids=[t for t in undercover.active(r) if t!=k]
    own=r['botSecrets'][k]
    words=(r['pair']['examples'][own] if mode=='undercover' else solo_bank.CLUES[r['pair']['category']][own].split(','))
    from server import norm
    vocab={norm(x) for x in words}
    weights=[1 if norm(r['answers'].get(t,'')) in vocab else 1+2*strength(r) for t in ids]
    return random.choices(ids,weights=weights,k=1)[0]
def bot_secret(r,k):
    # Cached at the start of the round, private to the simulated participant.
    return r['pair']['b' if k==r['odd'] else 'a']
def drive(r,advance):
    if not r.get('solo'):return
    mode=r['mode'];ids=bots(r)
    if r['phase']=='category':
        r['categoryChooser']=r['host'];return
    if r.get('paused'):return
    if r['phase']=='play':
        if mode in ('undercover','bara') and r.get('botSecretRound')!=r['round']:
            r['botSecretRound']=r['round'];r['botSecrets']={k:bot_secret(r,k) for k in ids}
        if mode=='rare':
            for k in ids:
                if k in r['roundIds'] and k not in r['answers']:rare.action(r,k,'answer',{'answer':rare_guess(r)})
        elif mode=='closest':
            for k in ids:
                if k in r['roundIds'] and k not in r['answers']:quiz.action(r,k,'answer',{'answer':estimate(r)})
        elif mode=='compose':
            for k in ids:
                if k in r['roundIds'] and k not in r['answers']:
                    choices=[v for v in r['question']['fakes'] if not quiz.is_correct(r['question'],v) and len(v.split())<=10]
                    if choices:quiz.action(r,k,'answer',{'answer':random.choice(choices)})
        elif mode=='auto':
            options=r['question']['answers']
            for k in ids:
                if k not in r['answers']:r['answers'][k]=random.choice(options)
        elif mode=='undercover':
            for k in ids:
                if k not in r['answers']:
                    undercover.action(r,k,'answer',{'answer':random.choice(r['pair']['examples'][r['botSecrets'][k]])})
        elif mode=='bara':
            from server import norm
            while r['phase']=='play':
                k=r['order'][r['turn']]
                if k not in ids:break
                words=solo_bank.CLUES[r['pair']['category']][r['botSecrets'][k]].split(',')
                used={norm(v) for v in r['answers'].values()}
                options=[x for x in words if norm(x) not in used and norm(x)!=norm(r['botSecrets'][k])]
                if not options:options=[x for x in ['صفة','شكل','حجم','لون','فكرة'] if norm(x) not in used and norm(x)!=norm(r['botSecrets'][k])]
                bara.action(r,k,'answer',{'answer':random.choice(options)})
    advance(r)
    if r['phase']=='vote':
        for k in ids:
            if k in r['votes']:continue
            if mode=='compose':
                choices=[o for o in r['options'] if k not in o['authors']]
                right=next(o for o in choices if o['correct'])
                wrong=[o for o in choices if not o['correct']]
                option=right if not wrong or random.random()<strength(r) else random.choice(wrong)
                quiz.action(r,k,'vote',{'option':option['id']})
            elif mode in ('bara','undercover'):
                target=vote_odd(r,k,mode)
                engine=bara if mode=='bara' else undercover
                engine.action(r,k,'vote',{'player':list(r['players']).index(target)})
        advance(r)
    if mode=='bara' and r['phase']=='guess' and r['odd'] in ids:
        k=r['odd'];own=r['botSecrets'][k];items=solo_bank.CLUES[r['pair']['category']]
        words=[x for x in items if x!=own];clues=set(r['answers'].values())-{r['answers'].get(k)}
        weights=[1+strength(r)*len(clues&set(items[x].split(',')))*3 for x in words]
        bara.action(r,k,'guess',{'answer':random.choices(words,weights=weights,k=1)[0]})
    advance(r)

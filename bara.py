import time,random,json
from pathlib import Path
import undercover as u
from storage import reserve, scoped_candidates
import difficulty, solo_bank
WORDS=json.loads(Path(__file__).with_name('words.json').read_text())
def finish(r):r['phase']='finished' if r['round']>=r['maxRounds'] else 'result'
def step(r):
 r['turn']+=1
 if r['turn']>=len(r['order']):r['phase']='discussion'
 else:r['deadline']=time.time()+r['seconds']
def advance(r):
 if r['phase']=='play' and time.time()>=r['deadline']:
  k=r['order'][r['turn']]
  if k==r['odd']:
   r['caught']=True;r['oddTimeout']=True;r['players'][k]['score']-=1;finish(r)
  else:step(r)
 if r['phase']=='vote' and (all(k in r['votes'] for k in u.active(r)) or time.time()>=r['deadline']):
  ids=u.active(r);odd=r['odd'];counts={k:list(r['votes'].values()).count(k) for k in ids};high=max(counts.values(),default=0);r['caught']=high>0 and [k for k in ids if counts[k]==high]==[odd]
  for k in ids:r['players'][k]['score']+=2 if k==odd and not r['caught'] else int(k!=odd and r['votes'].get(k)==odd)
  if r['caught']:r.update(phase='guess',deadline=time.time()+r['seconds'])
  else:finish(r)
 if r['phase']=='guess' and time.time()>=r['deadline']:finish(r)
def action(r,t,a,d):
 from server import norm,valid_word
 ids=u.active(r);phase=r['phase'];host=t==r['host']
 if a=='next':
  assert host and phase in ('lobby','result') and r['round']<r['maxRounds'],'لا يمكن بدء الجولة';assert len(ids)>=3,'تحتاج 3 لاعبين'
  pool=(solo_bank.BARA if r.get('solo') else WORDS)[:];random.shuffle(pool);pool.sort(key=lambda p:p['category']==r.get('category'));pool=difficulty.prioritize(r,pool);i=reserve(scoped_candidates(r,[{'id':i,'keys':['word:'+norm(p['a']),'word:'+norm(p['b'])]} for i,p in enumerate(pool)]));p=difficulty.selected(r,pool[i]).copy()
  if random.choice([True,False]):p['a'],p['b']=p['b'],p['a']
  odd=u.pick_odd(ids,r['oddCounts'],r['round'],r['maxRounds']);r['oddCounts'][odd]=r['oddCounts'].get(odd,0)+1;random.shuffle(ids);r.update(pair=p,category=p['category'],odd=odd,order=ids,turn=0,answers={},votes={},phase='play',round=r['round']+1,deadline=time.time()+r['seconds'],oddTimeout=False,caught=False,guess='',guessCorrect=False)
 elif a=='answer':
  assert phase=='play' and t==r['order'][r['turn']],'ليس دورك';v=str(d.get('answer','')).strip()[:100];assert valid_word(v),'اكتب كلمة واحدة';assert norm(v)!=norm(r['pair']['b' if t==r['odd'] else 'a']),'لا تكتب كلمتك السرية';assert norm(v) not in [norm(x) for x in r['answers'].values()],'التلميح مكرر';r['answers'][t]=v;step(r)
 elif a=='guess':
  assert phase=='guess' and t==r['odd'],'غير مصرح';v=str(d.get('answer','')).strip()[:100];assert valid_word(v),'اكتب كلمة واحدة';r['guess']=v;r['guessCorrect']=norm(v)==norm(r['pair']['a']);r['players'][t]['score']+=int(r['guessCorrect']);finish(r)
 else:u.action(r,t,a,d)
def view(r,t):
 advance(r);phase=r['phase'];v={k:r[k] for k in ['phase','round','mode','deadline','seconds','maxRounds']};keys=list(r['players']);v.update(players=list(r['players'].values()),host=t==r['host'],me=t,submitted=t in r['answers'],voted=t in r.get('votes',{}),count=len(r['answers']),answers=r['answers'],order=[str(keys.index(k)) for k in r.get('order',[])],current=str(keys.index(r['order'][r['turn']])) if phase=='play' else '',question=r['pair']['b' if t==r['odd'] else 'a'] if phase in ('play','discussion','vote','guess') and t in u.active(r) else '')
 if phase in ('guess','result','finished'):v.update(odd=str(keys.index(r['odd'])),caught=r['caught'],oddTimeout=r['oddTimeout'],voteResults={str(i):str(keys.index(r['votes'][k])) if k in r['votes'] else None for i,k in enumerate(keys) if k in u.active(r)})
 if phase in ('result','finished'):v.update(major=r['pair']['a'],minor=r['pair']['b'],guess=r['guess'],guessCorrect=r['guessCorrect'])
 v['penalized']=[str(i) for i,k in enumerate(keys) if (r['round'],k) in r['penalties']];return v


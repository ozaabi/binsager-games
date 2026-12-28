import os,time,json,random,sqlite3
from pathlib import Path
PAIRS=json.loads(Path(__file__).with_name('pairs.json').read_text())
DB=os.getenv('QUESTION_DB','/tmp/question-history.sqlite3')
from storage import reserve, scoped_candidates
import difficulty, solo_bank
def choose(r):
 pool=(solo_bank.UNDERCOVER if r.get('solo') else PAIRS)[:];random.shuffle(pool);pool.sort(key=lambda p:p['category']==r.get('category'))
 pool=difficulty.prioritize(r,pool)
 candidates=[{'id':p['id'],'keys':['pair:'+str(p['id'])]+list(dict.fromkeys('prompt:'+x.strip() for x in (p['a'],p['b'])))} for p in pool]
 selected=reserve(scoped_candidates(r,candidates));return difficulty.selected(r,next(p for p in pool if p['id']==selected))
def pick_odd(ids,counts,completed,total):
 # The last third is unrestricted; earlier rounds favor unseen players.
 if completed >= total-(total+2)//3:
  return random.choice(ids)
 return random.choices(ids,weights=[8 if counts.get(k,0)==0 else 1 for k in ids],k=1)[0]
def active(r):return [k for k,p in r['players'].items() if p['alive'] and not p.get('waiting')]
def advance(r):
 ids=active(r)
 if r['phase']=='play' and time.time()>=r['deadline'] and r['odd'] not in r['answers']:
  r['caught']=True;r['oddTimeout']=True;r['players'][r['odd']]['score']-=1
  r['phase']='finished' if r['round']>=r['maxRounds'] else 'result'
 elif r['phase']=='play' and (all(k in r['answers'] for k in ids) or time.time()>=r['deadline']):r['phase']='discussion'
 if r['phase']=='vote' and (all(k in r['votes'] for k in ids) or time.time()>=r['deadline']):
  odd=r['odd']; counts={k:sum(v==k for v in r['votes'].values()) for k in ids}; high=max(counts.values(),default=0); leaders=[k for k,v in counts.items() if v==high];caught=high>0 and leaders==[odd];r['caught']=caught
  for k in ids:r['players'][k]['score']+= (2 if k==odd and not caught else 1 if k!=odd and r['votes'].get(k)==odd else 0)
  r['phase']='finished' if r['round']>=r['maxRounds'] else 'result'
def action(r,t,a,d):
 ids=active(r);host=t==r['host'];phase=r['phase']
 if a=='next':
  assert host and phase in ('lobby','result'),'غير مصرح';assert len(ids)>=3,'تحتاج 3 لاعبين على الأقل';assert r['round']<r['maxRounds'],'انتهت اللعبة';p=choose(r);counts=r['oddCounts'];odd=pick_odd(ids,counts,r['round'],r['maxRounds']);counts[odd]=counts.get(odd,0)+1;r.update(pair=p,category=p['category'],odd=odd,oddTimeout=False,answers={},votes={},phase='play',round=r['round']+1,deadline=time.time()+r['seconds']);
  if random.choice([True,False]):r['pair']=dict(p,a=p['b'],b=p['a'])
 elif a=='answer':
  assert phase=='play' and t in ids and t not in r['answers'],'لا يمكن الإرسال';v=str(d.get('answer','')).strip()[:100];assert v,'اكتب إجابة';r['answers'][t]=v
 elif a=='startvote':
  assert host and phase=='discussion','غير مصرح';r.update(phase='vote',deadline=time.time()+45)
 elif a=='vote':
  assert phase=='vote' and t in ids and t not in r['votes'],'لا يمكن التصويت';keys=list(r['players']);i=int(d.get('player',-1));assert 0<=i<len(keys) and keys[i] in ids and keys[i]!=t,'اختيار غير صالح';r['votes'][t]=keys[i]
 elif a in ('penalty','undoPenalty'):
  assert host and phase in ('discussion','vote','result','finished'),'غير مصرح';keys=list(r['players']);i=int(d.get('player',-1));assert 0<=i<len(keys),'اختيار غير صالح';k=keys[i];entry=(r['round'],k);assert k in ids,'لاعب مستبعد'
  if a=='penalty':
   assert entry not in r['penalties'],'تم الخصم لهذه الجولة';r['penalties'].append(entry);r['players'][k]['score']-=1
  else:
   assert entry in r['penalties'],'لا يوجد خصم';r['penalties'].remove(entry);r['players'][k]['score']+=1
 elif a=='kick':
  assert host and phase in ('lobby','result'),'الاستبعاد بين الجولات فقط';keys=list(r['players']);i=int(d.get('player',-1));assert 0<=i<len(keys) and keys[i]!=t,'اختيار غير صالح';r['players'][keys[i]]['alive']=False
 elif a!='state':raise ValueError('طلب غير معروف')
def view(r,t):
 advance(r);phase=r['phase'];v={k:r[k] for k in ['phase','round','mode','deadline','seconds','maxRounds']};v.update(players=list(r['players'].values()),host=t==r['host'],me=t,submitted=t in r['answers'],voted=t in r.get('votes',{}),count=len(r['answers']),question=r['pair']['b' if t==r['odd'] else 'a'] if phase=='play' and t in active(r) else '')
 if phase in ('discussion','vote','result','finished'):v.update(answers=r['answers'],major=r['pair']['a'])
 if phase in ('result','finished'):v.update(voteResults={str(i):str(list(r['players']).index(r['votes'][k])) if k in r['votes'] else None for i,k in enumerate(r['players']) if k in active(r)},odd=str(list(r['players']).index(r['odd'])),major=r['pair']['a'],minor=r['pair']['b'],caught=r['caught'],oddTimeout=r.get('oddTimeout',False))
 v['penalized']=[str(i) for i,k in enumerate(r['players']) if (r['round'],k) in r['penalties']]
 return v


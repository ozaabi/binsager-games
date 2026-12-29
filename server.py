import undercover as u
import bara as b
import quiz
import difficulty
import falcon, league, projection, rare, solo, inventory
from storage import availability, fresh, scoped_candidates, HistoryUnavailable
import json, secrets, time, threading, random, re, os, hashlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
rooms={}; lock=threading.RLock(); questions=json.loads(Path(__file__).with_name('questions.json').read_text())
def norm(s):
 s=re.sub('[\u064b-\u065f\u0670ـ\u200b-\u200f\u202a-\u202e\ufeff]','',s.strip().lower()); s=s.translate(str.maketrans('أإآىة','ااايه')); return re.sub(r'\s+','',re.sub(r'^ال','',s))
ALIASES = ["اسد ليث ضرغام", "قط بس هر بسه", "سيارة موتر", "هاتف جوال موبايل تلفون", "حاسوب كمبيوتر", "تلفاز تلفزيون", "ماء ماي", "بطاطس بطاطا", "طماطم بندورة", "ذرة ذره", "بنفسجي موف", "برتقالي اورنج", "رمادي رصاصي", "حذاء جزمة", "حافلة باص", "ثلاجة براد", "وسادة مخدة", "أريكة كنبة", "مصباح لمبة", "مقود سكان", "إطار تاير", "معلم مدرس", "طبيب دكتور", "أرز رز عيش", "ماعز عنز", "خروف ضأن", "برتقال برتقالة", "تفاح تفاحة", "موز موزة", "سنجاب سنجاب", "الإمارات امارات UAE", "السعودية سعودية", "مصر egypt", "دبي dubai", "أزرق blue", "أحمر red", "أخضر green", "أبيض white", "أسود black", "أصفر yellow"]
ALIAS = {norm(w):i for i,g in enumerate(ALIASES) for w in g.split()}
def valid_word(s):
 return bool(re.fullmatch(r'[\w\u064b-\u065f\u0670ـ]+',s.strip())) and '_' not in s and bool(norm(s))
def distance(a,b):
 row=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  new=[i]
  for j,y in enumerate(b,1):new.append(min(new[-1]+1,row[j]+1,row[j-1]+(x!=y)))
  row=new
 return row[-1]
def equivalent(a,b):
 a,b=norm(a),norm(b)
 if a==b or (a in ALIAS and b in ALIAS and ALIAS[a]==ALIAS[b]):return True
 if a.isdigit() or b.isdigit():return False
 return min(len(a),len(b))>=4 and distance(a,b)<=1
def deck():
 groups={}
 for q in questions:groups.setdefault(q.get('category','general'),[]).append(q)
 for g in groups.values():random.shuffle(g)
 out=[];last=None
 while groups:
  choices=[k for k in groups if k!=last] or list(groups)
  k=random.choice(choices);out.append(groups[k].pop());last=k
  if not groups[k]:del groups[k]
 return out[::-1]
def advance(r):
 if r['mode']=='rare':return rare.advance(r)
 if r['mode']=='falcon':return falcon.advance(r)
 if r['mode'] in quiz.MODES:return quiz.advance(r)
 if r['mode']=='bara':return b.advance(r)
 if r['mode']=='undercover':return u.advance(r)
 if r['phase']!='play': return
 active=[p for p in r['players'].values() if p['alive'] and not p.get('waiting')]; a=r['answers']; leader=r['leaderAnswer']
 if time.time()<r['deadline'] and (not leader or any(p['id'] not in a for p in active)): return
 if not leader: leader=random.choice(r['question']['answers']); r['leaderAnswer']=leader
 valid=[p for p in active if a.get(p['id']) and valid_word(a[p['id']])]
 # Compare all submitted answers before mutating any player.
 duplicates=set()
 groups={}
 for p in valid:groups.setdefault(norm(a[p['id']]),[]).append(p['id'])
 for ids in groups.values():
  if len(ids)>1:duplicates.update(ids)
 for i,p in enumerate(valid):
  for q in valid[i+1:]:
   if equivalent(a[p['id']],a[q['id']]):duplicates.update((p['id'],q['id']))
 r['void']=False
 for p in active:
  k=p['id']; answer=a.get(k); reason=None
  if not answer:reason='لم يجب'
  elif not valid_word(answer):reason='إجابة متعددة الكلمات أو غير صالحة'
  elif k in duplicates:reason='إجابة مكررة بين اللاعبين — خسر جميع أصحابها'
  elif equivalent(answer,leader):reason='إجابة مطابقة أو متشابهة مع القائد'
  if reason:p.update(alive=False,out=r['round'],reason=reason)
 r['phase']='finished' if sum(p['alive'] for p in r['players'].values())<=1 else 'result'
 if r.get('solo'):
  human=r['players'][r['host']];human['score']+=int(human['alive'])
  r['phase']='finished' if not human['alive'] or r['round']>=r['maxRounds'] else 'result'

def start_elimination(r,t):
 if r.get('solo') and t==r['host'] and r['phase']=='result' and r['players'][t]['alive'] and not solo.bots(r):
  for p in r['players'].values():
   if p.get('bot'):p.update(alive=True,out=0,reason='')
 assert t==r['host'] and r['phase'] in ('lobby','result'),'لا يمكن بدء الجولة';assert sum(p['alive'] for p in r['players'].values())>=2,'تحتاج لاعبين على الأقل'
 pool=deck()[::-1];q=inventory.choose(r,pool,lambda q:['prompt:'+q['text'].strip()]);r['question']=q;r['round']+=1;r['phase']='play';r['deadline']=time.time()+r['seconds'];r['answers']={};r['leaderAnswer']=random.choice(r['question']['answers']) if r['mode']=='auto' else '';r['void']=False
def guarded(r,t,action,d,run):
 try:
  run()
  return True
 except inventory.ConsentRequired as e:
  r['inventoryPrompt']=str(e);r['pendingInventory']={'action':action,'category':d.get('category')};r.pop('reuseApproved',None)
  return False
 except inventory.MatchExhausted as e:
  if not r['round']:raise
  r.update(phase='finished',maxRounds=r['round'],deadline=0,inventoryNotice=str(e)+'؛ اعتمدنا نتيجة الجولات المكتملة.')
  r.pop('inventoryPrompt',None);r.pop('reuseApproved',None)
  return False
 except HistoryUnavailable:
  r.pop('reuseApproved',None)
  raise

def start_solo(r,t):
 engine={'rare':rare,'falcon':falcon,'undercover':u,'bara':b,'closest':quiz,'compose':quiz}.get(r['mode'])
 guarded(r,t,'next',{},lambda:engine.action(r,t,'next',{}) if engine else start_elimination(r,t))
 solo.drive(r,advance)
def view(r,t):
 if r['mode']=='rare':return rare.view(r,t)
 if r['mode']=='falcon':return falcon.view(r,t)
 if r['mode'] in quiz.MODES:return quiz.view(r,t)
 if r['mode']=='bara':return b.view(r,t)
 if r['mode']=='undercover':return u.view(r,t)
 advance(r); public={k:r[k] for k in ['phase','round','mode','deadline','void','seconds']}; public.update(players=list(r['players'].values()),host=t==r['host'],me=t,question=r.get('question',{}).get('text',''),submitted=t in r['answers'] or (t==r['host'] and r['mode']=='human' and bool(r['leaderAnswer'])),count=len(r['answers']))
 if r['phase'] in ('result','finished'):public.update(answers=r['answers'],leaderAnswer=r['leaderAnswer'])
 return public
class H(BaseHTTPRequestHandler):
 def reply(self,x,status=200):
  b=json.dumps(x,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
 def content(self,b,mime):
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(b)
 def do_GET(self):
  path=self.path.split('?')[0]
  if path in ('/','/display'):
   self.content(Path(__file__).with_name('index.html' if path=='/' else 'display.html').read_bytes(),'text/html; charset=utf-8')
  elif path=='/summit-theme.css':self.content(Path(__file__).with_name('summit-theme.css').read_bytes(),'text/css; charset=utf-8')
  elif path=='/rare-preview':self.content(Path(__file__).with_name('rare-preview.html').read_bytes(),'text/html; charset=utf-8')
  elif path=='/version':self.reply({'version':'7.3.0','games':7})
  elif re.fullmatch(r'/falcon-image/[A-Za-z0-9_-]{32}',path):
   nonce=path.rsplit('/',1)[1];data=None
   with lock:
    for r in rooms.values():
     if r.get('imageNonce')==nonce and r['mode']=='falcon' and r['phase'] in ('play','result','finished'):
      data=falcon.image_bytes(r['question']);break
   if data is None:self.reply({'error':'غير موجود'},404)
   else:self.content(data,'image/jpeg')
  else:self.reply({'error':'غير موجود'},404)
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length',0)); assert 0<n<=8192
   d=json.loads(self.rfile.read(n)); action=d['action']; name=str(d.get('name','')).strip()[:40]; t=d.get('token',''); code=d.get('room','').upper()
   if action=='inventory':
    mode=d.get('mode');assert mode in ('falcon','rare','closest','compose'),'اختيار غير صالح'
    device=d.get('soloDevice','');private=d.get('solo') is True
    assert not private or isinstance(device,str) and re.fullmatch(r'[a-fA-F0-9]{32,64}',device),'معرف غير صالح'
    rr={'solo':private,'soloHistory':hashlib.sha256(device.lower().encode()).hexdigest()[:24] if private else ''}
    bank,keyfn=(falcon.BANK,falcon.keys) if mode=='falcon' else (rare.BANK,rare.keys) if mode=='rare' else (quiz.BANK[mode],quiz.keys)
    local,cs=inventory.candidates(rr,bank,keyfn);used=availability(cs)
    counts={}
    for q,c in zip(local,cs):
     entry=counts.setdefault(q['category'],{'total':0,'fresh':0,'hard':0})
     entry['total']+=1
     if fresh(c,used):entry['fresh']+=1;entry['hard']+=int(q['difficulty']=='hard')
    self.reply({'categories':counts});return
   with lock:
    if action=='display':
     r=rooms.get(code);assert r and not r.get('solo'),'الغرفة غير موجودة';advance(r);self.reply({'room':code,'state':projection.view(r)});return
    if action=='create' and d.get('daily') is True:
     assert d.get('solo') is True and d.get('mode')=='rare','التحدي اليومي فردي للجواب النادر فقط'
     device=d.get('soloDevice','')
     assert isinstance(device,str) and re.fullmatch(r'[a-fA-F0-9]{32,64}',device),'يلزم معرّف المتصفح للتحدي اليومي'
     device_hash=hashlib.sha256(device.lower().encode()).hexdigest()[:24]
     day=rare.today()
     existing=next(((c,r) for c,r in rooms.items() if r.get('dailyDate')==day and r.get('soloHistory')==device_hash),None)
     if existing:
      # Same anonymous browser resumes its daily result or running attempt;
      # never reveal another device's result or introduce another daily room.
      code,r=existing;t=r['host'];action='state'
     else:
      d.update(rounds=rare.DAILY_ROUNDS,seconds=rare.DAILY_SECONDS,categories=[],categoryPolicy='fixed',difficulty='hard')
    if action=='create':
     private=d.get('solo') is True
     if private:name=name or 'أنا'
     assert name,'اكتب اسمك'
     for old in list(rooms):
      if time.time()-rooms[old].get('lastSeen',time.time())>86400:del rooms[old]
     assert len(rooms)<9000,'الغرف ممتلئة، حاول لاحقاً'
     code='SOLO-'+secrets.token_hex(16).upper() if private else str(secrets.choice([i for i in range(1000,10000) if str(i) not in rooms]))
     t=secrets.token_urlsafe(24);mode=d.get('mode');
     if mode=='rare':d.setdefault('seconds',rare.DAILY_SECONDS);d.setdefault('rounds',rare.DAILY_ROUNDS)
     mode='auto' if private and mode=='human' else mode;assert mode in ('human','auto','undercover','bara','falcon','rare','league',*quiz.MODES);assert not private or mode in solo.MODES,'الدوري للعب الجماعي فقط';r=dict(host=t,hostName=name,mode=mode,players={},phase='lobby',round=0,deadline=0,void=False,seconds=max(10,min(60,int(d.get('seconds',30)))),answers={},leaderAnswer='',deck=deck(),maxRounds=max(1,min(100,int(d.get('rounds',10)))),oddCounts={},penalties=[] )
     difficulty.setup(r,d.get('difficulty',difficulty.DEFAULT))
     if mode in ('auto','undercover','bara','falcon','rare','league',*quiz.MODES):r['players'][t]=dict(id=t,name=name,alive=True,out=0,score=0)
     if private:
      device=d.get('soloDevice','');device=device.lower() if isinstance(device,str) and re.fullmatch(r'[a-fA-F0-9]{32,64}',device) else secrets.token_hex(16)
      r.update(solo=True,soloHistory=hashlib.sha256(device.encode()).hexdigest()[:24])
      if d.get('daily') is True:r['dailyDate']=day
      if mode in ('undercover','bara'):assert r['maxRounds']<= (12 if mode=='undercover' else 20),'عدد الجولات أكبر من بنك التدريب'
      solo.install(r)
     if mode in quiz.MODES:quiz.setup(r,d)
     elif mode=='rare':rare.setup(r,d)
     elif mode=='falcon':falcon.setup(r,d)
     elif mode=='league':
      r['league']=league.validate(d);r['league']['names']={t:name};league.configure(r)
     if private:start_solo(r,t)
     rooms[code]=r
    else:
     r=rooms.get(code);assert r,'الغرفة غير موجودة'
     if r.get('solo'):assert t==r['host'] and action not in ('join','kick','penalty','undoPenalty','withdraw','leagueNext','leagueSkip'),'تحدٍ فردي خاص'
     advance(r)
     if action=='join':
      assert name,'اكتب اسمك'
      key=lambda x:' '.join(x.casefold().split())
      existing=next((k for k,p in r['players'].items() if key(p['name'])==key(name)),None)
      if key(r.get('hostName',''))==key(name):existing=r['host']
      if existing:t=existing
      else:
       l=r.get('league')
       limit=min(league.MAXIMUM[m] for m in l['games']) if l else (quiz.MAXIMUM[r['mode']] if r['mode'] in quiz.MODES else falcon.MAXIMUM if r['mode']=='falcon' else rare.MAXIMUM if r['mode']=='rare' else 100)
       assert len(r['players'])<limit,'الغرفة ممتلئة'
       assert not (l and l['index'] in l['results'] and l['index']==len(l['games'])-1),'انتهى الدوري'
       t=secrets.token_urlsafe(24);r['players'][t]=dict(id=t,name=name,alive=True,out=0,score=0,waiting=r['phase'] not in (('lobby',) if r['mode'] in (*quiz.MODES,'falcon','rare') else ('lobby','result')))
       if l:
        l['names'][t]=name
        if l['roster'] is not None:r['players'][t].update(alive=False,waiting=True,leagueWaiting=True)

     else:
      assert t==r['host'] or t in r['players'],'غير مصرح'
      l=r.get('league')
      if l and action!='state':
       assert l['index'] not in l['results'],'تم اعتماد النتيجة'
       assert t not in l['withdrawn'],'لقد انسحبت من الدوري'
       if action=='leagueNext':
        assert t==r['host'],'للقائد فقط';assert d.get('stage')==l['index'],'نتيجة مرحلة مختلفة';league.next_game(r);action='state'
       elif action=='leagueSkip':
        assert t==r['host'],'للقائد فقط';assert d.get('stage')==l['index'],'مرحلة مختلفة';league.skip_game(r);action='state'
       elif action=='withdraw':
        assert t!=r['host'],'لا يمكن للقائد الانسحاب';assert t in r['players'],'غير مصرح'
        l['withdrawn'].add(t)
        # Keep active turn state intact until the timed round ends.
        if r['phase'] in ('lobby','result','category','finished'):r['players'][t]['alive']=False
        action='state'
       elif action=='next' and t==r['host'] and r['phase'] in ('lobby','result'):
        for k in l['withdrawn']:r['players'][k]['alive']=False
        if l['roster'] is None:
         minimum=max(league.MINIMUM[m] for m in l['games'][l['index']:])
         assert sum(p['alive'] for p in r['players'].values())>=minimum,f'تحتاج {minimum} لاعبين على الأقل للدوري'
      start_stage=bool(l and l['roster'] is None and action=='next' and t==r['host'] and r['phase']=='lobby')
      kick_id=list(r['players'])[int(d['player'])] if l and action=='kick' and str(d.get('player','')).isdigit() and int(d['player'])<len(r['players']) else None
      if r['mode'] not in (*quiz.MODES,'falcon','rare') and action=='next' and t==r['host'] and r['phase'] in ('lobby','result'):
       for p in r['players'].values():
        if not p.get('leagueWaiting'):p['waiting']=False
      if action in ('answer','confirmAnswer','vote','guess') and t in r['players']:assert not r['players'][t].get('waiting'),'انتظر الجولة التالية'
      if action=='reuseOld':
       assert t==r['host'] and r.get('inventoryPrompt') and r.get('pendingInventory'),'لا يوجد طلب إعادة معلق'
       pending=r['pendingInventory'];action=pending['action'];d=dict(d,category=pending.get('category'));r['reuseApproved']=True
      if action in ('next','chooseCategory'):
       # Reset prior notices only on a new explicit request (not polling).
       r.pop('inventoryNotice',None)
      engine={'rare':rare,'falcon':falcon,'closest':quiz,'compose':quiz,'bara':b,'undercover':u}.get(r['mode'])
      started=True
      if engine:started=guarded(r,t,action,d,lambda:engine.action(r,t,action,d))
      elif action=='next':started=guarded(r,t,action,d,lambda:start_elimination(r,t))
      elif action=='answer':
       assert r['phase']=='play','انتهت الجولة';a=str(d.get('answer','')).strip()[:100];assert a,'اكتب إجابة'
       if t==r['host'] and r['mode']=='human':assert valid_word(a),'إجابة القائد يجب أن تكون كلمة واحدة';assert not r['leaderAnswer'],'تم الإرسال';r['leaderAnswer']=a
       else:assert r['players'][t]['alive'] and t not in r['answers'],'لا يمكن الإرسال';r['answers'][t]=a
      elif action=='kick':
       assert t==r['host'],'غير مصرح';assert r['phase']!='finished','انتهت اللعبة';idx=int(d.get('player',-1));players=list(r['players'].values());assert 0<=idx<len(players),'لاعب غير موجود';p=players[idx];assert p['id']!=t and p['alive'],'لا يمكن طرد اللاعب';p['alive']=False;p['out']=r['round'];p['reason']='استبعاد بقرار القائد';
       if r['phase']!='lobby' and sum(x['alive'] for x in players)<=1:r['phase']='finished'
      elif action!='state':raise ValueError('طلب غير معروف')
      if start_stage and started:league.freeze_roster(r)
      elif l and l['roster'] is None and started and action in ('next','chooseCategory') and r['phase'] in ('category','play'):league.freeze_roster(r)
      if kick_id and not r['players'][kick_id]['alive']:l['withdrawn'].add(kick_id)
    r['lastSeen']=time.time()
    solo.drive(r,advance)
    v=view(r,t);v['difficultyPreference']=r['difficultyPreference'];v['serverNow']=time.time();
    if r.get('solo'):v.update(solo=True,virtualCount=solo.BOT_COUNTS[r['mode']],soloScore=quiz.score(r['players'][t]['score']),soloMaxRounds=r['maxRounds'])
    if 'league' in r:v['league']=league.view(r)
    for key in ('inventoryNotice','inventoryPrompt','availableCounts'):
     if key in r:v[key]=r[key]
     # never expose authentication tokens of other players
    ids={p['id']:str(i) for i,p in enumerate(v['players'])};v['players']=[dict(p,id=ids[p['id']]) for p in v['players']];v['me']=ids.get(t,'host');
    if 'answers' in v:v['answers']={ids[k]:a for k,a in v['answers'].items()}
    self.reply(dict(room=code,token=t,state=v))
  except HistoryUnavailable as e:self.reply({'error':str(e),'code':'history_unavailable'},503)
  except Exception as e:self.reply({'error':str(e) or 'طلب غير صالح'},400)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),H).serve_forever()


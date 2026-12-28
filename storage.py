import os,json,time,random,sqlite3,urllib.request
URL=os.getenv('GAME_SHEETS_URL',''); SECRET=os.getenv('GAME_SHEETS_SECRET','')
def reserve(candidates):
 if URL or SECRET:
  if not URL or not SECRET: raise ValueError('إعداد التخزين غير مكتمل')
  req=urllib.request.Request(URL,data=json.dumps({'secret':SECRET,'candidates':candidates}).encode(),headers={'Content-Type':'application/json'})
  try:
   with urllib.request.urlopen(req,timeout=25) as response: result=json.load(response)
  except Exception: raise ValueError('تعذر الاتصال بسجل الأسئلة، حاول لاحقاً')
  if not result.get('ok'): raise ValueError(result.get('error','تعذر حجز السؤال'))
  return result['id']
 db=sqlite3.connect(os.getenv('QUESTION_DB','/tmp/question-history.sqlite3'))
 try:
  with db:
   db.execute('BEGIN IMMEDIATE');db.execute('CREATE TABLE IF NOT EXISTS weekly_v31 (key TEXT PRIMARY KEY, used REAL)');now=time.time();db.execute('DELETE FROM weekly_v31 WHERE used<=?',(now-604800,));used={x[0] for x in db.execute('SELECT key FROM weekly_v31')}
   for c in candidates:
    if not used.intersection(c['keys']):
     db.executemany('INSERT INTO weekly_v31 VALUES (?,?)',[(k,now) for k in c['keys']]);return c['id']
   raise ValueError('انتهت الأسئلة المتاحة لهذا الأسبوع')
 finally: db.close()

def scoped_candidates(room,candidates):
 # Individual practice uses a separate anonymous-device history namespace;
 # the existing seven-day multiplayer keys and Apps Script contract stay intact.
 if not room.get('solo'):return candidates
 prefix='solo:'+room['soloHistory']+':'
 return [dict(c,keys=[prefix+k for k in c['keys']]) for c in candidates]

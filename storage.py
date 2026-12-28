"""Transactional shared question history; no identity or answer submissions stored.
V2 adds authenticated availability reads and explicit least-recently-used reserve.
Existing keys and the two-column Apps Script schema remain unchanged.
"""
import os,json,time,sqlite3,urllib.request
WEEK=604800
class Exhausted(ValueError):pass
class HistoryUnavailable(ValueError):pass

def remote():
    url=os.getenv('GAME_SHEETS_URL','');secret=os.getenv('GAME_SHEETS_SECRET','')
    if bool(url)!=bool(secret):raise HistoryUnavailable('إعداد سجل الأسئلة غير مكتمل')
    return url,secret

def rpc(payload):
    url,secret=remote()
    req=urllib.request.Request(url,data=json.dumps(dict(payload,secret=secret,protocol=2)).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=25) as response: result=json.load(response)
    except Exception:raise HistoryUnavailable('تعذر الاتصال بسجل الأسئلة، حاول لاحقاً')
    if not isinstance(result,dict) or result.get('protocol')!=2:
        raise HistoryUnavailable('سجل الأسئلة يحتاج تحديث البروتوكول الآمن قبل اللعب')
    if not result.get('ok'):
        if result.get('code')=='exhausted':raise Exhausted('لا أسئلة جديدة في الخيارات الحالية')
        raise HistoryUnavailable('تعذر قراءة أو حفظ سجل الأسئلة، حاول لاحقاً')
    return result

def connect():
    try:
        db=sqlite3.connect(os.getenv('QUESTION_DB','/tmp/question-history.sqlite3'),timeout=20)
        db.execute('CREATE TABLE IF NOT EXISTS weekly_v31 (key TEXT PRIMARY KEY, used REAL)')
        return db
    except sqlite3.Error:raise HistoryUnavailable('تعذر فتح سجل الأسئلة المحلي')

def keys_for(candidates):
    return list(dict.fromkeys(k for c in candidates for k in c['keys']))

def availability(candidates):
    """Latest known use in seconds, no mutations. Return only requested content keys."""
    keys=keys_for(candidates)
    if not keys:return {}
    if remote()[0]:
        result=rpc(dict(op='availability',keys=keys))
        used=result.get('used')
        if not isinstance(used,dict):raise HistoryUnavailable('استجابة سجل الأسئلة غير صالحة')
        allowed=set(keys)
        try:return {k:float(v)/1000 for k,v in used.items() if k in allowed and 0<float(v)<1e14}
        except (TypeError,ValueError):raise HistoryUnavailable('استجابة سجل الأسئلة غير صالحة')
    db=connect()
    try:
        rows=dict(db.execute('SELECT key,used FROM weekly_v31'))
        return {k:rows[k] for k in keys if k in rows}
    except sqlite3.Error:raise HistoryUnavailable('تعذر قراءة سجل الأسئلة المحلي')
    finally:db.close()

def last_use(c,used):
    return max((used.get(k,0) for k in c['keys']),default=0)

def fresh(c,used,now=None):
    return last_use(c,used)<=(time.time() if now is None else now)-WEEK

def reserve(candidates,allow_old=False):
    if not candidates:raise Exhausted('لا أسئلة متاحة في هذه المباراة')
    if remote()[0]:
        result=rpc(dict(op='reserve',candidates=candidates,allowOld=bool(allow_old)))
        return result['id']
    db=connect()
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            now=time.time();used=dict(db.execute('SELECT key,used FROM weekly_v31'))
            fresh_candidates=[c for c in candidates if fresh(c,used,now)]
            permitted=fresh_candidates or (candidates if allow_old else [])
            if not permitted:raise Exhausted('لا أسئلة جديدة في الخيارات الحالية')
            # Candidate order resolves ties (difficulty, family, category mix).
            chosen=min(permitted,key=lambda c:last_use(c,used))
            db.executemany('INSERT INTO weekly_v31(key,used) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET used=excluded.used',[(k,now) for k in chosen['keys']])
            return chosen['id']
    except sqlite3.Error:raise HistoryUnavailable('تعذر حفظ سجل الأسئلة المحلي')
    finally:db.close()

def scoped_candidates(room,candidates):
    if not room.get('solo'):return candidates
    prefix='solo:'+room['soloHistory']+':'
    return [dict(c,keys=[prefix+k for k in c['keys']]) for c in candidates]

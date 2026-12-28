"""Availability-aware round selection and match-local exclusions.
A repeat permission never overrides match-local uniqueness.
"""
import random, time
from collections import Counter
import difficulty
from storage import availability,reserve,scoped_candidates,fresh,last_use,Exhausted,HistoryUnavailable

class ConsentRequired(ValueError):pass
class MatchExhausted(ValueError):pass

def candidates(r,pool,keyfn):
    seen=r.get('matchKeys',set())
    local=[q for q in pool if not seen.intersection(keyfn(q))]
    cs=[dict(id=i,keys=list(dict.fromkeys(keyfn(q)))) for i,q in enumerate(local)]
    return local,scoped_candidates(r,cs)

def scope(r,pool,keyfn,selected=None):
    local,cs=candidates(r,pool,keyfn)
    if not local:raise MatchExhausted('انتهت المواضيع الفريدة في المباراة')
    used=availability(cs)
    fresh_pairs=[(q,c) for q,c in zip(local,cs) if fresh(c,used)]
    old_pairs=list(zip(local,cs))
    groups=fresh_pairs or (old_pairs if r.get('reuseApproved') else [])
    if not groups:
        raise ConsentRequired('نفدت جميع الأسئلة الجديدة خلال الأسبوع. هل تسمح بإعادة أقدم سؤال لم يظهر في هذه المباراة؟')
    # Hard final when feasible; if weekly inventory has no hard but other fresh
    # content exists, show downgrade notice rather than repeat without consent.
    hard=[(q,c) for q,c in groups if q['difficulty']=='hard']
    if difficulty.final_round(r) and hard:groups=hard
    elif difficulty.final_round(r):r['inventoryNotice']='لا توجد أسئلة صعبة جديدة؛ سنختار أقرب مستوى متاح.'
    elif sum(q['difficulty']=='hard' for q,c in groups)==1 and len(groups)>1:
        groups=[(q,c) for q,c in groups if q['difficulty']!='hard']
    selected=set(selected or [])
    preferred=[(q,c) for q,c in groups if not selected or q.get('category') in selected]
    if preferred and fresh_pairs:groups=preferred
    elif selected and fresh_pairs:r['inventoryNotice']='لا يوجد محتوى مناسب جديد في الفئات المختارة لهذه الجولة؛ تم توسيع الخيارات إلى فئات متاحة.'
    r['inventoryUsingOld']=not bool(fresh_pairs)
    if not fresh_pairs:r['inventoryNotice']='بموافقتك: إعادة أقدم محتوى في السجل، دون تكرار داخل المباراة.'
    return groups

def offer(r,pool,keyfn,selected=None):
    r.pop('inventoryNotice',None)
    pairs=scope(r,pool,keyfn,selected)
    counts=Counter(q.get('category','عام') for q,c in pairs)
    r['availableCategories']=list(counts)
    r['availableCounts']=dict(counts)
    r.pop('inventoryPrompt',None);r.pop('pendingInventory',None)
    return list(counts)

def choose(r,pool,keyfn,selected=None,category=None,ordered=None):
    # Re-read for stale category choices and concurrent rooms. Retry once on a
    # real reservation race, never turn a connectivity error into exhaustion.
    for retry in range(2):
        pairs=scope(r,pool,keyfn,selected)
        if category is not None and not r.get('inventoryUsingOld'):
            chosen=[(q,c) for q,c in pairs if q.get('category')==category]
            if chosen:pairs=chosen
            else:r['inventoryNotice']='نفدت الفئة قبل الحجز؛ تم اختيار محتوى جديد من فئة متاحة.'
        # Keep difficulty and diversity ordering for equal timestamps.
        if ordered:
            ranks={id(q):i for i,q in enumerate(ordered)}
            pairs.sort(key=lambda pair:ranks.get(id(pair[0]),len(ranks)))
        else:
            random.shuffle(pairs)
            target=difficulty.target(r)
            pairs.sort(key=lambda pair:(abs(difficulty.LEVELS.index(pair[0]['difficulty'])-difficulty.LEVELS.index(target)),pair[0].get('category')==r.get('lastCategory')))
        try:
            selected_id=reserve([c for q,c in pairs],allow_old=bool(r.get('reuseApproved') and r.get('inventoryUsingOld')))
        except Exhausted:
            if retry==0:continue
            raise HistoryUnavailable('تغير المخزون أثناء الحجز المتزامن؛ أعد المحاولة للتحقق من البدائل.')
        q=next(q for q,c in pairs if c['id']==selected_id)
        r.setdefault('matchKeys',set()).update(keyfn(q))
        r.pop('reuseApproved',None);r.pop('inventoryPrompt',None);r.pop('pendingInventory',None)
        r.pop('availableCategories',None);r.pop('availableCounts',None)
        # difficulty.selected consumes a queue except final.
        return difficulty.selected(r,q)
    raise AssertionError('invalid reservation')

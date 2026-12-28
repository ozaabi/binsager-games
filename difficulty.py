"""Shared question difficulty preference for every game."""
import random

LEVELS = ('easy', 'medium', 'hard')
DEFAULT = 'hard'
FIXED_ROUNDS = ('undercover', 'bara', 'closest', 'compose', 'falcon', 'rare')

def setup(room, preference=DEFAULT):
    assert preference in LEVELS, 'مستوى الصعوبة غير صالح'
    room['difficultyPreference'] = preference
    room['difficultyQueue'] = []

def final_round(room):
    return room['mode'] in FIXED_ROUNDS and room['round'] + 1 == room['maxRounds']

def target(room):
    if final_round(room):
        return 'hard'
    if 'difficultyQueue' not in room:
        setup(room, room.get('difficultyPreference', DEFAULT))
    queue = room['difficultyQueue']
    if not queue:
        chosen = room['difficultyPreference']
        queue.extend([chosen] * 8 + [v for v in LEVELS if v != chosen])
        random.shuffle(queue)
    return queue[0]

def prioritize(room, pool):
    """Preserve the existing diversity ordering within each difficulty."""
    desired = target(room)
    if final_round(room):
        pool = [q for q in pool if q['difficulty'] == 'hard']
        assert pool, 'لا توجد أسئلة صعبة متاحة للجولة الأخيرة في التصنيفات المختارة'
    return sorted(pool, key=lambda q: (abs(LEVELS.index(q['difficulty'])-LEVELS.index(desired))))

def selected(room, question):
    if not final_round(room):
        room['difficultyQueue'].pop(0)
    room['questionDifficulty'] = question['difficulty']
    return question

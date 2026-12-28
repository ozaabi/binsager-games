import os, tempfile, unittest, time, json, threading
from fractions import Fraction
from unittest.mock import patch
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import quiz, server, difficulty, undercover, bara
from collections import Counter

def game(mode='closest',rounds=2,players=4):
    r=dict(host='p0',mode=mode,players={f'p{i}':dict(id=f'p{i}',name=f'Player {i}',alive=True,score=0) for i in range(players)},phase='lobby',round=0,maxRounds=rounds,answers={},deadline=0)
    quiz.setup(r,{'seconds':30 if mode=='closest' else 45,'voteSeconds':30})
    return r
C=dict(answer='100',text='Example numerical prompt',category='رياضة',difficulty='easy',unit='م',explanation='100',source='https://example.org',id='c',family='a')
F=dict(answer='القاهرة',text='ما عاصمة مصر؟',category='جغرافيا',difficulty='easy',explanation='القاهرة',source='https://example.org',id='f',family='a',fakes=['الرياض','الرباط','بغداد','بيروت','مسقط'],aliases=['Cairo'])
def start(r,q):
    with patch.object(quiz,'pick',return_value=q):quiz.action(r,'p0','next',{})
def ans(r,p,v):
    quiz.action(r,p,'answer',{'answer':str(v)})
class QuizTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{'QUESTION_DB':self.temp.name+'/history.db'})
        self.env.start()
    def tearDown(self):
        self.env.stop();self.temp.cleanup()

    def test_bank(self):
        for m,bank in quiz.BANK.items():
            self.assertGreaterEqual(len(bank),1000)
            self.assertEqual(len(set(q["text"] for q in bank)),len(bank))
            for q in bank:
                self.assertTrue(q['explanation'])
                if m=='closest':quiz.number(q['answer'])
                else:
                    r=game('compose');start(r,q);quiz.prepare_discussion(r)
                    self.assertGreaterEqual(len(r['options']),4,q['text'])
                    self.assertEqual(sum(o['correct'] for o in r['options']),1)
                    self.assertFalse(any(quiz.is_correct(q,o['text']) for o in r['options'] if not o['correct']))
    def test_closest(self):
        r=game();start(r,C)
        quiz.action(r,'p0','risk',{'enabled':True})
        for k,v in [('p0',100),('p1',99),('p2',101),('p3',150)]:ans(r,k,v)
        quiz.advance(r)
        self.assertEqual(r['phase'],'result')
        self.assertEqual([r['players'][k]['score'] for k in r['players']],[10,2,2,0])
        self.assertEqual(r['details']['p1']['rank'],2)
        self.assertEqual(r['details']['p3']['rank'],4)
        start(r,C)
        with self.assertRaises(AssertionError):quiz.action(r,'p0','risk',{'enabled':True})
        quiz.action(r,'p3','risk',{'enabled':True})
        for k,v in [('p0',100),('p1',98),('p2',102),('p3',190)]:ans(r,k,v)
        quiz.advance(r);self.assertEqual(r['phase'],'finished')
        self.assertEqual([r['players'][k]['score'] for k in r['players']],[20,6,6,-4])
    def test_risk_timeout_and_pause(self):
        r=game(rounds=1,players=2);start(r,C)
        quiz.action(r,'p1','risk',{'enabled':True});quiz.action(r,'p0','pause',{})
        with self.assertRaises(AssertionError):ans(r,'p1',100)
        r['deadline']=time.time()-5;quiz.advance(r);self.assertEqual(r['phase'],'play')
        quiz.action(r,'p0','resume',{});ans(r,'p0','١٠٠');r['deadline']=time.time()-1;quiz.advance(r)
        self.assertEqual(r['players']['p1']['score'],-4);self.assertEqual(r['players']['p0']['score'],10)
    def test_composing(self):
        r=game('compose',rounds=1);start(r,F)
        for answer in ['القاهره','قاهرة','Cairo','القاهرر']:
            with self.assertRaises(AssertionError):ans(r,'p0',answer)
        with self.assertRaises(AssertionError):ans(r,'p0','واحد اثنين ثلاثة أربعة خمسة ستة سبعة ثمانية تسعة عشرة احدعشر')
        ans(r,'p0','الإسكندرية');ans(r,'p1','اسكندريه');ans(r,'p2','الأقصر')
        r['deadline']=time.time()-1;quiz.advance(r);self.assertEqual(r['phase'],'discussion');self.assertEqual(r['deadline'],0)
        opts=r['options'];same=next(o for o in opts if len(o['authors'])==2);correct=next(o for o in opts if o['correct']);fake=next(o for o in opts if not o['correct'] and not o['authors'])
        for k in r['players']:
            v=quiz.view(r,k)
            self.assertNotIn('correct',v);self.assertNotIn('answers',v)
            self.assertTrue(all('correct' not in o and 'authors' not in o for o in v['options']))
        with self.assertRaises(AssertionError):quiz.action(r,'p1','startvote',{})
        with self.assertRaises(AssertionError):quiz.action(r,'p0','vote',{'option':correct['id']})
        quiz.advance(r);self.assertEqual(r['phase'],'discussion')
        quiz.action(r,'p0','startvote',{});self.assertEqual(r['phase'],'vote');self.assertAlmostEqual(r['deadline'],time.time()+30,delta=1);self.assertIs(r['options'],opts)
        with self.assertRaises(AssertionError):quiz.action(r,'p0','vote',{'option':same['id']})
        for k,v in [('p0',correct),('p1',fake),('p2',same),('p3',same)]:quiz.action(r,k,'vote',{'option':v['id']})
        quiz.advance(r);self.assertEqual(r['phase'],'finished')
        self.assertEqual([r['players'][k]['score'] for k in r['players']],[6,2,0,0])
        quiz.action(r,'p0','penalty',{'player':1});self.assertEqual(r['players']['p1']['score'],-2)
        quiz.action(r,'p0','undoPenalty',{'player':1});self.assertEqual(r['players']['p1']['score'],2)
    def test_exact_risk_final(self):
        r=game(rounds=1,players=2);start(r,C);quiz.action(r,'p0','risk',{'enabled':True});ans(r,'p0',100);ans(r,'p1',101);quiz.advance(r)
        self.assertEqual(r['players']['p0']['score'],20)
    def test_weekly_reservation(self):
        from storage import reserve
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'QUESTION_DB':d+'/test.db'}):
            candidates=[{'id':1,'keys':['prompt:one']},{'id':2,'keys':['prompt:two']}]
            self.assertEqual(reserve(candidates),1);self.assertEqual(reserve(candidates),2)
            with self.assertRaises(ValueError):reserve(candidates)
    def test_difficulty_distribution(self):
        for mode in ('human','auto','undercover','bara','closest','compose'):
            for preferred in difficulty.LEVELS:
                r=dict(mode=mode,round=0,maxRounds=11)
                difficulty.setup(r,preferred)
                levels=[]
                for i in range(11):
                    r['round']=i
                    pool=[{'difficulty':v} for v in difficulty.LEVELS]
                    result=difficulty.prioritize(r,pool)
                    q=difficulty.selected(r,result[0]);levels.append(q['difficulty'])
                self.assertEqual(Counter(levels[:10]),Counter({v:8 if v==preferred else 1 for v in difficulty.LEVELS}))
                if mode in difficulty.FIXED_ROUNDS:self.assertEqual(levels[-1],'hard')
    def test_actual_selection_and_final(self):
        for mode in ('human','auto','undercover','bara','closest','compose'):
            if mode in quiz.MODES:r=game(mode,rounds=11)
            else:r=dict(mode=mode,round=0,maxRounds=11,category=None)
            for preferred in difficulty.LEVELS:
                difficulty.setup(r,preferred);r['round']=0
                selected_levels=[]
                for i in range(11):
                    r['round']=i
                    if mode in quiz.MODES:
                        r['seen']=set()
                        with patch.object(quiz,'reserve',side_effect=lambda c:c[0]['id']):q=quiz.pick(r)
                    elif mode=='undercover':
                        with patch.object(undercover,'reserve',side_effect=lambda c:c[0]['id']):q=undercover.choose(r)
                    elif mode=='bara':
                        pool=difficulty.prioritize(r,bara.WORDS);q=difficulty.selected(r,pool[0])
                    else:
                        pool=difficulty.prioritize(r,server.deck()[::-1]);q=difficulty.selected(r,pool[0])
                    selected_levels.append(q['difficulty'])
                self.assertEqual(Counter(selected_levels[:10]),Counter({v:8 if v==preferred else 1 for v in difficulty.LEVELS}))
                if mode in difficulty.FIXED_ROUNDS:self.assertEqual(selected_levels[-1],'hard')
    def test_final_never_falls_back(self):
        r=dict(mode='compose',round=0,maxRounds=1);difficulty.setup(r,'easy')
        with self.assertRaises(AssertionError):difficulty.prioritize(r,[{'difficulty':'easy'}])
        self.assertEqual(difficulty.prioritize(r,[{'difficulty':'easy'},{'difficulty':'hard'}]),[{'difficulty':'hard'}])
    def test_category_turns_and_culture(self):
        for mode in quiz.MODES:
            for rounds,players in [(2,4),(4,4),(7,4)]:
                r=game(mode,rounds=rounds,players=players)
                quiz.setup(r,{'categoryPolicy':'players','seconds':30})
                chosen=[]
                for rnd in range(rounds):
                    with patch.object(quiz,'reserve',side_effect=lambda c:c[0]['id']):
                        quiz.action(r,'p0','next',{})
                        self.assertEqual(r['phase'],'category')
                        self.assertEqual(r['deadline'],0)
                        self.assertEqual(r['round'],rnd)
                        chooser=r['categoryChooser']
                        chosen.append(chooser)
                        v=quiz.view(r,chooser)
                        self.assertEqual(v['categoryChooser'],str(list(r['players']).index(chooser)))
                        self.assertIn('إسلاميات',v['categoryOptions'])
                        outsider=next(x for x in r['players'] if x not in ('p0',chooser))
                        with self.assertRaises(AssertionError):
                            quiz.action(r,outsider,'chooseCategory',{'category':'إسلاميات'})
                        quiz.action(r,chooser,'chooseCategory',{'category':'إسلاميات'})
                        self.assertEqual(r['phase'],'play')
                        self.assertEqual(r['question']['category'],'إسلاميات')
                        if rnd+1==rounds:self.assertEqual(r['question']['difficulty'],'hard')
                        r['phase']='result' if rnd+1<rounds else 'finished'
                if rounds<players:self.assertEqual(chosen,['p0']*rounds)
                else:self.assertEqual(len(set(chosen[:players])),players)
            r=game(mode,rounds=1,players=4)
            self.assertNotIn('ذكاء وحساب',r['categories'])
            quiz.setup(r,{'categories':['ذكاء وحساب'],'seconds':30})
            with patch.object(quiz,'reserve',side_effect=lambda c:c[0]['id']):quiz.start(r)
            self.assertEqual(r['question']['category'],'ذكاء وحساب')
            self.assertEqual(r['question']['difficulty'],'hard')

    def test_http_all_modes(self):
        http=ThreadingHTTPServer(('127.0.0.1',0),server.H)
        thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
        port=http.server_port
        def req(a,**kw):
            c=HTTPConnection('127.0.0.1',port,timeout=5);c.request('POST','/api',json.dumps(dict(action=a,**kw)),{'Content-Type':'application/json'});r=c.getresponse();d=json.loads(r.read());c.close();self.assertEqual(r.status,200,d);return d
        try:
            used=set()
            with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'QUESTION_DB':d+'/test.db'}):
                for mode in ('human','auto','undercover','bara','closest','compose'):
                    h=req('create',name='Host',mode=mode,seconds=30,rounds=2,difficulty='easy')
                    code=h['room'];self.assertRegex(code,r'^[1-9][0-9]{3}$');self.assertNotIn(code,used);used.add(code)
                    p=req('join',room=code,name='Player1');p2=req('join',room=code,name='Player2')
                    v=req('next',room=code,token=h['token'])['state'];self.assertEqual(v['phase'],'play');self.assertEqual(v['difficultyPreference'],'easy')
                    p3=req('join',room=code,name='Player3');self.assertTrue(next(x for x in p3['state']['players'] if x['name']=='Player3')['waiting'])
                    again=req('join',room=code,name='player1');self.assertEqual(again['token'],p['token'])
                    self.assertFalse(any(x['id']==p['token'] for x in v['players']))
        finally:http.shutdown();http.server_close()
if __name__=='__main__':unittest.main()

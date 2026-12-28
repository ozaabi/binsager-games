"""Isolated end-to-end HTTP tests, exercising authentic existing game engines."""
import unittest, os, tempfile, time, json, threading, re
from fractions import Fraction
from unittest.mock import patch
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import server, falcon, league, quiz, difficulty, projection, rare, solo, solo_bank

class Quiet(server.H):
    def log_message(self,*a):pass

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
        threading.Thread(target=cls.http.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):cls.http.shutdown();cls.http.server_close()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'QUESTION_DB':self.temp.name+'/history.db'})
        self.env.start();server.rooms.clear()
    def tearDown(self):self.env.stop();self.temp.cleanup()
    def req(self,action,room='',token='',status=200,**data):
        c=HTTPConnection('127.0.0.1',self.http.server_port,timeout=5)
        c.request('POST','/api',json.dumps(dict(action=action,room=room,token=token,**data)),{'Content-Type':'application/json'})
        res=c.getresponse();d=json.loads(res.read());c.close();self.assertEqual(res.status,status,d);return d
    def get(self,path,status=200):
        c=HTTPConnection('127.0.0.1',self.http.server_port,timeout=5);c.request('GET',path);res=c.getresponse();data=res.read();self.assertEqual(res.status,status);c.close();return data
    def make(self,mode,n=4,rounds=1,**kw):
        h=self.req('create',name='H',mode=mode,seconds=30,rounds=rounds,**kw);room=h['room'];tokens=[h['token']]
        for i in range(1,n):tokens.append(self.req('join',room,name=f'P{i}')['token'])
        self.assertRegex(room,r'^\d{4}$');return room,tokens,server.rooms[room]
    def state(self,room,t):return self.req('state',room,t)['state']
    def display(self,room):return self.req('display',room)['state']
    def expire(self,r):
        with server.lock:r['deadline']=time.time()-1
    def start(self,room,t):
        return self.req('next',room,t)['state']
    def assert_private(self,v,*keys):
        for k in keys:self.assertNotIn(k,v)
    def complete(self,room,ts,r):
        mode=r['mode'];h=ts[0];v=self.start(room,h)
        if v['phase']=='category':v=self.req('chooseCategory',room,h,category=v['categoryOptions'][0])['state']
        self.assertEqual(v['phase'],'play')
        for t in ts:
            self.assertEqual(self.state(room,t)['round'],v['round'])
            self.assertEqual(self.state(room,t)['deadline'],v['deadline'])
        display=self.display(room)
        self.assert_private(display,'correct','answers','odd','major','minor','leaderAnswer','token','source')
        if mode=='falcon':
            self.assertTrue(display['image'])
            for t in ts:self.req('answer',room,t,answer=r['question']['answer'])
            self.assertEqual(r['phase'],'play');self.expire(r)
        elif mode=='rare':
            for i,t in enumerate(ts):self.req('answer',room,t,answer=r['question']['answers'][i%len(r['question']['answers'])]['name'])
            self.assertEqual(r['phase'],'play');self.expire(r)
        elif mode=='closest':
            for i,t in enumerate(ts): self.req('answer',room,t,answer=str(i+1))
        elif mode=='compose':
            for i,t in enumerate(ts):self.req('answer',room,t,answer=['بسكويت','فراشة','مروحة','خشب'][i])
            self.assertEqual(r['phase'],'discussion')
            a=self.display(room);self.assertTrue(a['options']);self.assert_private(a,'correct','authors','votes')
            self.req('startvote',room,h);o=next(o['id'] for o in r['options'] if o['correct'])
            for t in ts:self.req('vote',room,t,option=o)
        elif mode=='undercover':
            for i,t in enumerate(ts):self.req('answer',room,t,answer=['تمر','موز','برتقال','فراولة'][i])
            self.assertEqual(r['phase'],'discussion'); self.req('startvote',room,h)
            odd=r['odd'];idx=str(ts.index(odd))
            for t in ts:self.req('vote',room,t,player=idx if t!=odd else str((ts.index(t)+1)%len(ts)))
        elif mode=='bara':
            for i in range(len(ts)):
                t=r['order'][r['turn']]; secret=r['pair']['b' if t==r['odd'] else 'a']
                clue=next(x for x in ['محراث','هاتف','سفينة','مصباح','منارة','قرطاس','مفاتيح'] if x not in r['answers'].values() and server.norm(x)!=server.norm(secret))
                self.req('answer',room,t,answer=clue)
            self.assertEqual(r['phase'],'discussion'); self.req('startvote',room,h)
            odd=r['odd'];idx=str(ts.index(odd))
            for t in ts:self.req('vote',room,t,player=idx if t!=odd else str((ts.index(t)+1)%len(ts)))
            if r['phase']=='guess':self.req('guess',room,odd,answer=r['pair']['a'])
        elif mode in ('auto','human'):
            if mode=='human':self.req('answer',room,h,answer='مروحة')
            # Force all but one out via duplicate guesses; choose survivor not matching leader.
            players=ts if mode=='auto' else ts[1:]
            leader=r['leaderAnswer'];good=next(x for x in ['زلزال','مستشفى','بطريق','شمعة'] if not server.equivalent(x,leader))
            for i,t in enumerate(players):self.req('answer',room,t,answer=good if i==0 else leader)
        v=self.state(room,h); self.assertEqual(v['phase'],'finished')
        self.assertIn('accepted' if mode=='rare' else 'correct',self.display(room))
        return v
    def test_seven_games_complete_and_rejoin(self):
        for mode in ['human','auto','undercover','bara','closest','compose','falcon','rare']:
            with self.subTest(mode=mode):
                room,ts,r=self.make(mode)
                self.complete(room,ts,r)
                self.assertEqual(self.req('join',room,name='P1')['token'],ts[1])
    def test_falcon_attempt_order_and_no_early_reveal(self):
        room,ts,r=self.make('falcon',n=6);v=self.start(room,ts[0]);q=r['question']
        self.assertEqual(v['seconds'],30);self.assertEqual(v['difficulty'],'hard')
        self.assertEqual(self.get(v['image'])[:2],b'\xff\xd8');self.get('/falcon_bank.json',404);self.get('/falcon_assets/'+q['file'],404)
        for t in ts:
            st=self.state(room,t);self.assertEqual(st['image'],v['image']);self.assert_private(st,'correct','source','credit','license','roundRows','answers','solved')
        self.req('answer',room,ts[0],answer='! !',status=400)
        self.assertEqual(self.state(room,ts[0])['attemptCount'],0)
        wrong=self.req('answer',room,ts[0],answer='غير معروف')['state']
        self.assertEqual(wrong['attemptCount'],1)
        self.assert_private(wrong,'correct','roundRows','solved')
        self.req('answer',room,ts[0],answer='غير معروف',status=400)
        self.req('answer',room,ts[0],answer=q['answer'],status=400)
        for t in ts[1:5]:
            st=self.req('answer',room,t,answer=q['answer'])['state']
            self.assertEqual(st['attemptCount'],1);self.assert_private(st,'correct','roundRows','solved')
            self.assertEqual(st['phase'],'play')
            self.req('answer',room,t,answer='بديل',status=400)
        self.assert_private(self.display(room),'correct','roundRows','answers','source')
        self.expire(r);self.req('answer',room,ts[5],answer=q['answer'],status=400)
        state=self.state(room,ts[0]);self.assertEqual(state['phase'],'finished')
        self.assertEqual([x['score'] for x in state['players']],[0,5,3,2,1,0]);self.assertEqual(state['correct'],q['answer'])
        self.assertEqual(self.state(room,ts[0])['players'],state['players'])
    def test_falcon_arabic_only_and_split_results(self):
        room,ts,r=self.make('falcon',n=7);self.start(room,ts[0])
        q=next(q for q in falcon.BANK if q['answer']=='مرسيدس جي كلاس')
        with server.lock:r['question']=q
        for invalid in ['Mercedes','مرسيدس G500','دبي Dubai','123','ـــ','َُ','دبي!','دبي🦅','دبي_العين','عربي\u202e']:
            d=self.req('answer',room,ts[0],answer=invalid,status=400)
            self.assertIn('العربية',d['error'])
            self.assertEqual(self.state(room,ts[0])['attemptCount'],0)
        submissions=[(ts[2],'لاند كروزر ٣٠٠'),(ts[4],'مَرسيدس جي ٥٠٠'),
                     (ts[1],'جي 500'),(ts[0],'باترول'),(ts[3],'جي كلاس')]
        for t,guess in submissions:
            reply=self.req('answer',room,t,answer=guess)['state']
            self.assertEqual(reply['attemptCount'],1)
            for viewer in ts:
                v=self.state(room,viewer);self.assert_private(v,'roundRows','correct','answers')
                self.assertNotIn(guess,json.dumps(v,ensure_ascii=False))
            v=self.display(room);self.assert_private(v,'roundRows','correct','answers')
            self.assertNotIn(guess,json.dumps(v,ensure_ascii=False))
        self.req('answer',room,ts[0],answer='جي كلاس',status=400)
        self.expire(r)
        state=self.state(room,ts[0]);rows=state['roundRows']
        self.assertEqual([x['id'] for x in rows],['4','1','3','2','0','5','6'])
        self.assertEqual([x['rank'] for x in rows],[1,2,3,None,None,None,None])
        self.assertEqual([x['points'] for x in rows],[5,3,2,0,0,0,0])
        self.assertEqual([x['answer'] for x in rows],['مَرسيدس جي ٥٠٠','جي 500','جي كلاس','لاند كروزر ٣٠٠','باترول',None,None])
        self.assertEqual([x['name'] for x in rows],['P4','P1','P3','P2','H','P5','P6'])
        self.assertTrue(all(x['elapsed'] is not None for x in rows[:3]))
        for t in ts:self.assertEqual(self.state(room,t)['roundRows'],rows)
        self.assertEqual(self.display(room)['roundRows'],[{k:v for k,v in row.items() if k!='id'} for row in rows])
        self.assertTrue(all(t not in json.dumps(self.display(room)) for t in ts))
        self.assertEqual([x['score'] for x in state['players']],[0,3,0,2,5,0,0])
    def test_falcon_simultaneous_double_submit(self):
        room,ts,r=self.make('falcon');self.start(room,ts[0]);q=r['question']
        statuses=[];gate=threading.Barrier(3)
        def send():
            c=HTTPConnection('127.0.0.1',self.http.server_port,timeout=5)
            gate.wait()
            c.request('POST','/api',json.dumps(dict(action='answer',room=room,token=ts[1],answer=q['answer'])),{'Content-Type':'application/json'})
            response=c.getresponse();statuses.append(response.status);response.read();c.close()
        threads=[threading.Thread(target=send) for _ in range(2)]
        for t in threads:t.start()
        gate.wait()
        for t in threads:t.join()
        self.assertEqual(sorted(statuses),[200,400])
        self.assertEqual(self.state(room,ts[1])['attemptCount'],1)
        self.expire(r);self.assertEqual(self.state(room,ts[0])['players'][1]['score'],5)

    def test_falcon_pause_rejoin_late(self):
        room,ts,r=self.make('falcon',rounds=2);self.start(room,ts[0]);q=r['question']
        self.req('pause',room,ts[0]);self.expire(r);self.assertEqual(self.state(room,ts[1])['phase'],'play')
        self.req('answer',room,ts[1],answer=q['answer'],status=400);self.req('resume',room,ts[1],status=400)
        self.req('resume',room,ts[0]);self.assertGreater(r['deadline'],time.time())
        joined=self.req('join',room,name='Late');self.assertFalse(joined['state']['eligible'])
        self.req('answer',room,joined['token'],answer=q['answer'],status=400)
        self.req('answer',room,ts[1],answer=q['answer'])
        again=self.req('join',room,name='p1');self.assertEqual(again['token'],ts[1]);self.assertEqual(again['state']['attemptCount'],1)
        self.req('answer',room,again['token'],answer=q['answer'],status=400)
        self.expire(r);self.state(room,ts[0]);self.start(room,ts[0]);self.assertNotEqual(r['question']['id'],q['id'])
        self.assertTrue(self.state(room,joined['token'])['eligible']);self.assertEqual(r['question']['difficulty'],'hard')
        self.assertEqual(self.state(room,ts[1])['attemptCount'],0)
        self.req('answer',room,ts[1],answer=r['question']['answer'])
    def test_falcon_category_rotation_and_validation(self):
        room,ts,r=self.make('falcon',rounds=2,categoryPolicy='players')
        s=self.start(room,ts[0]);self.assertEqual(s['phase'],'category');self.assertEqual(s['categoryChooser'],'0')
        self.req('chooseCategory',room,ts[1],category=s['categoryOptions'][0],status=400)
        self.req('chooseCategory',room,ts[0],category=s['categoryOptions'][0]);self.assertEqual(r['phase'],'play')
    def test_falcon_bank(self):
        self.assertGreaterEqual(len(falcon.BANK),20);self.assertEqual(len({q['id'] for q in falcon.BANK}),len(falcon.BANK))
        for q in falcon.BANK:
            self.assertTrue((falcon.ROOT/q['file']).is_file());self.assertTrue(q['source'].startswith('https://'))
            self.assertTrue(q['license'].startswith('https://'));self.assertRegex(q['file'],r'^[0-9a-f]{32}\.jpg$')
            self.assertTrue(falcon.correct(q,q['answer']));self.assertTrue(falcon.arabic_answer(q['answer']))
            for a in q['aliases']:self.assertTrue(falcon.correct(q,a))
        q={'answer':'سحاب','aliases':['سوستة']};self.assertFalse(falcon.correct(q,'سحابب'));self.assertFalse(falcon.correct(q,'سحاب السماء'))
    def test_league_three_games_with_rejoin_and_idempotence(self):
        room,ts,r=self.make('league',n=4,games=['falcon','closest','bara'])
        for stage in range(3):
            state=self.complete(room,ts,r)
            self.assertEqual(state['league']['index'],stage)
            self.assertLessEqual(max(x['points'] for x in state['league']['rows']),100*(stage+1))
            self.assertEqual(self.req('join',room,name='P1')['token'],ts[1])
            self.req('leagueNext',room,ts[1],stage=stage,status=400)
            result=self.req('leagueNext',room,ts[0],stage=stage)
            self.assertEqual(result['room'],room);self.assertEqual(result['token'],ts[0])
            self.req('leagueNext',room,ts[0],stage=stage,status=400)
            self.assertEqual(len(r['league']['results']),stage+1)
            for i,t in enumerate(ts):self.assertEqual(self.state(room,t)['me'],str(i))
        self.assertTrue(result['state']['league']['complete']);self.assertTrue(result['state']['league']['winners'])
        self.assertEqual(result['state']['league']['maxPoints'],300)
        self.assertTrue(self.display(room)['league']['complete'])
    def test_league_late_join_and_withdraw(self):
        room,ts,r=self.make('league',games=['closest','falcon','compose'])
        self.start(room,ts[0]);p=self.req('join',room,name='Late');self.assertTrue(p['state']['players'][-1]['leagueWaiting'])
        self.req('withdraw',room,ts[3]);self.req('answer',room,ts[3],answer='42',status=400)
        self.req('withdraw',room,ts[0],status=400)
        for t in ts[:3]:self.req('answer',room,t,answer='42')
        self.expire(r);v=self.state(room,ts[0]);self.assertEqual(v['league']['rows'][-1]['points'],0)
        self.req('leagueNext',room,ts[0],stage=0)
        self.assertTrue(self.state(room,p['token'])['players'][-1]['alive'])
        self.assertFalse(self.state(room,ts[3])['players'][3]['alive'])
    def test_league_skip_due_to_withdrawal(self):
        room,ts,r=self.make('league',n=3,rounds=2,games=['closest','bara','falcon'])
        self.start(room,ts[0])
        self.req('leagueSkip',room,ts[0],stage=0,status=400)
        for t in ts:self.req('answer',room,t,answer='42')
        self.req('withdraw',room,ts[2])
        self.start(room,ts[0])
        for t in ts[:2]:self.req('answer',room,t,answer='42')
        self.expire(r);self.state(room,ts[0]);self.req('leagueNext',room,ts[0],stage=0)
        self.assertTrue(self.state(room,ts[0])['league']['canSkip'])
        self.req('leagueSkip',room,ts[1],stage=1,status=400)
        self.req('leagueSkip',room,ts[0],stage=1)
        self.assertEqual(r['mode'],'falcon')
        self.assertEqual(r['league']['skipped'],[1])
        self.assertTrue(all(x==0 for x in r['league']['results'][1].values()))

    def test_league_formula_and_tie(self):
        room,ts,r=self.make('league',n=10,games=['closest','auto'])
        r['league']['roster']=ts[:]
        for i,t in enumerate(ts):r['players'][t]['score']=100-i
        self.assertEqual(list(league.stage_scores(r).values()),list(range(100,0,-10)))
        r['players'][ts[1]]['score']=r['players'][ts[0]]['score']
        result=league.stage_scores(r);self.assertEqual(result[ts[0]],95);self.assertEqual(result[ts[1]],95);self.assertEqual(result[ts[2]],80)
        r['mode']='auto'
        for i,t in enumerate(ts):r['players'][t].update(alive=i==0,out=i and 10-i)
        result=league.stage_scores(r);self.assertEqual(result[ts[0]],100);self.assertEqual(result[ts[1]],90)
        r['players'][ts[2]]['out']=r['players'][ts[1]]['out'];result=league.stage_scores(r);self.assertEqual(result[ts[1]],85);self.assertEqual(result[ts[2]],85)
    def test_falcon_final_tiebreak(self):
        room,ts,r=self.make('falcon');r['players'][ts[0]]['score']=5;r['players'][ts[1]]['score']=5
        r['times']={ts[0]:500,ts[1]:400}
        self.assertEqual(falcon.view(r,ts[0])['ranking'][0]['id'],'1')
        r['times'][ts[0]]=400;self.assertEqual([x['rank'] for x in falcon.view(r,ts[0])['ranking'][:2]],[1,1])
    def test_public_display_html_and_no_tokens(self):
        room,ts,r=self.make('falcon')
        self.assertIn('شاشة العرض'.encode(),self.get('/display'));self.assertIn(b'7.1.0',self.get('/version'))
        v=self.display(room);self.assertFalse(any(t in json.dumps(v) for t in ts));self.req('next',room,'',status=400)
        self.assertNotIn('token',v)

    def test_rare_exact_buckets_privacy_ties_and_rejoin(self):
        room,ts,r=self.make('rare',n=7);self.start(room,ts[0])
        q=next(q for q in rare.BANK if q['id']=='emirates')
        with server.lock:r['question']=q
        self.req('answer',room,ts[0],answer='Dubai',status=400)
        self.assertFalse(self.state(room,ts[0])['submitted'])
        self.req('pause',room,ts[0]);self.req('answer',room,ts[0],answer='دبي',status=400)
        self.req('resume',room,ts[0])
        for t,ans in zip(ts,['ام القيوين','أُم القيوين','رأس الخيمة','الشارقة','جبل','جبل']):
            st=self.req('answer',room,t,answer=ans)['state']
            self.assertTrue(st['submitted']);self.assertEqual(st['phase'],'play')
            self.assert_private(st,'roundRows','accepted','source','answers','points')
            self.req('answer',room,t,answer='الفجيرة',status=400)
        self.assertEqual(self.req('join',room,name='P1')['token'],ts[1])
        self.assert_private(self.display(room),'roundRows','accepted','source','answers','points')
        self.expire(r);self.req('answer',room,ts[-1],answer='الفجيرة',status=400)
        state=self.state(room,ts[0]);self.assertEqual(state['phase'],'finished')
        self.assertEqual([p['score'] for p in state['players']],[6,6,12,12,0,0,0])
        self.assertEqual(state['winners'],['2','3'])
        self.assertEqual([x['repeat'] for x in state['roundRows']],[1,1,2,2,2,2,0])
        self.assertEqual([x['answer'] for x in state['roundRows']][-3:],['جبل','جبل',None])
        self.assertEqual([x['name'] for x in self.display(room)['roundRows']],['P2','P3','H','P1','P4','P5','P6'])
        self.assertEqual(self.state(room,ts[0])['players'],state['players'])
        self.assertEqual(r['players'][ts[0]]['score'],Fraction(6))
        self.assertIsNone(rare.bucket(q,'راس الخيمه')) # not unapproved fuzzy matching
        self.assertNotEqual(rare.bucket(q,'عجمان'),rare.bucket(q,'دبي'))
    def test_rare_all_submit_wait_and_exact_fraction(self):
        room,ts,r=self.make('rare',n=7);self.start(room,ts[0])
        q=r['question'];ans=q['answers'][0]['name']
        for t in ts:self.req('answer',room,t,answer=ans)
        self.assertEqual(self.state(room,ts[0])['phase'],'play')
        self.expire(r);st=self.state(room,ts[0])
        self.assertEqual(len(st['winners']),7)
        self.assertTrue(all(p['score']==Fraction(12,7) for p in r['players'].values()))
        self.assertEqual(sum(r['points'].values()),12)
        self.assertEqual(self.state(room,ts[0])['players'],st['players'])
    def test_rare_bank_integrity(self):
        self.assertEqual(len(rare.BANK),72)
        self.assertEqual(len({q['id'] for q in rare.BANK}),len(rare.BANK))
        for q in rare.BANK:
            self.assertTrue(q['source'].startswith('https://'))
            for i,a in enumerate(q['answers']):
                for form in [a['name'],*a['aliases']]:
                    self.assertTrue(rare.valid(q,form),(q['id'],form))
                    self.assertEqual(rare.bucket(q,form),i)
    def test_league_rare_three_stages(self):
        room,ts,r=self.make('league',n=4,games=['rare','closest','falcon'])
        for i in range(3):
            st=self.complete(room,ts,r)
            self.assertEqual(st['league']['index'],i)
            self.assertEqual(self.req('join',room,name='P2')['token'],ts[2])
            st=self.req('leagueNext',room,ts[0],stage=i)['state']
            self.req('leagueNext',room,ts[0],stage=i,status=400)
            self.assertEqual(len(r['league']['results']),i+1)
        self.assertTrue(st['league']['complete']);self.assertEqual(st['league']['maxPoints'],300)
    def test_solo_all_games_complete_resume_and_private(self):
        for mode in ('human','auto','undercover','bara','closest','compose','falcon','rare'):
            with self.subTest(mode=mode):
                d=self.req('create',mode=mode,solo=True,soloDevice='a'*32,rounds=1,seconds=30)
                room,t=d['room'],d['token'];r=server.rooms[room];st=d['state']
                self.assertRegex(room,r'^SOLO-[A-F0-9]{32}$')
                self.assertTrue(st['solo']);self.assertEqual(st['phase'],'play')
                self.assertNotIn('league',st)
                self.assertEqual(st['virtualCount'],sum(p.get('bot',False) for p in st['players']))
                self.assertTrue(all('افتراضي' in p['name'] for p in st['players'] if p.get('bot')))
                self.assertEqual(self.state(room,t)['me'],'0')
                self.req('join',room,name='أنا',status=400);self.req('state',room,'',status=400)
                self.req('display',room,status=400);self.req('kick',room,t,player='1',status=400)
                engine=r['mode']
                if engine=='auto':
                    a=next(x for x in ['زلزال','مستشفى','بطريق','شمعة','قرطاس'] if not any(server.equivalent(x,y) for y in [r['leaderAnswer'],*r['answers'].values()]))
                    self.req('answer',room,t,answer=a)
                elif engine=='falcon':
                    self.req('answer',room,t,answer=r['question']['answer']);self.expire(r)
                elif engine=='rare':
                    self.assertEqual(st['count'],5)
                    ans=r['question']['answers'][-1]['name']
                    st=self.req('answer',room,t,answer=ans)['state'];self.assert_private(st,'roundRows','accepted','source')
                    self.assertTrue(self.state(room,t)['submitted']);self.expire(r)
                elif engine=='closest':
                    self.req('answer',room,t,answer=r['question']['answer'])
                elif engine=='compose':
                    a=next(x for x in ['بسكويت','مروحة','فراشة'] if not quiz.is_correct(r['question'],x))
                    self.req('answer',room,t,answer=a);self.req('startvote',room,t)
                    option=next(o['id'] for o in r['options'] if o['correct'])
                    self.req('vote',room,t,option=option)
                elif engine=='undercover':
                    self.req('answer',room,t,answer='بسكويت');self.req('startvote',room,t)
                    self.req('vote',room,t,player='1')
                elif engine=='bara':
                    self.assertEqual(r['order'][r['turn']],t)
                    a=next(x for x in ['محراث','هاتف','سفينة','قرطاس'] if server.norm(x) not in [server.norm(y) for y in [*r['answers'].values(),r['pair']['a'],r['pair']['b']]])
                    self.req('answer',room,t,answer=a);self.req('startvote',room,t)
                    self.req('vote',room,t,player='1')
                    if r['phase']=='guess':self.req('guess',room,t,answer=r['pair']['a'])
                st=self.state(room,t);self.assertEqual(st['phase'],'finished')
                self.assertEqual(st['soloScore'],st['players'][0]['score'])
                self.assertEqual(self.state(room,t)['soloScore'],st['soloScore'])
        self.req('create',mode='league',solo=True,games=['rare','falcon'],status=400)
    def test_solo_history_isolation_and_rotation(self):
        room,ts,r=self.make('rare',rounds=2);self.start(room,ts[0])
        with patch('rare.pool',return_value=[r['question']]):
            d=self.req('create',solo=True,soloDevice='b'*32,mode='rare',seconds=30,rounds=1)
            self.assertTrue(d['state']['solo'])
            self.req('create',solo=True,soloDevice='b'*32,mode='rare',seconds=30,rounds=1,status=400)
        d=self.req('create',solo=True,soloDevice='c'*32,mode='rare',seconds=30,rounds=1,categoryPolicy='players')
        self.assertEqual(d['state']['phase'],'category');self.assertEqual(d['state']['categoryChooser'],'0')
        self.assertEqual(self.req('chooseCategory',d['room'],d['token'],category=d['state']['categoryOptions'][0])['state']['phase'],'play')
if __name__=='__main__':unittest.main()

"""Isolated end-to-end HTTP tests, exercising authentic existing game engines."""
import unittest, os, tempfile, time, json, threading, re
from fractions import Fraction
from unittest.mock import patch
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import server, falcon, league, quiz, difficulty, projection, rare, solo, solo_bank, storage, inventory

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
        self.assertGreaterEqual(len(falcon.BANK),500);self.assertEqual(len({q['id'] for q in falcon.BANK}),len(falcon.BANK))
        for q in falcon.BANK:
            self.assertTrue(falcon.image_bytes(q).startswith(b'\xff\xd8'));self.assertTrue(q['source'].startswith('https://'))
            self.assertTrue(q['license'].startswith('https://'));self.assertRegex(q['file'],r'^[0-9a-f]{32}\.jpg$')
            self.assertTrue(falcon.correct(q,q['answer']));self.assertTrue(falcon.arabic_answer(q['answer']))
            for a in q['aliases']:self.assertTrue(falcon.correct(q,a))
        q={'answer':'سحاب','aliases':['سوستة']};self.assertFalse(falcon.correct(q,'سحابب'));self.assertFalse(falcon.correct(q,'سحاب السماء'))
    def test_actual_reviewed_content_thresholds(self):
        import hashlib
        from collections import Counter
        photos=[q for q in falcon.BANK if q.get('kind')=='photo']
        counts=Counter(q['category'] for q in photos)
        for category,minimum in [('معالم الإمارات',20),('شوارع ومناطق',18),('سيارات',40),('كرة القدم',30)]:
            self.assertGreaterEqual(counts[category],minimum)
        for q in photos:
            self.assertTrue(q['source'].startswith('https://commons.wikimedia.org/wiki/'))
            self.assertIn('CC',q['licenseName']) if q['licenseName']!='Public domain' else None
            self.assertTrue(q['credit'])
            self.assertEqual(hashlib.sha256(falcon.image_bytes(q)).hexdigest(),q['sha256'])
            self.assertGreaterEqual(q['width'],550);self.assertGreaterEqual(q['height'],350)
        self.assertEqual(len({q['remoteSha'] for q in photos}),len(photos))
        counts=Counter(q['category'] for q in rare.BANK if q['category']!='ذكاء وحساب')
        self.assertTrue(all(n>=25 for n in counts.values()),counts)
        self.assertEqual(len({q['text'] for q in rare.BANK}),len(rare.BANK))
        from pathlib import Path
        root=Path(__file__).parent
        checked=json.loads((root/'rare_source_validation.json').read_text())
        requested={line.split('~')[2] for line in (root/'rare_content.tsv').read_text().splitlines() if line and line[0] not in '#@'}
        self.assertTrue(all(checked.get(t,{}).get('valid') for t in requested))
        self.assertEqual(rare.bucket(dict(category='الأطعمة والضيافة',answers=[dict(name='تفاح',aliases=[]),dict(name='موز',aliases=[]),dict(name='تمر',aliases=[])]),'التفاح'),0)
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
        self.assertIn('شاشة العرض'.encode(),self.get('/display'));self.assertIn(b'7.3.0',self.get('/version'))
        v=self.display(room);self.assertFalse(any(t in json.dumps(v) for t in ts));self.req('next',room,'',status=400)
        self.assertNotIn('token',v)

    def test_rare_trial_route(self):
        self.assertIn(b'id="rareTrialPanel"',self.get('/'))
        html=self.get('/rare-preview')
        self.assertIn('تحدي القمم'.encode(),html)
        self.assertIn(b'id="returnGames"',html)
        self.assertIn(b'ROUND_MS=25000',html)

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
            self.assert_private(st,'roundRows','accepted','answerCatalog','source','answers','points')
            self.req('answer',room,t,answer='الفجيرة',status=400)
        self.assertEqual(self.req('join',room,name='P1')['token'],ts[1])
        self.assert_private(self.display(room),'roundRows','accepted','answerCatalog','source','answers','points')
        self.expire(r);self.req('answer',room,ts[-1],answer='الفجيرة',status=400)
        state=self.state(room,ts[0]);self.assertEqual(state['phase'],'finished')
        self.assertEqual([p['score'] for p in state['players']],[100,100,60,15,0,0,0])
        self.assertEqual(state['winners'],['0','1'])
        self.assertEqual([x['repeat'] for x in state['roundRows']],[2,2,1,1,2,2,0])
        self.assertEqual([x['answer'] for x in state['roundRows']][-3:],['جبل','جبل',None])
        self.assertEqual([x['name'] for x in self.display(room)['roundRows']],['H','P1','P2','P3','P4','P5','P6'])
        self.assertEqual(self.state(room,ts[0])['players'],state['players'])
        self.assertEqual(r['players'][ts[0]]['score'],100)
        self.assertEqual(state['roundRows'][0]['tier'],'لقطة صقر')
        self.assertEqual(state['roundRows'][0]['estimatedShare'],rare.rarity(q,6)['estimatedShare'])
        self.assertEqual(state['answerCatalog'],self.display(room)['answerCatalog'])
        self.assertIsNone(rare.bucket(q,'راس الخيمه')) # not unapproved fuzzy matching
        self.assertNotEqual(rare.bucket(q,'عجمان'),rare.bucket(q,'دبي'))
    def test_rare_all_submit_wait_and_fixed_points(self):
        room,ts,r=self.make('rare',n=7);self.start(room,ts[0])
        q=r['question'];ans=q['answers'][0]['name']
        for t in ts:self.req('answer',room,t,answer=ans)
        self.assertEqual(self.state(room,ts[0])['phase'],'play')
        self.expire(r);st=self.state(room,ts[0])
        self.assertEqual(len(st['winners']),7)
        self.assertTrue(all(p['score']==10 for p in r['players'].values()))
        self.assertEqual(sum(r['points'].values()),70)
        self.assertEqual(self.state(room,ts[0])['players'],st['players'])
    def test_summit_group_default_corrections_and_review(self):
        h=self.req('create',name='H',mode='rare');room=h['room'];host=h['token']
        p=self.req('join',room,name='P')['token'];r=server.rooms[room]
        self.assertEqual((h['state']['maxRounds'],h['state']['seconds']), (7,25))
        self.start(room,host)
        q=next(q for q in rare.BANK if q['id']=='world-cup-winner')
        with server.lock:r['question']=q
        self.req('confirmAnswer',room,host,accept=True,status=400)
        st=self.req('answer',room,host,answer='البرازيلل')['state']
        self.assertEqual(st['correction']['candidate'],'البرازيل')
        self.assertFalse(st['submitted'])
        self.assert_private(self.state(room,p),'correction','correctionDraft')
        self.assert_private(self.display(room),'correction','correctionDraft','featured','answerCatalog')
        self.req('pause',room,host)
        self.req('confirmAnswer',room,host,accept=True,status=400)
        self.req('resume',room,host)
        self.assertEqual(self.state(room,host)['correction']['typed'],'البرازيلل')
        self.req('confirmAnswer',room,host,accept=True)
        self.req('confirmAnswer',room,host,accept=True,status=400)
        self.req('answer',room,p,answer='البرازيلل')
        st=self.req('confirmAnswer',room,p,accept=False)['state']
        self.assertEqual(st['correctionDraft'],'البرازيلل');self.assertFalse(st['submitted'])
        self.req('answer',room,p,answer='البرازيل')
        self.expire(r);st=self.state(room,host)
        self.assertEqual(st['roundRows'][0]['answer'],'البرازيلل')
        self.assertEqual(st['roundRows'][0]['canonical'],'البرازيل')
        self.assertEqual(st['roundRows'][0]['points'],st['roundRows'][1]['points'])
        self.assertEqual(st['featured'],self.display(room)['featured'])
        for i in range(1,7):
            self.start(room,host)
            if i==1:
                with server.lock:r['question']=next(x for x in rare.BANK if x['id']=='emirates')
                st=self.req('answer',room,host,answer='القيوين')['state']
                self.assertEqual(st['correction']['candidate'],'أم القيوين')
                self.req('confirmAnswer',room,host,accept=True)
                self.req('answer',room,p,answer='القيوين')
                self.expire(r)
                self.req('confirmAnswer',room,p,accept=True,status=400)
            else:
                self.req('answer',room,host,answer=r['question']['answers'][0]['name'])
                self.expire(r)
            st=self.state(room,host)
        self.assertEqual(st['phase'],'finished')
        self.assertEqual(len(st['rareHistory']),7)
        self.assertEqual(len(st['roundProgress']),7)
        self.assertEqual(st['scoreCap'],700)
        self.assertEqual(self.state(room,p)['rareHistory'][1]['points'],0)
        self.assert_private(self.display(room),'rareHistory','correction')
        self.assertIsNone(rare.suggestion(next(x for x in rare.BANK if x['id']=='summit-us-states'),'داكوتا'))
    def test_rare_bank_integrity(self):
        self.assertGreaterEqual(sum(q['category']!='ذكاء وحساب' for q in rare.BANK),500)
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
                    self.assertEqual(st['count'],0);self.assertEqual(st['virtualCount'],0);self.assertEqual(st['total'],1)
                    ans=r['question']['answers'][-1]['name']
                    st=self.req('answer',room,t,answer=ans)['state'];self.assert_private(st,'roundRows','accepted','answerCatalog','source')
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
            exhausted=self.req('create',solo=True,soloDevice='b'*32,mode='rare',seconds=30,rounds=1);self.assertIn('inventoryPrompt',exhausted['state'])
        d=self.req('create',solo=True,soloDevice='c'*32,mode='rare',seconds=30,rounds=1,categoryPolicy='players')
        self.assertEqual(d['state']['phase'],'category');self.assertEqual(d['state']['categoryChooser'],'0')
        self.assertEqual(self.req('chooseCategory',d['room'],d['token'],category=d['state']['categoryOptions'][0])['state']['phase'],'play')
    def test_rare_daily_same_questions_resume_and_rollover(self):
        from datetime import date,timedelta
        day='2026-12-28'
        with patch('rare.today',return_value=day):
            a=self.req('create',solo=True,soloDevice='a'*32,mode='rare',daily=True,seconds=90,rounds=99,categoryPolicy='players')
            b=self.req('create',solo=True,soloDevice='b'*32,mode='rare',daily=True)
            self.req('create',solo=True,mode='rare',daily=True,status=400)
            self.req('create',mode='rare',daily=True,name='H',status=400)
            self.assertNotEqual(a['room'],b['room']);self.assertNotEqual(a['token'],b['token'])
            r1=server.rooms[a['room']];r2=server.rooms[b['room']]
            self.assertEqual(a['state']['dailyDate'],day);self.assertEqual(a['state']['maxRounds'],7)
            self.assertEqual(a['state']['seconds'],25)
            self.assertEqual(a['state']['virtualCount'],0)
            self.req('pause',a['room'],a['token'],status=400)
            for i,q in enumerate(rare.daily_questions(day)):
                self.assertEqual(r1['question']['id'],q['id']);self.assertEqual(r2['question']['id'],q['id'])
                for d,r in ((a,r1),(b,r2)):
                    ans=q['answers'][-1]['name']
                    st=self.req('answer',d['room'],d['token'],answer=ans)['state']
                    self.assert_private(st,'answerCatalog','source','roundRows','rareHistory')
                    self.expire(r);st=self.state(d['room'],d['token'])
                    self.assertEqual(st['soloScore'],100*(i+1))
                    self.assertEqual(st['roundRows'][0]['estimatedShare'],rare.rarity(q,len(q['answers'])-1)['estimatedShare'])
                    if i<6:self.req('next',d['room'],d['token'])
            self.assertEqual(st['phase'],'finished');self.assertEqual(len(st['rareHistory']),7)
            self.assertEqual(st['scoreCap'],700)
            resumed=self.req('create',solo=True,soloDevice='a'*32,mode='rare',daily=True)
            self.assertEqual(resumed['room'],a['room']);self.assertEqual(resumed['token'],a['token'])
            self.assertEqual(resumed['state']['soloScore'],700)
        with patch('rare.today',return_value='2026-12-29'):
            tomorrow=self.req('create',solo=True,soloDevice='a'*32,mode='rare',daily=True)
            self.assertNotEqual(tomorrow['room'],a['room'])
            self.assertEqual(tomorrow['state']['dailyDate'],'2026-12-29')
        for offset in range(60):
            first=date(2026,12,28)+timedelta(days=offset)
            schedule=[rare.daily_questions((first+timedelta(days=i)).isoformat()) for i in range(7)]
            ids=[q['id'] for qs in schedule for q in qs]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertTrue(all(qs[-1]['difficulty']=='hard' for qs in schedule))
    def test_rare_rarity_scores_and_estimates(self):
        for q in rare.BANK:
            c=rare.catalog(q);self.assertEqual(c[0]['points'],10);self.assertEqual(c[-1]['points'],100)
            self.assertIn(rare.featured(q)['name'],[a['name'] for a in c])
            if 'points' in q['answers'][0]:
                self.assertTrue(all(a['estimatedShare'] is None for a in c))
                self.assertTrue(all(a['points'] in [n for _,n in rare.TIERS] for a in c))
                continue
            self.assertEqual([a['points'] for a in c],sorted(a['points'] for a in c))
            self.assertAlmostEqual(sum(a['estimatedShare'] for a in c),100,delta=len(c)*0.05+0.01)
            self.assertTrue(all(a['estimatedShare']>=b['estimatedShare'] for a,b in zip(c,c[1:])))
    def test_inventory_actual_categories_and_explicit_reuse(self):
        # Reproduce the reported failure in the original small bank: a
        # selected category's only image has been reserved by another room.
        a=dict(falcon.BANK[0],difficulty='hard',category='فئة ألف')
        b=dict(falcon.BANK[1],difficulty='hard',category='فئة باء')
        with patch.object(falcon,'BANK',[a,b]),patch.object(falcon,'CATEGORIES',['فئة ألف','فئة باء']):
            storage.reserve([{'id':0,'keys':falcon.keys(a)}])
            counts=self.req('inventory',mode='falcon')['categories']
            self.assertEqual(counts['فئة ألف']['fresh'],0)
            self.assertEqual(counts['فئة باء']['fresh'],1)
            room,ts,r=self.make('falcon',n=2,rounds=2,categories=['فئة ألف'],categoryPolicy='players')
            st=self.start(room,ts[0]);self.assertEqual(st['categoryOptions'],['فئة باء'])
            self.assertIn('inventoryNotice',st)
            st=self.req('chooseCategory',room,ts[0],category='فئة باء')['state']
            self.assertEqual(r['question']['id'],b['id'])
            self.assertNotIn('correct',self.display(room))
            self.req('answer',room,ts[0],answer=b['answer'])
            self.expire(r);st=self.state(room,ts[0])
            self.assertEqual(st['phase'],'result')
            st=self.start(room,ts[0]);self.assertIn('inventoryPrompt',st)
            self.assertEqual(st['phase'],'result');self.req('reuseOld',room,ts[1],status=400)
            st=self.req('reuseOld',room,ts[0])['state']
            self.assertEqual(st['phase'],'category');self.assertNotIn('inventoryPrompt',st)
            st=self.req('chooseCategory',room,ts[0],category=st['categoryOptions'][0])['state']
            self.assertEqual(r['question']['id'],a['id'])
            self.assertEqual(len(r['seen']),2)
            self.expire(r);self.assertEqual(self.state(room,ts[0])['phase'],'finished')
    def test_inventory_history_error_not_exhaustion(self):
        with patch('storage.remote',side_effect=storage.HistoryUnavailable('test outage')):
            d=self.req('inventory',mode='falcon',status=503)
            self.assertEqual(d['code'],'history_unavailable')
            room,ts,r=self.make('falcon',n=2,rounds=1)
            d=self.req('next',room,ts[0],status=503)
            self.assertNotIn('inventoryPrompt',r)
            self.assertEqual(r['round'],0)
    def test_inventory_each_category(self):
        # Every category can start a valid game and reserve an image/question.
        for mode,engine in [('falcon',falcon),('rare',rare),('closest',quiz),('compose',quiz)]:
            bank=engine.BANK if mode in ('falcon','rare') else engine.BANK[mode]
            categories=sorted({q['category'] for q in bank})
            for cat in categories:
                with self.subTest(mode=mode,cat=cat):
                    device=__import__('hashlib').sha256((mode+cat).encode()).hexdigest()[:32]
                    d=self.req('create',mode=mode,solo=True,soloDevice=device,rounds=2,categories=[cat],seconds=30)
                    r=server.rooms[d['room']]
                    self.assertEqual(r['phase'],'play')
                    self.assertEqual(r['question']['category'],cat)
                    self.assertEqual(d['state']['round'],1)
                    self.assertNotIn('correct',d['state'])
    def test_daily_30_days_topics_categories(self):
        from datetime import date,timedelta
        start=date(2026,12,1);previous=[]
        for i in range(30):
            day=(start+timedelta(days=i)).isoformat();qs=rare.daily_questions(day)
            self.assertEqual(len({q['category'] for q in qs}),7)
            self.assertEqual(qs[-1]['difficulty'],'hard')
            today={q['topic'] for q in qs}
            self.assertEqual(len(today),7)
            self.assertFalse(today.intersection(set().union(*previous[-6:])))
            previous.append(today)
    def test_bank_asset_bytes_are_distinct(self):
        import hashlib
        digests=[hashlib.sha256(falcon.image_bytes(q)).digest() for q in falcon.BANK]
        self.assertEqual(len(set(digests)),len(digests))
        self.assertGreaterEqual(len(digests),500)

class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'QUESTION_DB':self.temp.name+'/history.db','GAME_SHEETS_URL':'','GAME_SHEETS_SECRET':''});self.env.start()
    def tearDown(self):self.env.stop();self.temp.cleanup()
    def test_seven_days_and_oldest(self):
        now=time.time();a={'id':1,'keys':['a']};b={'id':2,'keys':['b']};c={'id':3,'keys':['c']}
        self.assertEqual(storage.reserve([a]),1)
        with storage.connect() as db:db.execute('UPDATE weekly_v31 SET used=? WHERE key="a"',(now-storage.WEEK-2,))
        before=storage.availability([a,b,c])
        self.assertEqual(storage.availability([a,b,c]),before)
        self.assertEqual(storage.reserve([a,b]),2) # never-used first
        self.assertEqual(storage.reserve([a,b]),1) # eligible oldest
        with self.assertRaises(storage.Exhausted):storage.reserve([a,b])
        with storage.connect() as db:db.execute('UPDATE weekly_v31 SET used=? WHERE key="b"',(now-300,))
        self.assertEqual(storage.reserve([a,b],allow_old=True),2)
        self.assertEqual(storage.reserve([a,b,c],allow_old=True),3) # old permission never forces repeat
    def test_match_semantic_key_and_consent(self):
        pool=[dict(id=i,category='A' if i<2 else 'B',difficulty='hard',topic='same' if i<2 else 'other') for i in range(3)]
        key=lambda q:['id:'+str(q['id']),'topic:'+q['topic']]
        r=dict(mode='falcon',round=0,maxRounds=2);difficulty.setup(r)
        q=inventory.choose(r,pool,key,['A'])
        self.assertEqual(q['category'],'A');r['round']=1
        q=inventory.choose(r,pool,key,['A'])
        self.assertEqual(q['topic'],'other')
        r['reuseApproved']=True
        with self.assertRaises(inventory.MatchExhausted):inventory.choose(r,pool,key)
    def test_concurrent_reservation(self):
        from concurrent.futures import ThreadPoolExecutor
        a={'id':1,'keys':['a']}
        def try_reserve():
            try:return storage.reserve([a])
            except storage.Exhausted:return None
        with ThreadPoolExecutor(max_workers=8) as ex:rows=list(ex.map(lambda _:try_reserve(),range(16)))
        self.assertEqual(rows.count(1),1)
    def test_remote_legacy_fails_closed(self):
        from io import BytesIO
        with patch.dict(os.environ,{'GAME_SHEETS_URL':'https://example.invalid','GAME_SHEETS_SECRET':'test-only'}),patch('urllib.request.urlopen',return_value=BytesIO(b'{"ok":false,"error":"legacy"}')):
            with self.assertRaises(storage.HistoryUnavailable):storage.availability([{'id':1,'keys':['a']}])
if __name__=='__main__':unittest.main()

"""Browser regression: isolated real Chromium mobile and 1080p projector."""
import os, tempfile, time, threading, re
from http.server import ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
import server
from test_v7 import Quiet

def check_layout(page):
    assert page.locator('html').get_attribute('dir')=='rtl'
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 2'), page.url

def click(page,label):
    page.get_by_role('button',name=label,exact=True).click()

def new_room(page,mode,rounds=1):
    page.goto(base)
    page.locator('#name').fill('القائد')
    page.locator('#mode').select_option(mode)
    if mode=='league':
        assert page.locator('#leagueCount').input_value()=='3'
        for select,game in zip(page.locator('#leagueGames select').all(),('falcon','closest','bara')):
            select.select_option(game)
    if page.locator('#rounds').is_visible():page.locator('#rounds').fill(str(rounds))
    click(page,'إنشاء غرفة')
    page.wait_for_url(re.compile(r'\?room=\d{4}$'))
    return parse_qs(urlparse(page.url).query)['room'][0]

def join(page,code,name):
    page.goto(base+'/?room='+code)
    page.locator('#name').fill(name)
    click(page,'انضم للغرفة '+code)
    expect(page.locator('#name')).to_have_count(0)

def active_falcon(host,p1,p2,screen,code):
    click(host,'ابدأ اللعبة')
    for p,selector in [(host,'.falconImage'),(p1,'.falconImage'),(screen,'.picture')]:
        expect(p.locator(selector)).to_be_visible(timeout=10000)
        p.wait_for_function("sel=>document.querySelector(sel)?.naturalWidth>0",arg=selector)
        check_layout(p)
        expect(p.locator('#timer')).to_be_visible()
    assert host.locator('.falconImage').get_attribute('src')==p1.locator('.falconImage').get_attribute('src')==screen.locator('.picture').get_attribute('src')
    expect(screen.locator('.correct')).to_have_count(0)
    expect(screen.locator('input')).to_have_count(0)
    q=server.rooms[code]['question']['answer']
    p1.locator('#answer').fill('Dubai')
    click(p1,'إرسال التخمين')
    expect(p1.get_by_text('اكتب إجابتك بالحروف العربية فقط (الأرقام مسموحة)',exact=True)).to_be_visible()
    expect(p1.locator('#answer')).to_be_visible()
    wrong='إجابة تجريبية خاطئة'
    p2.locator('#answer').fill(wrong)
    click(p2,'إرسال التخمين')
    expect(p2.get_by_text('تم إرسال إجابتك. انتظر نهاية الوقت.',exact=True)).to_be_visible()
    p1.locator('#answer').fill(q)
    click(p1,'إرسال التخمين')
    expect(p1.get_by_text('تم إرسال إجابتك. انتظر نهاية الوقت.',exact=True)).to_be_visible()
    expect(p1.locator('#answer')).to_have_count(0)
    expect(p1.get_by_role('button',name='إرسال التخمين')).to_have_count(0)
    expect(p1.locator('.correctBox')).to_have_count(0)
    expect(screen.locator('.correct')).to_have_count(0)
    p1.reload()
    expect(p1.get_by_text('تم إرسال إجابتك. انتظر نهاية الوقت.',exact=True)).to_be_visible(timeout=10000)
    expect(p1.locator('#answer')).to_have_count(0)
    for page in (host,p1,p2,screen):
        expect(page.locator('.falconResults')).to_have_count(0)
        expect(page.get_by_text(wrong,exact=True)).to_have_count(0)
    with server.lock: server.rooms[code]['deadline']=time.time()-1
    expect(screen.locator('.correct')).to_have_text(q,timeout=10000)
    expect(host.locator('.correctBox')).to_be_visible(timeout=10000)
    for page in (host,p1,p2,screen):
        expect(page.locator('.falconCorrect .guess')).to_have_text(q,timeout=10000)
        expect(page.locator('.falconCorrect .falconRow strong')).to_have_text('1. اللاعب الأول')
        expect(page.locator('.falconWrong .guess')).to_have_text(wrong)
        expect(page.locator('.falconWrong .falconRow strong')).to_have_text('اللاعب الثاني')
        expect(page.locator('.falconMissing')).to_contain_text('القائد')
        check_layout(page)

def rare_group(host,p1,p2,screen,code):
    click(host,'ابدأ اللعبة')
    for page in (host,p1,p2,screen):
        expect(page.locator('#timer')).to_be_visible(timeout=10000)
        expect(page.locator('.falconResults')).to_have_count(0)
        check_layout(page)
    answer=server.rooms[code]['question']['answers'][0]['name']
    p1.locator('#answer').fill('English')
    click(p1,'إرسال الإجابة')
    expect(p1.locator('#error')).to_contain_text('إجابة عربية')
    for page,value in ((host,answer),(p1,answer),(p2,'إجابة تجريبية خاطئة')):
        page.locator('#answer').fill(value)
        click(page,'إرسال الإجابة')
        expect(page.locator('.success-box')).to_be_visible()
    p1.reload()
    expect(p1.locator('.success-box')).to_be_visible(timeout=10000)
    for page in (host,p1,p2,screen):
        expect(page.locator('.falconResults')).to_have_count(0)
        expect(page.get_by_text('إجابة تجريبية خاطئة',exact=True)).to_have_count(0)
    with server.lock:server.rooms[code]['deadline']=time.time()-1
    for page in (host,p1,p2,screen):
        expect(page.locator('.falconCorrect .guess')).to_have_count(2,timeout=10000)
        expect(page.locator('.falconCorrect .fp')).to_have_text(['10 نقطة','10 نقطة'])
        expect(page.locator('.falconWrong .guess')).to_have_text('إجابة تجريبية خاطئة')
        check_layout(page)

def solo_phone(page):
    page.goto(base)
    click(page,'العب بروحك')
    expect(page.locator('#joinArea')).to_be_hidden()
    expect(page.locator('#mode option[value=league]')).to_be_hidden()
    page.locator('#mode').select_option('rare')
    page.locator('#rounds').fill('1')
    expect(page.locator('#quizSeconds')).to_have_value('25')
    click(page,'ابدأ تحدياً مفتوحاً')
    page.wait_for_url(re.compile(r'\?solo=SOLO-[A-F0-9]{32}$'))
    code=parse_qs(urlparse(page.url).query)['solo'][0]
    expect(page.locator('.soloBanner')).to_contain_text('تحدٍ ذاتي')
    expect(page.locator('#displayLink')).to_be_hidden()
    assert code not in page.locator('body').inner_text()
    expect(page.locator('#timer')).to_be_visible()
    page.locator('#answer').fill(server.rooms[code]['question']['answers'][-1]['name'])
    click(page,'إرسال الإجابة')
    expect(page.locator('.success-box')).to_be_visible()
    page.reload()
    expect(page.locator('.success-box')).to_be_visible(timeout=10000)
    check_layout(page)
    with server.lock:server.rooms[code]['deadline']=time.time()-1
    expect(page.locator('.falconResults').first).to_be_visible(timeout=10000)
    expect(page.locator('.soloBanner')).to_contain_text('نقاطك')
    check_layout(page)

def daily_phone(page):
    page.goto(base)
    click(page,'العب بروحك')
    page.locator('#mode').select_option('rare')
    expect(page.locator('#dailyPanel')).to_be_visible()
    click(page,'ابدأ أو تابع تحدي اليوم')
    page.wait_for_url(re.compile(r'\?solo=SOLO-[A-F0-9]{32}$'))
    code=parse_qs(urlparse(page.url).query)['solo'][0]
    for i in range(7):
        expect(page.locator('#timer')).to_be_visible(timeout=10000)
        expect(page.get_by_role('button',name='إيقاف المؤقت',exact=True)).to_have_count(0)
        page.locator('#answer').fill(server.rooms[code]['question']['answers'][-1]['name'])
        click(page,'إرسال الإجابة')
        expect(page.locator('.success-box')).to_be_visible()
        with server.lock:server.rooms[code]['deadline']=time.time()-1
        expect(page.locator('.falconCorrect .fp')).to_have_text(['100 نقطة'],timeout=10000)
        expect(page.locator('.falconCorrect')).to_contain_text(re.compile('شيوع تقديري|تقدير تحريري'))
        check_layout(page)
        if i<6:click(page,'الجولة التالية')
    expect(page.locator('.winner')).to_contain_text('700 / 700')
    click(page,'لعبة جديدة')
    click(page,'العب بروحك')
    page.locator('#mode').select_option('rare')
    click(page,'ابدأ أو تابع تحدي اليوم')
    page.wait_for_url(re.compile(r'\?solo=SOLO-[A-F0-9]{32}$'))
    assert parse_qs(urlparse(page.url).query)['solo'][0]==code
    expect(page.locator('.winner')).to_contain_text('700 / 700')
    check_layout(page)

def inventory_phone(host,p1,screen):
    from unittest.mock import patch
    import falcon,storage
    used=storage.availability([{'keys':falcon.keys(q)} for q in falcon.BANK]);available=[q for q in falcon.BANK if storage.fresh({'keys':falcon.keys(q)},used)]
    a=dict(available[0],category='فئة مستنفدة',difficulty='hard')
    b=dict(available[1],category='فئة متاحة',difficulty='hard')
    storage.reserve([{'id':0,'keys':falcon.keys(a)}],allow_old=True)
    with patch.object(falcon,'BANK',[a,b]),patch.object(falcon,'CATEGORIES',[a['category'],b['category']]):
        host.goto(base);host.locator('#name').fill('قائد المخزون')
        host.locator('#mode').select_option('falcon')
        expect(host.locator('#inventoryStatus')).to_contain_text('متاح هذا الأسبوع')
        host.locator('#customCategories').check()
        expect(host.locator('#categoryList')).not_to_contain_text('فئة مستنفدة')
        expect(host.locator('#categoryList')).to_contain_text('فئة متاحة')
        host.locator('#categoryList input').check()
        host.locator('#rounds').fill('2');click(host,'إنشاء غرفة')
        host.wait_for_url(re.compile(r'\?room=\d{4}$'))
        code=parse_qs(urlparse(host.url).query)['room'][0]
        join(p1,code,'لاعب المخزون');screen.goto(base+'/display?room='+code)
        click(host,'ابدأ اللعبة')
        expect(host.locator('.falconImage')).to_be_visible()
        with server.lock:server.rooms[code]['deadline']=time.time()-1
        expect(host.locator('.falconResults').first).to_be_visible(timeout=10000)
        click(host,'الجولة التالية')
        expect(host.locator('#inventoryPanel')).to_contain_text('نفدت جميع الأسئلة الجديدة')
        expect(p1.locator('#inventoryPanel')).to_contain_text('بانتظار قرار القائد')
        # The result screen also contains .falconImage. Wait for the actual
        # new round (not the old result's still-visible image) after consent.
        previous_image=host.locator('.falconImage').get_attribute('src')
        click(host,'أوافق على إعادة الأقدم لهذه الجولة')
        expect(host.locator('.falconResults')).to_have_count(0,timeout=10000)
        expect(host.locator('#timer')).to_be_visible(timeout=10000)
        expect(host.locator('.falconImage')).to_be_visible()
        expect(host.locator('.falconImage')).not_to_have_attribute('src',previous_image,timeout=10000)
        with server.lock:
            assert server.rooms[code]['phase']=='play'
            assert server.rooms[code]['question']['id']==a['id']
        check_layout(host);check_layout(p1);check_layout(screen)

def rare_trial(page):
    page.goto(base)
    expect(page.locator('#rareTrialPanel')).to_be_hidden()
    page.locator('#mode').select_option('rare')
    expect(page.locator('#rareTrialPanel')).to_be_visible()
    click(page,'تدريب القمم المستقل')
    page.wait_for_url(base+'/rare-preview')
    check_layout(page)
    page.clock.install()
    page.locator('#start').click()
    answers=['الإماراات','نجر','سورة الطارق','منتخب ويلز','الذهب',None,'داكوتا الجنوبية']
    points=[10,100,100,100,0,0,100]
    for answer,point in zip(answers,points):
        page.clock.fast_forward(3100)
        expect(page.locator('#timer')).to_be_visible()
        check_layout(page)
        if answer is None:
            page.clock.fast_forward(25000)
        else:
            page.locator('#answer').fill(answer)
            page.locator('#submit').click()
            if answer=='الإماراات':
                page.get_by_role('button',name=re.compile('نعم')).click()
        expect(page.locator('.bigpoints')).to_have_text('+'+str(point))
        expect(page.locator('#answer')).to_have_count(0)
        check_layout(page)
        page.clock.fast_forward(1000)
        page.locator('#next').click()
    expect(page.locator('.final-total')).to_contain_text('410 / 700')
    expect(page.locator('.final-total')).to_contain_text('4100 م')
    expect(page.locator('.review details')).to_have_count(7)
    page.locator('.review details summary').first.click()
    expect(page.locator('.review details').first.locator('.answerlist')).to_be_visible()
    check_layout(page)
    page.reload()
    expect(page.locator('.final-total')).to_contain_text('410 / 700')
    page.locator('#returnGames').click()
    page.wait_for_url(base+'/?game=rare')

def summit_group(browser,p1,p2,screen,errors):
    import rare
    host=browser.new_page(viewport={'width':1920,'height':1080})
    host.on('pageerror',lambda error:errors.append(str(error)))
    # The new theme and left-hand dashboard are shared across modes.
    for mode in ('human','auto','undercover','bara','closest','compose','falcon','league'):
        code=new_room(host,mode)
        expect(host.locator('#scoreDashboard')).to_be_visible()
        assert host.locator('#scoreDashboard').bounding_box()['x'] < host.locator('#app').bounding_box()['x']
        assert host.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()")=='#101b23'
        check_layout(host)
    host.goto(base)
    host.locator('#mode').select_option('rare')
    expect(host.locator('#rounds')).to_have_value('7')
    expect(host.locator('#quizSeconds')).to_have_value('25')
    host.locator('#name').fill('قائد القمم')
    click(host,'إنشاء غرفة')
    host.wait_for_url(re.compile(r'\?room=\d{4}$'))
    code=parse_qs(urlparse(host.url).query)['room'][0]
    join(p1,code,'لاعب القمم الأول');join(p2,code,'لاعب القمم الثاني')
    screen.goto(base+'/display?room='+code)
    click(host,'ابدأ اللعبة')
    with server.lock:server.rooms[code]['question']=next(q for q in rare.BANK if q['id']=='world-cup-winner')
    for page in (host,p1,p2,screen):
        expect(page.locator('#timer')).to_be_visible(timeout=10000)
        expect(page.get_by_text(server.rooms[code]['question']['text'],exact=True)).to_be_visible(timeout=10000)
        check_layout(page)
    host.locator('#answer').fill('البرازيلل');click(host,'إرسال الإجابة')
    expect(host.locator('.correctionBox')).to_contain_text('هل تقصد البرازيل؟')
    expect(p1.locator('.correctionBox')).to_have_count(0)
    expect(screen.locator('.featuredAnswer')).to_have_count(0)
    click(host,'نعم، اعتمد الإجابة')
    expect(host.locator('.success-box')).to_be_visible()
    p1.locator('#answer').fill('البرازيلل');click(p1,'إرسال الإجابة')
    expect(p1.locator('.correctionBox')).to_be_visible()
    click(p1,'لا، أعدل الإجابة')
    p1.locator('#answer').fill('البرازيل');click(p1,'إرسال الإجابة')
    expect(p1.locator('.success-box')).to_be_visible()
    for i in range(7):
        if i:
            expect(host.locator('#answer')).to_be_visible(timeout=10000)
            answer=server.rooms[code]['question']['answers'][-1]['name']
            host.locator('#answer').fill(answer);click(host,'إرسال الإجابة')
            expect(host.locator('.success-box')).to_be_visible()
        with server.lock:server.rooms[code]['deadline']=time.time()-1
        expect(host.locator('.featuredAnswer').first).to_be_visible(timeout=10000)
        expect(screen.locator('.featuredAnswer')).to_be_visible(timeout=10000)
        expect(p1.locator('.featuredAnswer').first).to_be_visible(timeout=10000)
        check_layout(host);check_layout(p1);check_layout(screen)
        assert screen.locator('.dashboard').bounding_box()['x'] < screen.locator('.question').bounding_box()['x']
        if i<6:click(host,'الجولة التالية')
    expect(host.locator('.rareReview > details').first).to_be_visible()
    expect(host.locator('.rareReview > details')).to_have_count(7)
    expect(p1.locator('.rareReview > details')).to_have_count(7,timeout=10000)
    host.locator('.rareReview > details summary').first.click()
    expect(host.locator('.rareReview > details').first).to_contain_text('البرازيلل')
    host.close()

def run():
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=os.environ.get("CHROMIUM_PATH"))
        host=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
        p1=browser.new_page(viewport={'width':360,'height':800},is_mobile=True,has_touch=True)
        p2=browser.new_page(viewport={'width':412,'height':915},is_mobile=True,has_touch=True)
        screen=browser.new_page(viewport={'width':1920,'height':1080})
        for page in (host,p1,p2,screen):page.on('pageerror',lambda error:errors.append(str(error)))
        code=new_room(host,'falcon');join(p1,code,'اللاعب الأول');join(p2,code,'اللاعب الثاني')
        screen.goto(base+'/display?room='+code)
        active_falcon(host,p1,p2,screen,code)
        code=new_room(host,'league');join(p1,code,'اللاعب الأول');join(p2,code,'اللاعب الثاني')
        screen.goto(base+'/display?room='+code)
        active_falcon(host,p1,p2,screen,code)
        click(host,'اعتماد النتيجة والانتقال إلى أقرب واحد')
        expect(host.get_by_role('heading',name='أقرب واحد',exact=True)).to_be_visible()
        expect(p1.get_by_role('heading',name='أقرب واحد',exact=True)).to_be_visible(timeout=10000)
        expect(screen.get_by_role('heading',name='ترتيب الدوري')).to_be_visible()
        assert all(parse_qs(urlparse(p.url).query)['room'][0]==code for p in (host,p1,p2,screen))
        check_layout(host);check_layout(p1);check_layout(screen)
        code=new_room(host,'rare');join(p1,code,'اللاعب الأول');join(p2,code,'اللاعب الثاني')
        screen.goto(base+'/display?room='+code)
        rare_group(host,p1,p2,screen,code)
        summit_group(browser,p1,p2,screen,errors)
        solo_phone(host)
        daily_phone(host)
        inventory_phone(host,p1,screen)
        for viewport in ({'width':390,'height':844},{'width':1920,'height':1080}):
            trial=browser.new_page(viewport=viewport,is_mobile=viewport['width']<500,has_touch=viewport['width']<500)
            trial.on('pageerror',lambda error:errors.append(str(error)))
            rare_trial(trial)
            trial.close()
        assert not errors,errors
        browser.close()

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['QUESTION_DB']=tmp+'/test.sqlite'
        server.rooms.clear()
        http=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
        base=f'http://127.0.0.1:{http.server_port}'
        threading.Thread(target=http.serve_forever,daemon=True).start()
        try:run()
        finally:http.shutdown();http.server_close()

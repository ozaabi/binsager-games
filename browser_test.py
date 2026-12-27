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
    page.locator('#rounds').fill(str(rounds))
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

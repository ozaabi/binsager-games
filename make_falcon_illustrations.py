"""Generate licensed pictograms (not photographs) and flags, server-only.
The input is curated Arabic semantic labels; ISO Arabic translations from iso-codes.
Requires local Pillow and Noto Color Emoji (not required for production).
"""
import gettext,hashlib,io,json,re,zipfile
from pathlib import Path
from collections import Counter
from PIL import Image,ImageFont,ImageDraw
ROOT=Path(__file__).parent
FONT='/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'
font=ImageFont.truetype(FONT,109)
bank=[];images={};seen_glyph=set();seen_images=set();seen_names=set()
source='https://github.com/googlefonts/noto-emoji'
license='https://openfontlicense.org/open-font-license-official-text/'
def norm(s):return re.sub(r'[\u064b-\u065f\u0670ـ]','',s).translate(str.maketrans('أإآى','اااي'))
def add(glyph,answer,aliases,cat,prompt,level):
    if glyph in seen_glyph or norm(answer) in seen_names:return
    im=Image.new('RGBA',(150,150));ImageDraw.Draw(im).text((0,0),glyph,font=font,embedded_color=True)
    box=im.getbbox()
    if not box:return
    im=im.crop(box);digest=hashlib.sha256(im.tobytes()).hexdigest()
    if digest in seen_images:return
    seen_glyph.add(glyph);seen_images.add(digest);seen_names.add(norm(answer))
    backdrop=Image.new('RGB',(900,600),'#f5f3ec')
    im.thumbnail((600,460))
    factor=min(600/im.width,460/im.height)
    im=im.resize((round(im.width*factor),round(im.height*factor)),Image.Resampling.LANCZOS)
    backdrop.paste(im,((900-im.width)//2,(600-im.height)//2),im)
    out=io.BytesIO();backdrop.save(out,'JPEG',quality=85,optimize=True)
    key=hashlib.sha256(('binsager-illustration-v1:'+glyph).encode()).hexdigest()[:32]
    filename=key+'.jpg';images[filename]=out.getvalue()
    bank.append(dict(id=key,file=filename,category=cat,difficulty=level,answer=answer,aliases=aliases,prompt=prompt,source=source,credit='Noto Color Emoji · رسم توضيحي مرخص، وليس صورة فوتوغرافية',license=license,kind='illustration'))
for line in (ROOT/'falcon_illustrations.txt').read_text().splitlines():
    if not line or line.startswith('#'):continue
    if line.startswith('@'):cat=line[1:];continue
    glyph,answer,*aliases=line.split('|')
    pos=sum(q['category']==cat for q in bank)
    # Editorial difficulty: less familiar items explicitly set or medium by default.
    hard={'لاما','غرير','ثعلب الماء','كسلان','ظربان','قندس','ماموث','بيسون','دودو','أورانغوتان','كركدن','كونغا','ماتريوشكا','ماجونغ','مواي','توري','إنبيق','طبق بتري','ميني ديسك','قرص مرن','بيجر','لاكروس','كرلنغ','بيغل','بريتزل','أونيغيري','دانغو','دامبلنغ','كعك القمر','مونوريل','حافلة كهربائية','تربيع أول','محاق','قرص طائر','كركند','أكورديون','ساري','كيمونو','ناي','بيدق','معداد','ملزمة','ورقة القيقب','نفل رباعي'}
    common={'تفاح أخضر','كمثرى','برتقال','ليمون','موز','بطيخ','عنب','فراولة','كرز','أناناس','طماطم','بطاطس','جزر','خيار','كلب','قط','بقرة','جمل','فيل','أسد','حصان','مسجد','الكعبة','كرة قدم','كرة سلة','هاتف محمول','سيارة','حافلة','طائرة','مفتاح','قفل','باب','مقص','مرآة','بطارية','مصباح كهربائي','فاكس','كاميرا','تلفزيون','تاج'}
    level='hard' if answer in hard or pos%8==7 else 'easy' if answer in common or pos%3==0 else 'medium'
    add(glyph,answer,aliases,cat,'ما اسم الشيء في هذا الرسم؟',level)
# Use only selected widely recognised sovereign-state flags. Omit highly similar
# pairs, disputed flags, recent redesigns, and territories.
countries=json.load(open('/usr/share/iso-codes/json/iso_3166-1.json'))['3166-1']
trans=gettext.translation('iso_3166-1','/usr/share/locale',languages=['ar'])
codes=set('AE SA OM KW QA BH JO IQ EG LB PS YE SD LY TN DZ MA MR SO DJ KM US CA MX BR AR CL PE CO VE EC BO PY UY CR PA CU DO HT JM GT HN NI SV BZ BS BB TT GD DM LC VC AG KN GY SR GB FR DE ES PT IT CH AT BE NL LU IE DK NO SE FI IS PL CZ SK HU RO BG GR AL HR SI RS BA ME MK MT CY EE LV LT UA MD BY GE AM AZ TR RU KZ KG UZ TJ TM MN CN JP KR KP IN PK BD LK NP BT MV ID MY SG TH VN KH LA MM PH TL BN AU NZ PG FJ WS TO VU SB KI TV NR PW FM MH IL IR ZA NG KE ET GH SN ML NE BF CI BJ TG GN GW SL LR GM CV CG CD GA CM GQ CF TD RW BI UG TZ MZ AO ZW ZM BW NA SZ LS MW MG MU SC ST ER'.split())
common=set('AE SA OM KW QA BH JO IQ EG LB MA TN DZ US CA BR AR GB FR DE ES IT CH TR RU IN CN JP KR AU'.split())
alias={'FM':('ميكرونيزيا','ولايات ميكرونيزيا المتحدة'),'HU':('المجر','هنغاريا'),'AE':('الإمارات','الإمارات العربية المتحدة'),'SA':('السعودية','المملكة العربية السعودية'),'GB':('المملكة المتحدة','بريطانيا'),'US':('الولايات المتحدة','أمريكا','الولايات المتحدة الأمريكية'),'KR':('كوريا الجنوبية','جمهورية كوريا'),'KP':('كوريا الشمالية',),'RU':('روسيا','الاتحاد الروسي'),'CZ':('التشيك','جمهورية التشيك'),'VN':('فيتنام',),'TZ':('تنزانيا',),'BO':('بوليفيا',),'VE':('فنزويلا',),'IR':('إيران',),'MD':('مولدوفا',),'BN':('بروناي',),'PS':('فلسطين',),'CD':('الكونغو الديمقراطية','جمهورية الكونغو الديمقراطية'),'CG':('جمهورية الكونغو','الكونغو برازافيل'),'CI':('ساحل العاج','كوت ديفوار'),'CV':('الرأس الأخضر','كابو فيردي'),'SZ':('إسواتيني','سوازيلاند'),'MK':('مقدونيا الشمالية',),'LA':('لاوس',),'SY':('سوريا',),'NL':('هولندا','الأراضي المنخفضة')}
for row in countries:
    code=row['alpha_2']
    if code not in codes or code in {'TD'}:continue
    names=alias.get(code,(trans.gettext(row['name']),))
    if not re.search('[ء-ي]',names[0]) or len(names[0].split())>8:continue
    glyph=''.join(chr(0x1f1e6+ord(c)-65) for c in code)
    add(glyph,names[0],list(names[1:]),'أعلام الدول','علم أي دولة يظهر في الرسم؟','easy' if code in common else 'medium' if code in set('NO SE FI PL PT GR EG KE ID MY TH PH PE CL CO MX IE UA IL IR NE'.split()) else 'hard')
(ROOT/'falcon_extra.json').write_text(json.dumps(bank,ensure_ascii=False,indent=1))
with zipfile.ZipFile(ROOT/'falcon_extra.zip','w',compression=zipfile.ZIP_STORED) as z:
    for name,content in sorted(images.items()):z.writestr(name,content)
    z.writestr('LICENSE-NOTO.txt',Path('/usr/share/doc/fonts-noto-color-emoji/copyright').read_text())
print(len(bank),Counter(q['category'] for q in bank), 'bytes', (ROOT/'falcon_extra.zip').stat().st_size)

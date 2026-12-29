# V7.3.0 — تحدي القمم والثيم الموحد

- اعتماد تحدي القمم في «الجواب النادر» الفردي والجماعي والدوري: 7 جولات و25 ثانية افتراضياً، والتحدي اليومي ثابت 7/25؛ يحتفظ التحدي المفتوح بإعدادات الجولات والفئات. نقاط 0/10/15/30/60/85/100، الارتفاع 10 أمتار لكل نقطة، لا مضاعفة أو تأثير لتكرار الآخرين. الكشف بعد المؤقت، اختيار مميز وتصفح مرادفات الأجوبة، مراجعة الجولات لكل لاعب.
- اقتراح تصحيح خاص مرة واحدة في كل جولة قبل انتهاء المؤقت: تطابق إملائي قريب (تعديل حرف واحد)، أو كلمة كاملة مميزة من جواب متعدد الكلمات إن كان التطابق فريداً. القبول صريح، الرفض يعيد النص للتعديل، لا اقتراح عند الغموض ولا للحساب، لا توقف للمؤقت. المرادفات المعتمدة تقبل مباشرة؛ لا تُكشف الأجوبة للآخرين قبل النتيجة.
- بنك 531 مدخلاً، 518 غير حسابية، يشمل بنك 524 السابق و7 أسئلة عربية من التدريب المعتمد مشتركة في سجل المواضيع عند التطابق. النقاط تقدير تحريري؛ في البنك السابق نسب شيوع حسابية تقريبية حسب ترتيب تحريري وليست بيانات لاعبين، والأسئلة السبعة لا تعرض نسبة مصطنعة. التدريب المستقل يبقى في /rare-preview.
- ثيم «القمم» موحد: صفحة الدخول وبطاقات اختيار اللعبة، الثيم الداكن الافتراضي مع خيار فاتح، جميع الألعاب والدوري وشاشة العرض، ترتيب ونقاط على اليسار في الشاشات الكبيرة، عرض مبسط على الهاتف. لا تغيير لقوانين أو نقاط بقية الألعاب ولا لسجل Google Sheets/Apps Script أو الاستضافة.
- تحقق: 44 اختبار Python محلياً، وفحص JavaScript وNode؛ يُفحص Chromium من CI على الهواتف 360/390/412 والشاشة 1920×1080. لا دمج قبل نجاح الاختبارات وفحص النشاط؛ الغرف في الذاكرة، إعادة تشغيل Render قد تفقد الغرف الخاملة.

# V7.2.2-preview — تحدي القمم (نسخة تجريبية للجواب النادر)

- اختيار «الجواب النادر» ثم «جرّب تحدي القمم»، أو المسار `/rare-preview`. تجربة فردية عربية مستقلة، سبع جولات و25 ثانية للجواب بعد 3 ثوانٍ للاستعداد. لا تستبدل التحدي اليومي أو الغرف أو الدوري.
- درجات تحريرية 0/10/15/30/60/85/100، أقصى مجموع 700؛ الارتفاع 10 أمتار لكل نقطة. لا إحصاء فعلي لشيوع الأجوبة ولا ترتيب عالمي. الأسئلة السبعة ثابتة وأصلية، 255 جواباً أساسياً و225 صيغة مرادفة؛ الأجوبة غير المدرجة قد تحتاج مراجعة. يوجد تدريب قابل للإعادة ومراجعة مفصلة بعد النتيجة.
- التخزين محلي لهذا المتصفح فقط، لا إرسال للنتائج إلى الخادم ولا تغيير لملفات Google Apps Script أو بنك الأسئلة أو حسابات النقاط في اللعبة الحالية. التصميم والهوية أصليان. لا ترقية للاستضافة.
- التحقق: `python -m unittest -v test_quiz test_v7`، `node test_gas.js`، `python browser_test.py` (يشمل المسار الجديد من البداية إلى نتيجة 410/700، انتهاء المهلة، المراجعة والاستعادة على الهاتف 390px وشاشة 1920px). لا دمج قبل نجاح CI والتحقق من عدم وجود نشاط لعب جماعي؛ الغرف في الذاكرة.
- الإصدار تجريبي لاختبار بن صقر قبل أي قرار بدمجه في قواعد اللعب الجماعي أو تعميم البنك.

# V7.2.1-rc2 — توسعة المحتوى وإصلاح المخزون (منشور 29 ديسمبر 2026)

- [الموقع الرسمي](https://binsager.onrender.com/) · [نسخة الموقع الحية](https://binsager.onrender.com/version) تعرض 7.2.1-rc2 و7 ألعاب.
- [الالتزام المنشور](https://github.com/ozaabi/binsager-games/commit/427e947a4cbe98c16c9a9091dc12dd3c128e0b7c) · [طلب الدمج 6](https://github.com/ozaabi/binsager-games/pull/6) · Render live في 02:28 بتوقيت الإمارات على الخدمة المجانية الموجودة.
- 735 أصلاً بصرياً لعين الصقر، منها 132 صورة فوتوغرافية جديدة موثقة، و524 سؤالاً للجواب النادر (511 غير حسابية). تفاصيل المصادر والتراخيص والأعداد لكل فئة في [CONTENT_REPORT.md](CONTENT_REPORT.md).
- Google Apps Script: نشر Version 2 من نفس Web App في 02:27؛ نفس الجدول والرابط وأذونات الوصول والأسرار دون حذف صفوف. اختبار محرر Google للقراءة والتحقق من الأعمدة ناجح.
- قبل النشر: 42 اختبار Python، Node لاختبار توافق السجل، وChromium للهاتف 360/390/412 والبروجكتر 1920×1080 نجحت في [CI 52390615444](https://github.com/ozaabi/binsager-games/actions/runs/52390615444). لم يظهر طلب لعب ناجح في سجل Render خلال 15 دقيقة قبل الدمج؛ لا يمكن استبعاد الغرف الخاملة لأن الغرف لا تزال في الذاكرة.
- بعد النشر على الموقع: تحقق المخزون فعلياً لعين الصقر (735، منها 713 متاحة تلك اللحظة)، الجواب النادر (524، 519 متاحة)، أقرب واحد (1370)، ألّف وجاوب (1564). تجربة فردية من المتصفح: تحدي اليوم، مؤقت 30 ثانية، إرسال سري، نتيجة واستئناف بعد إعادة تحميل، ثم سؤال ثانٍ مختلف. اختبار دوري حقيقي لثلاثة لاعبين في غرفة واحدة: عين الصقر ثم الجواب النادر ثم أقرب واحد؛ نتائج صحيحة/خاطئة بالترتيب، السرية قبل نهاية المؤقت، إعادة الاتصال، ندرة ثابتة وتعادل، عرض النتائج، منع احتساب المرحلة مرة ثانية، والحد الأعلى 300.
- [CI لاحق على الالتزام المنشور](https://github.com/ozaabi/binsager-games/actions/runs/52399148082): Python وNode نجحا، اختبار Chromium قرأ صورة الجولة السابقة قبل انتقال الواجهة. تم تصحيح انتظار الاختبار في [cf0c2d8](https://github.com/ozaabi/binsager-games/commit/cf0c2d86d16513437261b151979d978d46ff41d9)، دون تغيير أي ملف تشغيل. فحص التصحيح: [52400115066](https://github.com/ozaabi/binsager-games/actions/runs/52400115066). تحديث التوثيق والاختبار لا يستلزم إعادة تشغيل Render.
- قيود: بعض الفئات الأصلية ما زالت صغيرة وتخفى عند نفادها؛ صور الشوارع تشمل مناطق وجسوراً، وبنك الأجوبة المفتوحة غير شامل لكل جواب صحيح ممكن. مراتب الندرة تقدير تحريري لا إحصاء عالمي. استعادة الجلسات مستمرة ما دام الخادم يعمل، ولا ادعاء بحفظ الغرف عبر إعادة التشغيل.


# V7.2.1-rc1 — مرشح إصلاح المخزون (غير منشور)

**لا تدمج ولا تنشر هذه النسخة قبل استيفاء أهداف المحتوى، مراجعة الأصول، نجاح CI، والتحقق من سجل الإنتاج.** مبنية على V7.1.0 (0a11588d24d4258e86e00d3cd7d5ee15d2689196) والمرشح المعتمد V7.2.0.

- فحص التوفر قبل عرض الفئات، حجز ذري سبعة أيام، لا حذف للسجل. تفضيل غير المستخدم ثم الأقدم بين المتاح؛ توسعة عند نفاد الفئة، وإعادة الأقدم فقط بموافقة صريحة عندما لا يبقى بديل جديد. منع تكرار المفاتيح/الموضوع داخل المباراة. خطأ الاتصال مستقل (503).
- صور: 603 مدخلات (25 أصلًا سابقًا، 578 رسمًا وعلمًا مرخصًا); الحزمة مضغوطة وغير مكشوفة كمسار ثابت. عرض المصادر بعد الجولة. راجع INVENTORY_REPORT.md لأعداد الفئات والقيود.
- الجواب النادر: ندرة 10/25/50/80، لا سرعة، تقدير تحريري وليس إحصاءً، تحدي يومي 5 أسئلة (2 سهلة، 2 متوسطة، 1 صعبة) دون خصوم. 128 مدخلاً فقط؛ لا يعد هدف 500 منجزاً.
- **تحديث السجل قبل أي نشر:** انشر GoogleAppsScript.gs كإصدار جديد من نفس Web App، لا تغير SHEET_ID/GAME_SECRET أو URL، لا تمسح البيانات. الإصدار الجديد متوافق مع V7.1 القديمة. v2 يستلزم بروتوكول القراءة والحجز؛ اختبار محلي محاكى node test_gas.js لا يثبت وصول الإنتاج.
- أوامر التحقق: python -m unittest -v test_quiz test_v7؛ node test_gas.js؛ python browser_test.py. تفاصيل الاختبارات والأعداد وخطوات النشر في INVENTORY_REPORT.md.
- لا تغيير في خدمة Render المجانية أو متغيرات الأسرار. لا ترقية أثناء غرفة نشطة؛ لا استعادة بعد إعادة تشغيل الخادم حاليًا.

# V7.2.0 — الجواب النادر: الندرة الثابتة والتحدي اليومي

- **نظام أصلي لبن صقر:** الإجابة الصحيحة تأخذ درجة ثابتة من ترتيب البنك التحريري: متداول 10، مميز 25، نادر 50، استثنائي 80؛ الخطأ والغياب 0. لكل سؤال تُوزع الإجابات على أربع شرائح وفق ترتيبها النسبي؛ لا يؤثر التكرار أو وقت الوصول في النقاط. التعادل مشترك. نسبة الشيوع التقديرية = مربع وزن ترتيب الإجابة ÷ مجموع مربعات الأوزان × 100، وليست إحصاء استخدام أو استطلاع رأي. نتائج الغرفة تعرض التكرار الفعلي منفصلاً. لا مضاعفة للجولة النهائية في هذه اللعبة.
- **فردي:** تحدٍ ذاتي حقيقي دون خصوم محاكاة؛ نقاطك تتطابق مع الجماعي لنفس السؤال والإجابة، وملخص لكل جولة. التحدي المفتوح يحتفظ بالإعدادات المعتادة، الفئات، الصعوبة، المؤقت وسجل عدم التكرار الفردي لمدة سبعة أيام. الجماعي يحتفظ بالغرف ذات الأربع أرقام والقائد والتأخر والاستعادة والدوري وشاشة العرض.
- **تحدي اليوم:** فردي موحد لجميع الأجهزة، خمسة أسئلة (سهل، صعب، متوسط، صعب، صعب)، 30 ثانية لكل سؤال دون إيقاف مؤقت، 400 نقطة حد أقصى. يُختار البنك دون حساب من جدول ثابت حتمي بتوقيت الإمارات؛ لا يتكرر سؤال بين سبعة أيام يومية متتالية. التحدي اليومي مستقل عن سجل التحديات المفتوحة لأن جميع الأجهزة تحتاج نفس الأسئلة. نفس الجهاز يتابع المحاولة أو نتيجتها عبر رابط الاستئناف أو زر تحدي اليوم طالما الغرفة موجودة في الذاكرة؛ لا توجد مصادقة أو نتائج عالمية دائمة، وإعادة تشغيل Render أو مسح بيانات المتصفح يسمح بمحاولة جديدة. لا تغيير على Google Sheets أو الأسرار أو الخطة المجانية.
- بنك الأسئلة العربي الأصلي الحالي: 72 سؤالاً (59 ثقافة عامة و13 حساباً اختيارياً)، مع المصادر وقائمة المرادفات. لا تعرض الأسئلة القادمة أو درجة الإجابة أو قائمة الحلول عبر واجهة اللعب قبل انتهاء المؤقت؛ البنك في المستودع العام بطبيعته ليس سرياً. أسلوب الندرة تقدير تحريري لا يصلح كقياس إحصائي.
- تحقّق محلي: `python -m unittest -v test_quiz test_v7` — 32 اختباراً ناجحاً، وتشمل استقرار النقاط مع التكرار، الشيوع التقديري، دورة التحدي اليومي، جميع الألعاب، الاستئناف والخصوصية. فحص JavaScript بـ `node --check`. اختبار Chromium الموسع موجود في `browser_test.py` وCI؛ لا يعد التحقق المحلي الكامل مؤكداً إذا كان الملف التنفيذي للمتصفح غير متاح.
- لا يُنشر مرشح التحديث على الإنتاج قبل نجاح CI والتحقق من عدم وجود لعب جماعي نشط. غرف المنصة في الذاكرة وستُفقد بإعادة التشغيل.

# V7.1.0 — الجواب النادر واللعب الفردي (دفعة جاهزة للتحقق)

- سبع ألعاب جماعية، مع الجواب النادر في القائمة والدوري (2–7 ألعاب). أسئلة عربية مفتوحة محددة المجال: 72 سؤالاً أصلياً، 59 ثقافة عامة و13 ذكاء وحساب اختياري. المصادر والمرادفات الخاصة بكل سؤال داخل `rare_bank.py`.
- جواب سري واحد، مؤقت 30 ثانية افتراضياً (15/30/45/60/90)، لا كشف للجواب أو النتيجة حتى انتهاء العداد ولو أجاب الجميع. الحساب الكسري الدقيق: 12 ÷ عدد أصحاب الجواب الصحيح المعتمد؛ العرض إلى 3 منازل، الخطأ والغياب صفر. التعادل مشترك دون توقيت؛ لا مضاعفة في الجولة الأخيرة الصعبة. تظهر إجابات الجميع الصحيحة ثم الخطأ ثم الغياب وأعداد التكرار على الهاتف وشاشة العرض.
- فردي: لا رمز غرفة أو انتظار. عين الصقر ذاتية (5 نقاط للصحيح)، لا تجاوب مثلي مع القائد الإلكتروني و4 خصوم محاكاة (نقطة لكل جولة نجاة، تعود الخصوم عندما يخرجون جميعاً)، أقرب واحد مع 4، منو المختلف وبرا السالفة وألّف وجاوب مع 3، والجواب النادر مع 5 خصوم افتراضيين معلنين. تفضيلات الندرة المحاكاة ليست بيانات شيوع عالمية. تحدي خاص برمز وصول عشوائي غير ظاهر؛ الاستئناف من نفس المتصفح ما دامت الجلسة موجودة بالخادم. لا نتائج فردية في الدوري؛ الدوري والبروجكتر للغرف الجماعية.
- الفردي يحتفظ بسجل منع التكرار 7 أيام منفصلاً لكل جهاز مجهول، في نفس سجل الأسئلة القائم. بنكا تدريب أصليان للأسئلة المختلفة والتلميحات؛ لا تغيير في بنك المجموعة ولا في قواعد الألعاب الست الجماعية.
- حدود الجولات الفردية: منو المختلف 12 وبرا السالفة 20، وبقية الألعاب حسب البنوك والإعدادات. قد ينفد بنك فئة بعينها خلال أسبوع؛ لا إعادة أسئلة مخالفة للسجل.
- التحقق المحلي: `python -m unittest -v test_quiz test_v7` (30 اختباراً؛ يشمل 24 اختباراً سابقاً بعد تحديث توقع الإصدار وتوسيع اختبار جميع الألعاب). فحص JavaScript، واختبار المتصفح `python browser_test.py` يستخدم Chromium مع هواتف 360/390/412 وشاشة 1920×1080. لا يعتبر هذا السجل إثبات نشر؛ يُتحقق من نتيجة CI وRender قبل اعتماد الإنتاج.
- غرف النسخة الحالية في الذاكرة؛ لا تنشر أثناء وجود لعب جماعي نشط. لا تغيير لخطة Render المجانية أو أسرار التخزين.

# لا تجاوب مثلي
تشغيل محلي: python server.py (Python 3.10+)، ثم افتح http://localhost:8080. للهواتف على الشبكة نفسها استخدم عنوان IP للحاسوب والمنفذ 8080 وافتح المنفذ في الجدار الناري إن لزم.
للنشر العام: ارفع المجلد إلى مستودع Git ثم أنشئ خدمة Docker واحدة على منصة مثل Render (https://render.com/docs/docker). استخدم الرابط HTTPS الذي توفره المنصة. لا تستخدم أكثر من نسخة خادم لأن الغرف في الذاكرة فقط. إعادة تشغيل الخادم تمسح الغرف. لا يوجد حساب مطلوب للاعبين.
القائد البشري لا ينافس؛ في الوضع الإلكتروني ينافس منشئ الغرفة. عدم الإجابة يستبعد اللاعب، وإذا خرج الجميع تبقى المجموعة كما هي. إذا لم يجب القائد البشري في الوقت المحدد يختار النظام إجابة. المطابقة إملائية وليست دلالية ولا تتحقق من صحة الإجابات. الأسئلة 250 مع إجابات نموذجية للقائد الإلكتروني. لا توجد مؤثرات صوتية أو مراجعة يدوية في هذه النسخة. لم يختبر الحمل عند 100 لاعب أو على أجهزة حقيقية.

## V3.1 Google Sheets history
Create a private Google Sheet, open Extensions > Apps Script, paste GoogleAppsScript.gs. In Project Settings > Script Properties set SHEET_ID (from spreadsheet URL) and GAME_SECRET (random long secret). Deploy as Web app, execute as Me, access Anyone. In Render set GAME_SHEETS_URL to /exec URL and GAME_SHEETS_SECRET to same secret. Never commit secret. Both games reserve exact prompt text for 7 days; pairs also reserve pair ID. No player data is sent. Without both settings local SQLite is used and is not persistent on free Render. If configured but remote fails, rounds fail closed. Question bank remains JSON; editing in Sheets is not implemented.


## Binsager Games V6.1 — 25 December 2026
- Five games (six modes including human/electronic leaders). Existing three games retain their scoring and game flows; all new rooms use a unique 4-digit numeric code (1000–9999). Rooms are held in memory as before; inactive rooms expire after 24 hours.
- Two server-side quiz games: closest numerical estimate and authored answer/choice voting.
- 1,000 distinct prompts per new game evaluated deterministically from curated facts and original scenario/riddle templates. Sources include IUPAC, NASA, World Bank, UN geographic names, NIST, and the UAE government. The question bank includes generated arithmetic scenarios, not 2,000 independently sourced trivia facts; the reference for computed scenarios is the calculation and relevant educational source. Some geographic and vocabulary prompts share a theme. Data snapshots are explicitly dated or approximate where appropriate. New prompts can be added in `quiz_bank.py`.
- Final round multiplies all points (including penalties); ties share ranks, and exact guesses replace the standard rank reward. Closest risk is once per match, can be toggled until submission, consumes on submission/timeout and doubles reward or gives -2 before final-round doubling. Compose groups equivalent answers, uses exact rational scores and rounds only for display; each authored option gets one point per vote split among its authors. System fillers are anonymous and only used to reach 4 options. Host penalties after reveal subtract one base point and forfeit the moderated author's earned persuasion share; undo restores it. Wrong votes do not earn points. Exact/known equivalent correct responses request a replacement within the same timer.
- Host-only pause/resume, custom rounds/timers/categories, late joins enter next round with 0, rejoin by same room/name, host moderation and leaderboard. The existing same-name recovery trust model is retained; use the game with trusted family/friends. No new Google Sheet columns or environment variables. Existing storage keys reserve prompt text for 7 days globally; if Google Apps Script is configured but unavailable, starting a round fails closed. With only SQLite on free Render, reservation history is not durable across restarts.
- Local checks: `python -m unittest -v test_quiz`; `python server.py` then open `http://localhost:8080`. Python 3.10+. Dockerfile uses 3.12. Do not add extra instances while rooms are in memory.
- Deploy: upload all seven V6 patch files (Dockerfile, server.py, index.html, quiz.py, quiz_bank.py, test_quiz.py, README.md) together on main. Keep all other files unchanged. Render auto-deploys when configured. No secrets in this patch.

## V6.1
- كل الألعاب: اختيار الصعوبة قبل إنشاء الغرفة (سهل/متوسط/صعب؛ الافتراضي صعب). كل عشر جولات عادية تستهدف 8 من المستوى المختار و1 من كل مستوى آخر بترتيب عشوائي. عند نفاد أسئلة المستوى المستهدف، تستخدم أسئلة غير مكررة من أقرب مستوى متاح.
- الجولة الأخيرة في الألعاب ذات عدد جولات محدد صعبة حصراً؛ عند نفاد الأسئلة الصعبة المتاحة لا تُستبدل بسؤال أسهل. لا تجاوب مثلي تنتهي بالإقصاء، دون جولة أخيرة محددة سلفاً. لا تغيير لنظام النقاط.
- ألّف وجاوب: مرحلة نقاش مفتوحة بعد إرسال الإجابات، ثم يبدأ القائد التصويت يدوياً.

## V6.3 — Culture, category turns and optional sounds
- Official deployment: https://binsager.onrender.com/
- 1,336 prompts in أقرب واحد and 1,502 in ألّف وجاوب, including 700 added entries across both games. Count includes old question bank; new authored questions are based on football records, historical dates and Islamic knowledge, not new arithmetic templates. Numerical and word variants of the same fact can appear in both games.
- Football archive includes UEFA European Cup and Champions League (titles through 2025/26), World Cup through 2022, EURO through 2024 and AFC Asian Cup through the 2023 edition. Historical facts have dated cutoffs; scores distinguish match goals and penalty shootouts. Sources are revealed after each round. No live scraping in gameplay.
- All generated calculations were moved into the opt-in "ذكاء وحساب" category. Default question mix is weighted toward football, history, Islamic knowledge and other sports, while preserving the difficulty queue and hard final. A narrow category can be exhausted by seven-day shared history.
- Fixed category selection or per-round category selection in both trivia games. If rounds < active players at match start, host chooses every round. Otherwise randomly assign each active player one turn before random assignment for additional rounds. Late joiners can take a future unassigned turn. The host can choose on behalf of an unavailable player; server validates all choices. Questions begin only after a valid category choice.
- Optional local Web Audio UI sounds: three start cues, three countdown presets, preview controls, and mute; stored per device. One question cue per round, one tick per second 5–1, no ticks while paused. Mobile browsers may require a touch before sound plays.
- Unit tests: python -m unittest -v test_quiz. In-memory room state and Google Sheets configuration are unchanged.

## V7.0-rc1 — عين الصقر، دوري بن صقر وشاشة العرض (26 ديسمبر 2026)
نسخة تجريبية مرشحة، مبنية على V6.3 (804553bf1f5da85b7bbfb797eec5423f1d581e2e). لا تنشر على main قبل نجاح التحقق الكامل.

- **عين الصقر:** صورة مشتركة، 30 ثانية، ثلاث محاولات متميزة بفاصل ثانية؛ الرد محايد حتى نهاية الجولة. أول إجابة صحيحة لكل لاعب فقط، 5/3/2/1 نقاط، بلا مضاعفة، والفوز بالمجموع ثم مجموع أزمنة الإجابات الصحيحة بالمللي ثانية (أو تعادل مشترك). الأسماء البديلة والأخطاء المقبولة محددة لكل صورة، دون مطابقة تقريبية يمكنها دمج كلمات مختلفة. تحجز الصور بسجل الأسئلة لمدة 7 أيام. الجولة النهائية صعبة. 25 صورة أولية مرخصة تشمل شعارات جزئية، طرقاً ومناطق ومعالم، صوراً تاريخية، تفاصيل أشياء، سيارات، وخرائط بلا أسماء. التوثيق والترخيص والائتمان في `falcon_bank.json`؛ تظهر المصادر بعد النتيجة. الصور مخزنة محلياً بأسماء عشوائية وتُرسل من مسار مؤقت لكل جولة.
- **الدوري:** 2–6 ألعاب مختلفة (3 افتراضياً)، ترتيب يحدده القائد، غرفة وأسماء وجلسات ثابتة. قائد إلكتروني في لعبة الإقصاء كي يشارك جميع اللاعبين. يحتسب ترتيب كل لعبة حسب قواعدها الأصلية، وموضع الخروج في الإقصاء. قاعدة التطبيع: 100 × (N − المركز + 1) ÷ N؛ متوسط المراكز عند التعادل (مثال 10 لاعبين: 100، 90، 80…10؛ تعادل الأولين 95 لكل منهما). تعتمد كل مرحلة مرة واحدة فقط؛ الترتيب التراكمي يظهر بين الألعاب، ويبلغ الحد الأعلى 300 نقطة في دوري ثلاث ألعاب. الملتحق متأخراً ينتظر اللعبة التالية برصيد سابق صفر؛ المنسحب لا يتوج ويأخذ صفراً في لعبته الحالية، يحتفظ بنقاط المراحل المكتملة. يمكن للقائد تجاوز مرحلة تعذر استكمالها بسبب الانسحاب دون منح نقاط، من واجهة الدوري، بعد بدء الدوري.
- **شاشة العرض:** افتح رابط «شاشة العرض» من داخل الغرفة أو `/display?room=1234`، ثم اضغط ملء الشاشة. لا تتطلب رمز جلسة لاعب ولا تتيح التصويت/الإجابة/التحكم. تتلقى فقط بيانات عامة مسموحاً بها حسب المرحلة.
- **الخصوصية والقيود:** لا تظهر الإجابة أو المصدر في API أو HTML قبل انتهاء عين الصقر؛ مستودع GitHub العام لا يصلح لحماية بنك الصور من شخص يبحث في الشفرة أو يجري بحثاً عكسياً عن الصور؛ هذا تطبيق عائلي موثوق، وليس نظام اختبارات مراقبة. استعادة الاسم/الغرفة تعمل كما في V6.3 وليست مصادقة آمنة ضد انتحال الاسم. لا تتجاوز سعة بنك الصور المحدودة، وقد يتعذر الحجز إذا نفدت صور الأسبوع أو الصور الصعبة، خصوصاً في الفئات الضيقة. لا تغييرات على أسرار Google Sheets أو بنية التخزين أو تكلفة Render. الغرف في ذاكرة عملية واحدة كما قبل.
- **تحقق محلي:** `python -m unittest -v test_quiz test_v7`. اختبار إضافي بالمتصفح: `pip install playwright==1.51.0` ثم `python -m playwright install chromium` و`python browser_test.py`؛ هذا الاختبار مصمم للتحقق من هواتف 360–412px وشاشة 1920×1080.
- **النشر:** يشمل جميع ملفات التغيير والصور وDockerfile، دون إضافة خدمة Render أو متطلبات تشغيل مدفوعة. راجع نتيجة CI للمرشح قبل الدمج؛ الاختبار البصري والنشر على الموقع الرسمي ليسا مؤكدين بمجرد وجود هذه النسخة في الفرع.


## V7.0-rc2 — إجابة واحدة في عين الصقر (27 ديسمبر 2026)
- لكل لاعب إجابة واحدة صالحة وسرية في الجولة، صحيحة أو خاطئة. تُقفل على الخادم فور إرسالها وتختفي خانة الإجابة؛ إعادة الاتصال لا تعيد المحاولة. أخطاء الإدخال (فارغ/غير صالح) لا تُحتسب إجابة.
- لا تغيير في الـ30 ثانية، ترتيب الوصول 5/3/2/1، بنك الصور، الصعوبة، الدوري أو الألعاب الأخرى. لا يُكشف الصواب إلا بعد انقضاء الوقت.
- اختبارات انحدار: منع الإجابة الثانية حتى لو كانت الأولى خاطئة، منع الإرسال المتزامن المكرر، إعادة الاتصال وفتح إجابة جديدة في الجولة التالية، والتحقق من اختفاء حقل الإجابة على الهاتف.


## V7.0-rc3 — إجابات عين الصقر بالعربي ونتائج مفصّلة (27 ديسمبر 2026)
- في نهاية الجولة تظهر كل إجابة كما كتبها اللاعب: الصحيحة في الأعلى بترتيب سرعة الوصول مع الزمن والنقاط، والخاطئة تحتها منفصلة مع صفر نقطة، ومن لم يجب مذكور في سطر مستقل. تظهر النتائج نفسها على الهواتف وشاشة العرض فقط بعد انتهاء المؤقت.
- قبول الحروف العربية والتشكيل والأرقام في أسماء الموديلات؛ تُرفض الكلمات الإنجليزية والمختلطة من الخادم دون استهلاك الإجابة الوحيدة. أضيفت صيغ عربية لاسم جي 500 وطوبقت الأرقام العربية والغربية في المطابقة.
- لا تغيير في التوقيت والنقاط والسرية والدوري أو الألعاب الأخرى. اختبارات HTTP تشمل ترتيب النتائج وإظهار النص الأصلي وتطابق شاشة العرض وعدم كشف الإجابات أثناء الجولة ورفض الإدخال غير العربي. اختبار Chromium يتحقق من الأقسام الجديدة على الهاتف وشاشة العرض.

// Splicairn site: language, theme, install command, features contact sheet. English lives in the HTML.
const AR = {
 docTitle: 'Splicairn · وكلاء البرمجة لديك لا يبدؤون من الصفر أبدًا',
 skip: 'تخطَّ إلى المحتوى',
 brand: 'الصفحة الرئيسية لـ Splicairn',
 nav: 'الأقسام',
 navHow: 'طريقة العمل',
 navFeatures: 'المزايا',
 navAgents: 'الوكلاء',
 navPrivacy: 'الخصوصية',
 navFaq: 'الأسئلة الشائعة',
 h1: 'وكلاء البرمجة لديك لا يبدؤون من الصفر أبدًا.',
 lede: 'يحتفظ Splicairn على جهازك بذاكرة لقرارات مشروعك وقواعده ومهامه، ويسلّم كل جلسة جديدة لوكيل البرمجة الجزء الذي تحتاجه منها، مع مصادره.',
 install: 'تثبيت Splicairn',
 os: 'نظام التشغيل',
 win: 'Windows',
 nix: 'macOS وLinux',
 copy: 'نسخ',
 copied: 'نُسخ',
 copyStatus: 'نُسخ الأمر إلى الحافظة.',
 copyBlocked: 'النسخ محظور هنا. الأمر محدَّد: اضغط Ctrl+C.',
 needs: 'يتطلب uv أو pipx أو Python 3.11 أو أحدث.',
 try: 'جرّب العرض التجريبي',
 gh: 'اعرضه على GitHub',
 demoNote: 'يعمل العرض التجريبي في متصفحك بمشروع نموذجي خيالي.',
 proof: 'لقطات من التطبيق',
 a1: 'الصفحة الرئيسية في Splicairn: الخطوة التالية وآخر جلسات الوكلاء وقائمة المراجعة لمشروع Dispatch النموذجي.',
 f1: 'الرئيسية',
 a2: 'قائمة المراجعة بقرارات وقواعد ومهام مقترحة، لكلٍّ منها مصدرها وزرّا الاعتماد والاستبعاد.',
 f2: 'قائمة المراجعة',
 a3: 'اسأل الذاكرة: إجابة من جمل مقتبسة، لكلٍّ منها سجلّها ومصدرها.',
 f3: 'اسأل الذاكرة',
 a4: 'الموجز الحيّ، مبنيّ من الذاكرة المعتمدة مع مصدر لكل جزء.',
 f4: 'الموجز الحيّ',
 a5: 'عرض الذاكرة: القرارات والقواعد والمهام التي احتفظ بها المشروع.',
 f5: 'الذاكرة',
 a6: 'الصفحة الرئيسية بالعربية بتخطيط من اليمين إلى اليسار.',
 a7: 'أسفل الصفحة الرئيسية: آخر جلسات الوكلاء والقرارات التي تأثرت بالتغييرات والمهام المفتوحة والقواعد السارية وحالة الموجز واتصالات الوكلاء.',
 a8: 'الإعدادات: تبقى الشيفرة والذاكرة والفهارس على هذا الجهاز في قاعدة بيانات لكل مشروع، مع فحص سلامتها ووضع البحث.',
 f6: 'الرئيسية بالعربية',
 howH: 'اضبطه مرة واحدة، ثم تابع عملك.',
 s1h: 'التثبيت',
 s1p: 'شغّل أمر التثبيت، ثم الإعداد الموجَّه. يختار مجلد المشروع ويبني الفهرس ويطرح سؤالًا أول.',
 s2h: 'الربط',
 s2p: 'فعّل التشغيل التلقائي لـ Claude Code. يعرض التغيير الدقيق في الإعدادات قبل كتابته. ويتصل باقي الوكلاء عبر MCP.',
 s3h: 'تابع العمل',
 s3p: 'تبدأ كل جلسة جديدة بحزمة ذاكرة قصيرة مع مصادرها. وعند انتهاء الجلسة، تنتظرك في قائمة المراجعة القرارات والقواعد والمهام التي وردت فيها.',
 featH: 'ذاكرة تدير نفسها',
 featLede: 'اختر إطارًا لتراه عن قرب.',
 featTabs: 'المزايا',
 t1: 'التشغيل التلقائي',
 t2: 'الموجز الحيّ',
 t3: 'قائمة المراجعة',
 t4: 'اسأل',
 t5: 'غرفة التحكم',
 t6: 'محلي وخاص',
 t7: 'العربية والإنجليزية',
 diag: 'خطافات التشغيل التلقائي',
 d1a: 'تبدأ الجلسة',
 d1b: 'حزمة ذاكرة مع مصادرها',
 d2a: 'مع كل طلب، إن اخترت ذلك',
 d2b: 'ذاكرة ذات صلة',
 d3a: 'قبل ضغط السياق، وعند التوقف',
 d3b: 'نقطة حفظ وقائمة المراجعة',
 d4a: 'تنتهي الجلسة',
 d4b: 'نقطة حفظ وقائمة المراجعة وموجز محدَّث',
 p1h: 'كل جلسة تبدأ مطّلعة وتنتهي موثَّقة',
 p1p: 'يثبّت Splicairn خطافات على مستوى المشروع في Claude Code. تبدأ الجلسة بحزمة ذاكرة موثّقة بالمصادر. وقبل ضغط السياق، وعند توقف الجلسة أو انتهائها، تُحفظ نقطة حفظ ويذهب ما ورد فيها إلى قائمة المراجعة. يُعرض تغيير الإعدادات قبل كتابته، ويزيله أمر واحد.',
 p2h: 'موجز يقرؤه وكلاؤك بأنفسهم',
 p2p: 'موجز موثّق من ثمانية أجزاء: الغرض والبنية والأعراف والقواعد السارية والقرارات الحالية والمهام المفتوحة والتغييرات الأخيرة والمزالق المعروفة. يُكتب في كتلة محدَّدة داخل CLAUDE.md أو AGENTS.md أو قواعد Cursor أو تعليمات Copilot أو GEMINI.md، ويُعرض الفرق قبل كتابة أي شيء.',
 p3h: 'لا شيء يصبح ذاكرة من دونك',
 p3p: 'تنتظر مع مصدرها الاقتراحاتُ القادمة من جلسات الوكلاء ورسائل الإيداع وسجلات القرارات المعمارية (ADR) وملفات التعليمات وتعليقات TODO. اعتمد كل اقتراح أو استبعده.',
 p4h: 'إجابات بكلمات المشروع نفسه',
 p4p: 'اطرح سؤالًا لتحصل على جمل مقتبسة حرفيًا من الذاكرة، لكلٍّ منها سجلّها ومصدرها. وإن لم تحمل الذاكرة إجابة، يقول ذلك صراحة.',
 p5h: 'يفتح على الخطوة التالية',
 p5p: 'تجمع الصفحة الرئيسية آخر جلسات الوكلاء والقرارات التي تأثرت بالإيداعات الجديدة والمهام المفتوحة والقواعد السارية والموجز في ملف كل وكيل واتصال كل وكيل. تكون للقراءة فقط ما لم تشغّل التطبيق في وضع الإدارة.',
 p6h: 'محلي من الأساس',
 p6p: 'الذاكرة قاعدة بيانات SQLite على جهازك. لا حساب ولا مفتاح API ولا استدلال مستضاف. يستمع خادم التطبيق على 127.0.0.1 فقط ويتحقق من مصدر كل طلب.',
 p7h: 'بالعربية والإنجليزية بالكامل',
 p7p: 'التطبيق مترجم بالكامل، بتخطيط من اليمين إلى اليسار في العربية. ولطرح الأسئلة بالعربية أيضًا، ثبّت الإضافة profiles وأضف النموذج متعدد اللغات.',
 reelH: 'شاهده يعمل',
 reelAria: 'جولة في المنتج',
 reelCap: 'جولة قصيرة في التطبيق الحقيقي بمشروع Dispatch النموذجي الخيالي.',
 agentsH: 'يعمل مع وكلائك',
 agentsLede: 'Splicairn خادم MCP قياسي عبر stdio. هذا ما جرى التحقق منه مع كل وكيل.',
 agentsTable: 'دعم الوكلاء',
 thAgent: 'الوكيل',
 thConn: 'طريقة الربط',
 thStatus: 'الحالة',
 c1: 'الخطافات وMCP وCLAUDE.md',
 st1: 'الخطافات مُتحقَّق منها. يتصل MCP بعد موافقتك، ولم تُختبر استدعاءات الأدوات بعد.',
 c2: 'MCP وAGENTS.md',
 st2: 'مُتحقَّق منه: خمس أدوات MCP وAGENTS.md',
 st3: 'يُسجَّل الخادم، ولم يُختبر الاستخدام في المحادثة',
 c4: 'MCP وGEMINI.md',
 st4: 'مُهيَّأ، ويعطّله Gemini في المجلدات التي لم تمنحها الثقة',
 c5: 'MCP وقواعد Cursor',
 st5: 'الإعداد موثَّق، ولم يُختبر',
 c6: 'MCP وتعليمات Copilot',
 anyMcp: 'أي عميل MCP',
 st7: 'MCP قياسي عبر stdio',
 privH: 'ذاكرتك تبقى على جهازك',
 localH: 'ما يبقى محليًا',
 l1: 'تبقى الذاكرة ونسخها الاحتياطية في ملفات على جهازك.',
 l2: 'لا حساب ولا مفتاح API ولا استدلال مستضاف.',
 l3: 'التنزيلات الوحيدة هي أوزان النماذج، مرة واحدة: نحو 110 ميغابايت، و118 ميغابايت إضافية للنموذج متعدد اللغات الاختياري. ويستغني عنها وضع الكلمات المفتاحية.',
 l4: 'يستمع خادم التطبيق على 127.0.0.1 فقط.',
 notH: 'من المفيد معرفته',
 n1: 'تُخزَّن الذاكرة ونسخها الاحتياطية نصًا عاديًا غير مشفَّر.',
 n2: 'تقلّل مرشّحات الأسرار التسريب لكنها قد تفوّت بعض البيانات.',
 n3: 'الذاكرة المسترجعة نص مقتبس من مشروعك، فتعامل معه على أنه غير موثوق.',
 n4: 'قد يرسل الوكيل المتصل السياق الذي يتلقاه إلى مزوّده.',
 faqH: 'أسئلة',
 q1: 'ماذا أحتاج؟',
 ans1: 'Python 3.11 أو أحدث، مثبَّت عبر uv أو pipx أو pip. يجرّبها المثبِّت بهذا الترتيب. لا حاجة إلى بطاقة رسوميات.',
 q2: 'هل تغادر شيفرتي جهازي؟',
 ans2: 'لا يرسل Splicairn نفسه شيئًا. استخدامه الوحيد للشبكة هو تنزيل النماذج لمرة واحدة. وقد يرسل الوكيل الذي تربطه السياق الذي يتلقاه إلى مزوّده.',
 q3: 'هل يغيّر الذاكرة دون أن يسألني؟',
 ans3: 'لا. ما تقترحه الجلسات والإيداعات والملفات ينتظر في قائمة المراجعة حتى تعتمده أو تستبعده.',
 q4: 'ما الملفات التي يكتبها؟',
 ans4: 'ملفات المشروع فقط، وعند طلبك فقط: إعدادات خطافات Claude Code، وكتلة الموجز في ملفات تعليمات الوكلاء، وإعداد MCP حين تطلب من connect كتابته. يعرض كل تغيير الفرق أولًا ويمكن إزالته لاحقًا.',
 q5: 'هل يحتاج إلى بطاقة رسوميات أو اتصال؟',
 ans5: 'لا. تعمل النماذج على المعالج، وبعد تنزيلها لمرة واحدة يعمل كل شيء دون اتصال.',
 q6: 'هل توجد حاوية؟',
 ans6: 'نعم، لنظام Linux على AMD64، بالمعالج فقط:',
 q7: 'كيف أزيله؟',
 ans7: 'أزل الخطافات وكتلة الموجز، ثم أزل الحزمة بالأداة التي ثبّتها بها:',
 tagline: 'ذاكرة لوكلاء البرمجة، على جهازك.',
 footNav: 'المشروع',
 mit: 'رخصة MIT',
 notes: 'ملاحظات هندسية',
 toLight: 'التبديل إلى المظهر الفاتح',
 toDark: 'التبديل إلى المظهر الداكن',
};
const EXTRA_EN = {copied: 'Copied', copyStatus: 'Command copied to the clipboard.', toLight: 'Switch to light theme', toDark: 'Switch to dark theme'};

const root = document.documentElement;
const store = (k, v) => { try { v === undefined ? 0 : localStorage.setItem('splicairn.' + k, v); return localStorage.getItem('splicairn.' + k); } catch { return null; } };
const bindings = [['data-i', null], ['data-i-aria', 'aria-label'], ['data-i-alt', 'alt']];
const EN = {...EXTRA_EN};
for (const [attr, target] of bindings)
 for (const el of document.querySelectorAll(`[${attr}]`)) {
  const key = el.getAttribute(attr).slice(2);
  if (!(key in EN)) EN[key] = target ? el.getAttribute(target) : el.textContent;
 }
const lang = () => (root.lang === 'ar' ? 'ar' : 'en');
const t = key => (lang() === 'ar' && AR[key]) || EN[key] || key;

function applyLanguage(next) {
 root.lang = next; root.dir = next === 'ar' ? 'rtl' : 'ltr';
 for (const [attr, target] of bindings)
  for (const el of document.querySelectorAll(`[${attr}]`)) {
   const value = t(el.getAttribute(attr).slice(2));
   target ? el.setAttribute(target, value) : (el.textContent = value);
  }
 const button = document.querySelector('[data-lang]');
 if (button) { button.textContent = next === 'ar' ? 'English' : 'العربية'; button.lang = next === 'ar' ? 'en' : 'ar'; }
 const video = document.querySelector('#tour video');
 if (video && [...video.textTracks].some(track => track.mode === 'showing'))
  for (const track of video.textTracks) track.mode = track.language === next ? 'showing' : 'disabled';
 for (const track of document.querySelectorAll('#tour track')) track.default = track.srclang === next;
 paintTheme();
}

function paintTheme() {
 const dark = root.dataset.theme === 'dark';
 for (const source of document.querySelectorAll('source[data-light]')) source.media = dark ? 'not all' : 'all';
 const toggle = document.querySelector('[data-theme-toggle]');
 if (toggle) toggle.setAttribute('aria-label', t(dark ? 'toLight' : 'toDark'));
}

document.querySelector('[data-lang]')?.addEventListener('click', () => {
 const next = lang() === 'ar' ? 'en' : 'ar';
 store('language', next); applyLanguage(next);
});
document.querySelector('[data-theme-toggle]')?.addEventListener('click', () => {
 root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
 store('theme', root.dataset.theme); paintTheme();
});
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', event => {
 if ((store('theme') || 'system') !== 'system') return;
 root.dataset.theme = event.matches ? 'dark' : 'light'; paintTheme();
});

// Install command: one visible command per operating system, copied with a drawn tick.
const install = document.querySelector('.install');
if (install) {
 const osButtons = [...install.querySelectorAll('[data-os]')];
 const commands = [...install.querySelectorAll('[data-os-cmd]')];
 const status = install.querySelector('[data-status]');
 const blocked = install.querySelector('[data-blocked]');
 const copy = install.querySelector('[data-copy]');
 const pick = os => {
  for (const b of osButtons) b.setAttribute('aria-pressed', String(b.dataset.os === os));
  for (const c of commands) c.hidden = c.dataset.osCmd !== os;
  blocked.hidden = true;
 };
 const platform = (navigator.userAgentData?.platform || navigator.platform || '').toLowerCase();
 pick(/win/.test(platform) || !platform ? 'win' : 'nix');
 for (const b of osButtons) b.addEventListener('click', () => pick(b.dataset.os));
 let timer;
 copy.addEventListener('click', async () => {
  const code = commands.find(c => !c.hidden).querySelector('code');
  try {
   await navigator.clipboard.writeText(code.textContent);
   copy.classList.add('done'); copy.querySelector('[data-i]').textContent = t('copied');
   status.textContent = t('copyStatus');
   clearTimeout(timer);
   timer = setTimeout(() => { copy.classList.remove('done'); copy.querySelector('[data-i]').textContent = t('copy'); status.textContent = ''; }, 2200);
  } catch {
   const range = document.createRange(); range.selectNodeContents(code);
   const selection = getSelection(); selection.removeAllRanges(); selection.addRange(range);
   blocked.hidden = false;
  }
 });
}

// Features: a tablist of frames. Selection swaps the print instantly; only the marker ring draws.
const tabs = [...document.querySelectorAll('.sheet [role="tab"]')];
const select = (tab, focus) => {
 for (const other of tabs) {
  const on = other === tab;
  other.setAttribute('aria-selected', String(on)); other.tabIndex = on ? 0 : -1;
  document.getElementById(other.getAttribute('aria-controls')).hidden = !on;
 }
 if (focus) { tab.focus(); tab.scrollIntoView({block: 'nearest', inline: 'nearest'}); }
};
for (const tab of tabs) {
 tab.addEventListener('click', () => select(tab, false));
 tab.addEventListener('keydown', event => {
  const i = tabs.indexOf(tab), step = root.dir === 'rtl' ? -1 : 1;
  const moves = {ArrowRight: i + step, ArrowLeft: i - step, Home: 0, End: tabs.length - 1};
  if (!(event.key in moves)) return;
  event.preventDefault();
  select(tabs[(moves[event.key] + tabs.length) % tabs.length], true);
 });
}

applyLanguage(lang());
requestAnimationFrame(() => requestAnimationFrame(() => root.classList.add('drawn')));

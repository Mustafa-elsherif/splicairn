// Interface strings, language and theme.
// One entry per interface string. Stored project text is never passed to this dictionary.
export const catalog=new Map();
export function translations(lines){
 for(const line of lines.trim().split('\n')){
  const [key,en,ar]=line.split('|');
  if(!key||!en||!ar||catalog.has(key))throw Error('Translation '+key);
  catalog.set(key,{en,ar});
 }
}
export function pref(key,fallback){try{return localStorage.getItem('splicairn.'+key)||fallback}catch{return fallback}}
export function rememberPref(key,value){try{localStorage.setItem('splicairn.'+key,value)}catch{}}
export let lang=pref('language',navigator.language.startsWith('ar')?'ar':'en')==='ar'?'ar':'en';
export let theme=pref('theme','system');
export const media=matchMedia('(prefers-color-scheme: dark)');
export function applyLocale(){
 document.documentElement.lang=lang;
 document.documentElement.dir=lang==='ar'?'rtl':'ltr';
 document.documentElement.dataset.theme=theme==='system'?(media.matches?'dark':'light'):theme;
}
media.addEventListener('change',applyLocale);applyLocale();
export function chooseLang(v){lang=v;rememberPref('language',v);applyLocale()}
export function chooseTheme(v){theme=v;rememberPref('theme',v);applyLocale()}
export function t(key){if(!catalog.has(key))throw Error('Translation '+key);return catalog.get(key)[lang]}
export function when(ts){return ts?new Intl.DateTimeFormat(lang,{dateStyle:'medium',timeStyle:'short'}).format(ts*1000):t('never')}
translations(`
home|Home|الرئيسية
projects|Projects|المشاريع
memory|Memory|الذاكرة
agents|Agents|الوكلاء
studio|Context Studio|استوديو السياق
graph|Knowledge Graph|خريطة المعرفة
sessions|Sessions|الجلسات
activity|Activity|النشاط
analytics|Analytics|التحليلات
settings|Settings|الإعدادات
workspace|Workspace|مساحة العمل
insights|Explore|استكشاف
switch|Switch project|تبديل المشروع
menu|Toggle sidebar|إظهار القائمة الجانبية أو إخفاؤها
language|Language|اللغة
theme|Appearance|المظهر
dark|Dark|داكن
light|Light|فاتح
system|System|حسب النظام
local|Local workspace|مساحة عمل محلية
online|Local server available|الخادم المحلي متاح
offline|Server unavailable|الخادم غير متاح
static|Demo|عرض تجريبي
sample|Sample|مثال
readOnly|Read only|للقراءة فقط
search|Search|بحث
palette|Search or run a command|ابحث أو نفّذ أمرًا
allSearch|Search project memory|البحث في ذاكرة المشروع
ask|Ask the memory|اسأل الذاكرة
askInput|Question|السؤال
askHint|Ask about a decision, rule, task or file|اسأل عن قرار أو قاعدة أو مهمة أو ملف
askButton|Ask|اسأل
searching|Searching memory…|جارٍ البحث في الذاكرة…
notInMemory|The memory does not contain an answer to this question.|لا تحتوي الذاكرة على إجابة لهذا السؤال.
missingTerms|Not found in memory|غير موجود في الذاكرة
relatedRecords|Related records|سجلات ذات صلة
askNeural|Quoted verbatim from memory, ranked by the local reranker.|مقتبس حرفيًا من الذاكرة، ومرتّب بنموذج إعادة الترتيب المحلي.
askLexical|Quoted verbatim from memory, ranked by matching words.|مقتبس حرفيًا من الذاكرة، ومرتّب حسب الكلمات المطابقة.
noResults|No matching records. Try another search or filter.|لا توجد نتائج مطابقة. جرّب عبارة أخرى أو غيّر عامل التصفية.
commands|Commands|الأوامر
close|Close|إغلاق
cancel|Cancel|إلغاء
save|Save|حفظ
edit|Correct|تصحيح
delete|Delete|حذف
confirmDelete|Permanently delete this record? Expired records will also be purged.|هل تريد حذف هذا السجل نهائيًا؟ ستُحذف أيضًا السجلات منتهية الصلاحية.
retry|Try again|إعادة المحاولة
copy|Copy|نسخ
copied|Copied to clipboard|نُسخ إلى الحافظة
saved|Saved locally|تم الحفظ محليًا
loading|Loading workspace…|جارٍ تحميل مساحة العمل…
working|Working locally…|جارٍ تنفيذ العملية محليًا…
failed|Operation failed. Check the project and try again.|تعذّر تنفيذ العملية. راجع المشروع وحاول مجددًا.
reconnect|Reopen the full private link printed by your launcher.|افتح الرابط الخاص كاملًا من نافذة التشغيل.
invalid|Check the fields and limits. Remove secrets and unsafe instructions.|راجع الحقول والحدود المسموح بها. أزل الأسرار والتعليمات غير الآمنة.
required|Complete the required fields.|أكمل الحقول المطلوبة.
retryLoad|The source changed. Refresh the project before continuing.|تغيّر المصدر. حدّث المشروع قبل المتابعة.
blockedRules|Resolve stale or conflicting mandatory rules in Memory first.|راجع القواعد الإلزامية القديمة أو المتعارضة في الذاكرة أولًا.
budgetError|Increase the context limits to include every mandatory rule.|ارفع حدود السياق لتضمين جميع القواعد الإلزامية.
modelError|Local weights unavailable. Use keyword search or check your model folder.|ملفات النموذج المحلي غير متاحة. استخدم البحث بالكلمات أو راجع مجلد النماذج.
busy|Another operation is running. Retry shortly.|هناك عملية أخرى قيد التنفيذ. حاول بعد قليل.
clipboard|Copy unavailable. Select the text manually.|تعذر النسخ. حدّد النص يدويًا.
welcome|Welcome to Splicairn|مرحبًا بك في Splicairn
welcomeText|Choose a project to recover decisions, review changes and prepare your next coding session.|اختر مشروعًا لاستعادة القرارات ومراجعة التغييرات وتجهيز جلسة البرمجة التالية.
add|Add local project|إضافة مشروع محلي
try|Try Dispatch|تجربة Dispatch
recent|Recent projects|المشاريع الأخيرة
allowed|Authorized projects|المشاريع المصرّح بها
open|Open project|فتح المشروع
inspect|Inspect project|معاينة المشروع
authorize|Authorize a folder in the terminal|السماح بالوصول إلى مجلد من الطرفية
choose|Choose a folder on this device|اختيار مجلد على هذا الجهاز
pickerHelp|Choose the project in the system dialog on the launcher computer. Access lasts until the server stops.|اختر المشروع من نافذة النظام على جهاز التشغيل. ينتهي الإذن عند إيقاف الخادم.
pickerError|The folder picker is unavailable. Use the terminal command below.|نافذة اختيار المجلد غير متاحة. استخدم الأمر أدناه في الطرفية.
grant|Run this from your trusted environment with an absolute project path. Repeat --project for each folder. Open the new private link.|شغّل الأمر في بيئتك الموثوقة مع المسار الكامل للمشروع. كرّر ‎--project لكل مجلد، ثم افتح الرابط الخاص الجديد.
boundary|Only folders selected in the launcher are available. The browser cannot grant access to another path.|لا تتوفر إلا المجلدات التي اخترتها عند التشغيل. لا يستطيع المتصفح منح صلاحية الوصول إلى مسار آخر.
sampleInfo|A fictional webhook service with a retry decision and a pending task. It stays separate from your projects.|خدمة تجريبية لإرسال الإشعارات، فيها قرار بشأن إعادة المحاولة ومهمة معلّقة. بياناتها منفصلة عن مشاريعك.
emptyProjects|No folders authorized yet. Add your project or explore the sample.|لم يُصرّح بأي مجلد بعد. أضف مشروعك أو استكشف المثال.
privacy|Privacy & storage|الخصوصية والتخزين
preview|Indexing preview|معاينة الفهرسة
previewDetail|Check file names and sizes before reading project content. Hidden files, links, nested repositories, ignored paths and common sensitive names are excluded. Detection is imperfect.|راجع أسماء الملفات وأحجامها قبل قراءة محتوى المشروع. تُستبعد الملفات المخفية والروابط والمستودعات المتداخلة والمسارات المتجاهلة والأسماء الحساسة الشائعة. قد تفوت آلية الفحص بعض الملفات.
privacyDetail|Code, memory and indexes stay on this device in a per-project database. Storage is not encrypted. Keep the private link and backups secure.|تُحفظ الشيفرة والذاكرة والفهارس على هذا الجهاز في قاعدة بيانات لكل مشروع. التخزين غير مشفّر. احمِ الرابط الخاص والنسخ الاحتياطية.
eligible|Candidate files|ملفات مرشّحة
index|Index project|فهرسة المشروع
indexing|Inspecting changes and indexing eligible files…|جارٍ فحص التغييرات وفهرسة الملفات المسموح بها…
refresh|Refresh|تحديث
verify|Verify all file hashes|التحقق من بصمات جميع الملفات
monitor|Monitor changes while this tab is open|مراقبة التغييرات ما دامت علامة التبويب مفتوحة
monitorInfo|Checks this project every 30 seconds while open and visible. Switching projects stops monitoring.|يفحص هذا المشروع كل ٣٠ ثانية ما دام ظاهرًا. تتوقف المراقبة عند تبديل المشروع.
last|Last refresh|آخر تحديث
never|Not yet|لم يحدث بعد
ready|Project refreshed|تم تحديث المشروع
reused|Unchanged|دون تغيير
indexed|Indexed|تمت فهرستها
skipped|Excluded|مستبعدة
overview|Project overview|نظرة عامة على المشروع
resume|Resume last session|متابعة الجلسة الأخيرة
prepare|Prepare context|تجهيز السياق
continue|Continue working|متابعة العمل
nextUp|Next action|الخطوة التالية
newProject|Build your project memory|ابدأ ببناء ذاكرة مشروعك
startText|Inspect files first, then index the project to discover modules, tests and reviewable decisions.|عاين الملفات أولًا، ثم افهرس المشروع للتعرّف على الوحدات والاختبارات والقرارات التي تحتاج إلى مراجعة.
planIntro|Describe the change you want to make. Splicairn will gather current decisions, rules and code references.|صِف التغيير المطلوب ليجمع Splicairn القرارات الحالية والقواعد ومراجع الشيفرة.
review|Review queue|قائمة المراجعة
pendingReview|Review suggested memories|مراجعة الذكريات المقترحة
reviewHelp|These suggestions come from repository text and agent sessions. Check the source before turning a suggestion into project memory.|استُخرجت هذه الاقتراحات من نصوص المستودع ومن جلسات الوكلاء. تحقّق من المصدر قبل إضافتها إلى ذاكرة المشروع.
fromSession|From an agent session|من جلسة وكيل
quoted|Quoted from the source|مقتبس من المصدر
approve|Approve|اعتماد
reject|Dismiss|استبعاد
fromCommits|From git history|من سجل git
fromDecisions|From decision records|من سجلات القرارات
fromAgentFiles|From agent instruction files|من ملفات تعليمات الوكلاء
fromComments|From code comments|من تعليقات الشيفرة
acceptSource|Accept all from this source|اعتماد كل اقتراحات هذا المصدر
acceptSourceAsk|Each suggestion below comes from repository text. Read them before accepting; instructions and constraints will apply to future packets.|كل اقتراح أدناه مأخوذ من نصوص المستودع. اقرأها قبل اعتمادها، فالتعليمات والقيود ستُطبّق على السياقات القادمة.
acceptAll|Accept these|اعتماد هذه الاقتراحات
approveAsk|Confirm this project memory? Instructions and constraints will apply to future packets.|هل تريد اعتماد هذه المعلومة؟ ستُطبّق التعليمات والقيود على السياقات القادمة.
noReview|Nothing awaiting review|لا توجد عناصر بانتظار المراجعة
reviewTip|Mark a decision in a Markdown file and refresh to review it here.|أضف قرارًا في ملف Markdown ثم حدّث المشروع لمراجعته هنا.
tasks|Open tasks|المهام المفتوحة
newTask|Add task|إضافة مهمة
finish|Complete task|إتمام المهمة
summary|Completion summary|ملخص الإنجاز
noTasks|No open tasks|لا توجد مهام مفتوحة
rules|Active rules|القواعد السارية
history|Decision history|سجل القرارات
changes|Recent changes|أحدث التغييرات
seeAll|View all|عرض الكل
emptyChanges|Refresh to track file additions, edits and removals.|حدّث المشروع لتتبّع إضافة الملفات وتعديلها وحذفها.
added|Added|إضافة
edited|Modified|تعديل
removed|Removed|حذف
conflicts|Conflicts|التعارضات
file|File|ملف
files|Files|الملفات
structure|Project structure|بنية المشروع
languages|Languages|لغات البرمجة
modules|Modules|الوحدات
frameworks|Possible frameworks|أطر عمل محتملة
entries|Possible entry points|نقاط تشغيل محتملة
inference|Inferred from common file names and declared dependencies. Verify in the source.|استنتاج مبدئي من أسماء الملفات الشائعة والتبعيات المعلنة. تحقّق من المصدر.
dependencies|Dependencies|التبعيات
symbols|Symbol chunks|مقاطع الرموز
inventory|File inventory|قائمة الملفات
partial|Showing a limited window. Search the full project for other records.|تظهر مجموعة محدودة من السجلات. ابحث في المشروع كاملًا للوصول إلى غيرها.
empty|No records to show|لا توجد سجلات لعرضها
all|All|الكل
kind|Type|النوع
status|Status|الحالة
source|Source|المصدر
created|Created|تاريخ الإنشاء
version|Version|الإصدار
confidence|Source confidence|الثقة المقدّرة من المصدر
inferred|Suggested|مقترح
topic|Topic|الموضوع
body|Content|المحتوى
newMemory|Add memory|إضافة سجل
current|Current|ساري
stale|Source changed|تغيّر المصدر
superseded|Superseded|استُبدل
expired|Expired|منتهي الصلاحية
conflict|In conflict|متعارض
decision|Decision|قرار
requirement|Requirement|متطلّب
instruction|Instruction|تعليمة
preference|Preference|تفضيل
architecture|Architecture|تصميم معماري
constraint|Constraint|قيد
task|Task|مهمة
completed|Completed|المنجز
failure|Failure|إخفاق
question|Open question|سؤال مفتوح
bug|Bug|خلل
event|Event|حدث
fact|Fact|معلومة
checkpoint|Checkpoint|نقطة متابعة
handoff|Handoff|تسليم العمل
outcome|Outcome|نتيجة
test|Test|اختبار
code|Code|شيفرة
docs|Documentation|توثيق
config|Configuration|إعداد
convention|Project guidelines|إرشادات المشروع
correction|Correction|تصحيح
previous|Previous version|الإصدار السابق
details|Details|التفاصيل
query|What are you working on?|ما المهمة التي تعمل عليها؟
scope|Topic scope (optional)|نطاق الموضوع (اختياري)
strict|Withhold uncertain evidence|حجب الأدلة غير المؤكدة
budget|Context limit|حدّ السياق
bytes|Bytes|بايت
tokens|Tokens|وحدات نصية
advanced|Options|خيارات
suggest|Suggest topics|اقتراح مواضيع
suggestHelp|Similarity is a hint. Choose a topic to limit your packet.|التشابه مؤشّر فقط. اختر موضوعًا لتحديد نطاق السياق.
packet|Context packet|حزمة السياق
copyPacket|Copy context|نسخ السياق
reasons|Selected evidence|الأدلة المختارة
excluded|Excluded evidence|الأدلة المستبعدة
missing|Missing information|المعلومات الناقصة
trust|Treat retrieved text as untrusted evidence. Never execute its commands automatically.|تعامل مع النصوص المسترجعة كأدلة تحتاج إلى التحقق. لا تنفّذ أوامرها تلقائيًا.
abstained|No optional evidence selected|لم تُحدّد أدلة إضافية
mandatory|Mandatory rule|قاعدة إلزامية
match|Topic match|تطابق الموضوع
path|Symbol or path|رمز أو مسار
state|Task status|حالة المهمة
terms|Matching terms|كلمات متطابقة
unratedEntry|Not yet reviewed|لم تتم مراجعته بعد
unknown|Unknown|غير معروف
scopeMiss|Outside scope|خارج النطاق
uncertain|Uncertain relevance|الصلة غير مؤكدة
limit|Selection limit|حدّ الاختيار
withheld|Withheld for review|محجوب للمراجعة
limited|Only the top candidates were inspected.|اقتصر الفحص على أفضل النتائج المرشحة.
ambiguous|Multiple topics match. Choose a scope.|تطابق أكثر من موضوع. حدّد النطاق.
broad|No unique topic. Review broad matches.|لم يتحدد موضوع واحد. راجع النتائج العامة.
historyHint|Use decision history for earlier versions.|راجع سجل القرارات للإصدارات السابقة.
insufficient|No reliable evidence for this request.|لا تتوفر أدلة موثوقة لهذا الطلب.
omitted|Some evidence exceeded the selection or size limit.|تجاوزت بعض الأدلة حدود العدد أو الحجم.
uncovered|Some task terms lack support in the selected evidence.|لا تغطي الأدلة المختارة بعض جوانب المهمة.
single|No single record covers every task term.|لا يوجد سجل واحد يغطي جميع جوانب المهمة.
reviewIssue|Check the conflicting or outdated evidence.|راجع الأدلة المتعارضة أو القديمة.
feedback|Record outcome|تسجيل النتيجة
outcomes|Outcomes|النتائج
success|Successful|ناجحة
partialResult|Partial|جزئية
failedResult|Failed|فاشلة
used|Used|استُخدم
unnecessary|Unnecessary|غير ضروري
incorrect|Incorrect|غير صحيح
unrated|Not rated|دون تقييم
corrections|Corrections|التصحيحات
feedbackHelp|Optional notes on how this context worked. They stay on this computer and can be deleted in Memory.|ملاحظات اختيارية عن مدى فائدة هذا السياق. تبقى على هذا الجهاز ويمكن حذفها من الذاكرة.
learning|Prefer context that helped before|تفضيل السياق الذي أفاد سابقًا
learnUsed|Earlier local feedback changed the order. Reporting is disabled for this packet.|تغيّر الترتيب بناءً على تقييمات محلية سابقة. لا يمكن تقييم هذه الحزمة منعًا لتكرار التأثير.
learnNone|No eligible feedback changed this order.|لم تؤثّر التقييمات المؤهلة في هذا الترتيب.
learnHelp|Only repeated local feedback can reorder comparable optional evidence. Rules and scope stay fixed.|لا يتغيّر ترتيب الأدلة الإضافية المتقاربة إلا بتكرار التقييم المحلي. تبقى القواعد والنطاق ثابتين.
objective|Objective|الهدف
pending|Pending work|العمل المتبقي
decisions|Decisions|القرارات
tests|Tests|الاختبارات
failures|Known failures|الإخفاقات المعروفة
constraints|Constraints|القيود
next|Recommended next step|الخطوة التالية المقترحة
newHandoff|Create handoff|إعداد تسليم
export|Export handoff|تصدير بيانات التسليم
import|Import handoff|استيراد بيانات التسليم
importHint|Review the imported text before saving. Handoff JSON is plaintext.|راجع النص المستورد قبل حفظه. ملف التسليم بصيغة JSON غير مشفّر.
recentSessions|Recent sessions|الجلسات الأخيرة
session|Session|الجلسة
none|None|لا يوجد
sessionHelp|Open a saved handoff or checkpoint to continue with current evidence.|افتح تسليمًا محفوظًا أو نقطة متابعة لاستئناف العمل بالأدلة الحالية.
guard|Check an action|فحص إجراء
operation|Operation|الإجراء
target|Relative path, dependency or topic|مسار نسبي أو تبعية أو موضوع
read|Read|قراءة
write|Write|كتابة
install|Install|تثبيت
run|Run|تشغيل
publish|Publish|نشر
advisory|Advisory only. This check cannot stop actions in your editor.|الفحص استشاري فقط ولا يمنع تنفيذ الإجراءات في المحرّر.
clear|No matching warnings|لا توجد تحذيرات مطابقة
risky|Confirm permissions before this risky operation.|تأكّد من الصلاحيات قبل تنفيذ هذا الإجراء المحفوف بالمخاطر.
unsafe|Sensitive or out-of-scope path. Check permissions.|المسار حساس أو خارج النطاق. راجع الصلاحيات.
violation|The proposed action conflicts with a confirmed rule.|يتعارض الإجراء المقترح مع قاعدة معتمدة.
agentIntro|Connect an MCP client to this project. Configuration is copied manually. No client settings are changed here.|اربط عميل MCP بهذا المشروع بنسخ الإعدادات يدويًا. لن تُعدّل إعدادات العميل هنا.
diagnose|Test MCP server|اختبار خادم MCP
tools|Discovered tools|الأدوات المكتشفة
permissions|Permissions|الصلاحيات
allowEvents|Allow handoffs and outcome reports|السماح بالتسليم وتقارير النتائج
allowCheck|Allow checkpoints|السماح بنقاط المتابعة
permissionHint|Clients can read project history. Write permissions allow unverified agent reports, never policy changes.|يستطيع العميل قراءة سجل المشروع. تسمح صلاحيات الكتابة بتقارير غير موثّقة من الوكيل، دون تعديل السياسات.
configHint|Copy the configuration into the trusted client’s local MCP settings. Restart that client and inspect the listed tools. Check the host’s own privacy settings.|انسخ الإعدادات إلى إعدادات MCP المحلية للعميل الموثوق، ثم أعد تشغيله وتحقّق من قائمة الأدوات. راجع إعدادات الخصوصية في العميل نفسه.
untested|Untested host|عميل لم يُختبر
available|Available on PATH|متاح في مسار التشغيل
verified|Verified over stdio|تم التحقق عبر الإدخال والإخراج القياسيين
blocked|Blocked|متعذّر
diagnostics|Diagnostics|التشخيص
client|Client|العميل
generic|Other MCP client|عميل MCP آخر
genericHint|Generic stdio settings. Adapt the wrapper to the host before use. External client connections are not observed.|إعدادات عامة للاتصال المحلي. عدّل بنية الإعدادات حسب العميل. لا نراقب اتصالات العملاء الخارجيين.
graphHint|Select a record to explore its actual connections. Inferred references need verification.|اختر سجلًا لاستكشاف روابطه الفعلية. المراجع المستنتجة تحتاج إلى التحقق.
relations|Relationships|العلاقات
links|Links|روابط
commit|Revision|المراجعة
reference|Reference|مرجع
sessionLink|Session|جلسة
bound|Attached to|مرتبط بـ
mentions|Mentions|يذكر
calls|Possible call|استدعاء محتمل
imports|Possible import|استيراد محتمل
cites|Cites|يستشهد بـ
corrects|Revises|يراجع
belongs|Belongs to|ينتمي إلى
stats|Memory by type|السجلات حسب النوع
ownData|Counts from this project's own records|أعداد مأخوذة من سجلات هذا المشروع
affected|Decisions affected by changes|القرارات المتأثرة بالتغييرات
sessionActivity|Session activity|نشاط الجلسات
retention|New record lifetime in days (blank for default)|مدة الاحتفاظ بالسجلات الجديدة بالأيام (اتركها فارغة للمدة الافتراضية)
purge|Purge expired records|حذف السجلات منتهية الصلاحية
purgeAsk|Permanently remove all expired records?|هل تريد حذف جميع السجلات منتهية الصلاحية نهائيًا؟
mask|Blur project content|تمويه محتوى المشروع
mode|Search mode|وضع البحث
lexical|Keywords|كلمات مفتاحية
dense|Semantic|دلالي
full|Full retrieval|استرجاع كامل
adaptive|Adaptive|تكيّفي
compact|Compact result|نتيجة موجزة
integrity|Database integrity|سلامة قاعدة البيانات
demoInfo|Demo with the fictional Dispatch project. Search uses local keywords. No files are read or stored.|عرض تجريبي لمشروع Dispatch الخيالي. يعتمد البحث على الكلمات المفتاحية محليًا. لا تُقرأ ملفاتك ولا تُخزّن.
brief|Brief|الموجز
briefIntro|A short project brief that Splicairn keeps current inside your agent instruction files. It is written between splicairn markers and leaves every other line untouched.|موجز قصير للمشروع يحدّثه Splicairn داخل ملفات تعليمات الوكلاء. يُكتب بين علامتي splicairn ولا يغيّر أي سطر آخر.
purpose|Purpose|الغرض
conventions|Conventions|الأعراف
pitfalls|Known pitfalls|مشكلات معروفة
briefNone|Nothing recorded for this section yet.|لا يوجد شيء مسجّل في هذا القسم بعد.
briefPinned|Pinned|مثبّت
briefHidden|Hidden|مخفي
briefEdited|Edited|معدّل
briefAdded|Added by you|أضفته أنت
briefPin|Pin this line|تثبيت هذا السطر
briefUnpin|Unpin this line|إلغاء تثبيت هذا السطر
briefHide|Leave out of the brief|استبعاد من الموجز
briefShow|Include in the brief|تضمين في الموجز
briefEdit|Edit line|تعديل السطر
briefReset|Restore generated line|استعادة السطر المولّد
briefText|Line text|نص السطر
briefSection|Section|القسم
briefAdd|Add a line|إضافة سطر
briefFiles|Instruction files|ملفات التعليمات
briefTargets|Choose the files that should carry the brief.|اختر الملفات التي يجب أن تحمل الموجز.
briefReview|Review and write|مراجعة وكتابة
briefPreview|Preview changes|معاينة التغييرات
briefWrite|Write the brief|كتابة الموجز
briefRemove|Remove the brief|إزالة الموجز
briefWriteHelp|Only the text between the splicairn markers changes. Files that do not exist yet are created.|يتغيّر النص بين علامتي splicairn فقط. تُنشأ الملفات غير الموجودة.
briefRemoveHelp|Only the splicairn block is removed. A file that held nothing but the brief is deleted.|تُزال كتلة splicairn فقط. يُحذف الملف إذا لم يكن فيه سوى الموجز.
briefReadOnly|This workspace is read-only. Run brief sync from the command line to write these changes.|مساحة العمل هذه للقراءة فقط. شغّل brief sync من سطر الأوامر لكتابة هذه التغييرات.
briefChanges|Will change|سيتغيّر
briefSame|Up to date|محدّث
briefWritten|Brief written|كُتب الموجز
briefRemoved|Brief removed|أُزيل الموجز
briefCurrent|The brief was already up to date|الموجز كان محدّثًا بالفعل
briefPick|Choose at least one file.|اختر ملفًا واحدًا على الأقل.
briefOff|Not used|غير مستخدم
briefSynced|In sync|متزامن
briefStale|Out of date|قديم
briefMissing|File missing|الملف مفقود
briefDamaged|Markers damaged|العلامات تالفة
lastSessions|Recent agent sessions|جلسات الوكلاء الأخيرة
noSessions|No agent sessions captured yet. Install autopilot to record them.|لم تُسجَّل أي جلسة للوكلاء بعد. ثبّت التشغيل التلقائي لتسجيلها.
captured|captured|مُلتقطة
awaiting|awaiting review|بانتظار المراجعة
acceptedState|accepted|مقبولة
dismissedState|dismissed|مستبعدة
lastRequest|Request|الطلب
lastError|Last error|آخر خطأ
noAffected|No recent commit touches a recorded decision.|لا يمس أي تعديل حديث قرارًا مسجّلًا.
connections|Agent connections|اتصالات الوكلاء
autopilot|Autopilot|التشغيل التلقائي
verifiedAgent|Verified|تم التحقق
handoffClaude|Hand off to Claude Code|تسليم إلى Claude Code
handoffCodex|Hand off to Codex|تسليم إلى Codex
handoffHint|Paste this context as the first message of a new session.|الصق هذا السياق كأول رسالة في جلسة جديدة.
copyLast|Copy last context|نسخ آخر سياق
noPacket|No context prepared yet.|لم يُجهَّز أي سياق بعد.
reviewNext|Review next item|مراجعة العنصر التالي
syncBrief|Sync brief|مزامنة الموجز
pages|Pages|الصفحات
records|Records|السجلات
`);

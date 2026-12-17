'use strict';
translations(`
start|Start locally|البدء محليًا
study|Evidence|نتائج التقييم
label|Local memory for coding agents|ذاكرة محلية لوكلاء البرمجة
promise|Resume work with the decisions that matter.|استأنف عملك بالقرارات التي تهمّك.
lead|Review project changes, prepare a focused context and hand off the next step. Your project stays on your device.|راجع تغييرات المشروع وجهّز السياق المناسب وسلّم الخطوة التالية. تبقى بيانات مشروعك على جهازك.
installInfo|Source preview. Use an existing Python environment with dependencies available and PYTHONPATH pointing to src. The published 0.3.0 packages predate this workspace.|معاينة من الشيفرة المصدرية. استخدم بيئة Python مجهّزة بالتبعيات واضبط PYTHONPATH على مجلد src. حزم الإصدار 0.3.0 المنشورة تسبق مساحة العمل هذه.
guide|Operator guide (English)|دليل التشغيل بالإنجليزية
example|Choose an empty Dispatch folder. In the sample, look up “retry policy” to find the revised limit and the rule that protects webhook data.|اختر مجلدًا فارغًا باسم Dispatch. ابحث في المثال عن «retry policy» للاطّلاع على الحدّ المعدّل وقاعدة حماية بيانات الإشعارات.
legacy|Installation and MCP guide (English)|دليل التثبيت والربط مع MCP بالإنجليزية
tour|Earlier walkthrough|جولة في الإصدار السابق
walk|This English recording shows the previous interface. The new workspace brings changes, review and handoffs together. Semantic search uses verified local models.|يعرض التسجيل الإنجليزي الواجهة السابقة. تجمع مساحة العمل الجديدة التغييرات والمراجعة وتسليم العمل. يستخدم البحث الدلالي نماذج محلية تم التحقق منها.
more|Project documentation|توثيق المشروع
finding|In two small editing studies the planner delivered the target decision in all six cases per study. The small local model still solved none of the six with that packet.|في تجربتين محدودتين لتعديل الشيفرة، أتاح المخطط القرار المطلوب في الحالات الست لكل تجربة. رغم ذلك لم يحلّ النموذج المحلي الصغير أيّ حالة بهذه الحزمة.
results|Editing results and limitations|نتائج تعديل الشيفرة وحدود التجربة
previousStudy|Historical issue retrieval|استرجاع المشكلات السابقة
limits|Of 1,351 held-out reports, 942 had a prior candidate sharing a changed Python file. The counts show top-five matches among those 942. Shared files do not prove a repair.|من بين ١٣٥١ تقريرًا مخصّصًا للاختبار، كان لـ٩٤٢ تقريرًا مرشّح سابق يشترك معه في ملف Python معدّل. تبيّن الأعداد حالات التطابق ضمن أول خمس نتائج من هذه المجموعة. لا يثبت تطابق الملفات نجاح الإصلاح.
earlier|Earlier editing study|تجربة التعديل السابقة
market|The project owner confirmed the MCPRush grade. It does not certify security or research quality.|أكّد مالك المشروع تقييم MCPRush. لا يُعدّ هذا التقييم شهادة أمان أو ضمانًا لجودة البحث.
discuss|Discussion|النقاش
`);
const el=id=>document.getElementById(id);
function render(){
 applyLocale();document.title='Splicairn · '+t('label');
 document.querySelectorAll('[data-i]').forEach(n=>n.textContent=t(n.dataset.i));
 el('lang').textContent=lang==='ar'?'English':'العربية';
 el('theme').textContent=t(document.documentElement.dataset.theme==='dark'?'light':'dark');
 el('plot').replaceChildren();
 for(const [name,count] of [['BM25',348],['MiniLM',482],['Listwise',483]]){
  const row=document.createElement('div'),bar=document.createElement('progress');
  row.dir='ltr';bar.max=942;bar.value=count;bar.setAttribute('aria-label',name+' · '+t('previousStudy'));
  row.append(name,bar,count+' / 942');el('plot').append(row);
 }
}
el('lang').onclick=()=>{lang=lang==='ar'?'en':'ar';rememberPref('language',lang);render()};
el('theme').onclick=()=>{theme=document.documentElement.dataset.theme==='dark'?'light':'dark';rememberPref('theme',theme);render()};
media.addEventListener('change',render);render();

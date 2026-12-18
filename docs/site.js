'use strict';
translations(`
start|Start locally|البدء محليًا
label|Local memory for coding agents|ذاكرة محلية لوكلاء البرمجة
promise|Resume work with the decisions that matter.|استأنف عملك بالقرارات التي تهمّك.
lead|Review project changes, prepare a focused context and hand off the next step. Your project stays on your device.|راجع تغييرات المشروع وجهّز السياق المناسب وسلّم الخطوة التالية. تبقى بيانات مشروعك على جهازك.
guide|Operator guide (English)|دليل التشغيل بالإنجليزية
example|Choose an empty Dispatch folder. In the sample, look up “retry policy” to find the revised limit and the rule that protects webhook data.|اختر مجلدًا فارغًا باسم Dispatch. ابحث في المثال عن «retry policy» للاطّلاع على الحدّ المعدّل وقاعدة حماية بيانات الإشعارات.
legacy|Installation and MCP guide (English)|دليل التثبيت والربط مع MCP بالإنجليزية
more|Project documentation|توثيق المشروع
discuss|Discussion|النقاش
installInfo|Install the wheel from the latest GitHub release with Python 3.11 or newer, then run the command below. It opens the workspace in your browser.|ثبّت حزمة wheel من أحدث إصدار على GitHub باستخدام Python 3.11 أو أحدث، ثم شغّل الأمر التالي. تُفتح مساحة العمل في المتصفح.
releases|Latest release|أحدث إصدار
`);
const el=id=>document.getElementById(id);
function render(){
 applyLocale();document.title='Splicairn · '+t('label');
 document.querySelectorAll('[data-i]').forEach(n=>n.textContent=t(n.dataset.i));
 el('lang').textContent=lang==='ar'?'English':'العربية';
 el('theme').textContent=t(document.documentElement.dataset.theme==='dark'?'light':'dark');
}
el('lang').onclick=()=>{lang=lang==='ar'?'en':'ar';rememberPref('language',lang);render()};
el('theme').onclick=()=>{theme=document.documentElement.dataset.theme==='dark'?'light':'dark';rememberPref('theme',theme);render()};
media.addEventListener('change',render);render();

<div dir="rtl">

# Splicairn

**ذاكرة محلية للمشاريع البرمجية تعمل مع وكلاء البرمجة.** استأنف مهمة متوقفة ومعك القرار الحالي ومصدره والقواعد التي لا تزال سارية. وافحص ما يتسع له سياق النموذج قبل تسليمه إلى وكيل آخر.

استخدم مساحة العمل ثنائية اللغة أو سطر الأوامر أو حزمة Python أو أي عميل MCP محلي. لا حاجة إلى حساب أو مفتاح API أو استدلال مستضاف. [دعم العملاء](docs/clients.md) · [حدود الخصوصية](SECURITY.md) · [English](README.md)

[جرّب مثال Dispatch في المتصفح](https://mustafa-elsherif.github.io/splicairn/demo/) · [ملفات التثبيت](https://github.com/Mustafa-elsherif/splicairn/releases/latest) · [دليل التشغيل](docs/guide.md) · [دليل مساحة العمل](docs/workspace.md)

![الصفحة الرئيسية لمساحة عمل Splicairn بالواجهة العربية لمشروع Dispatch الوهمي](docs/screens/home-ar.png)

## البدء السريع

ابدأ في بيئة Python 3.12 افتراضية جديدة بنظام 64 بت. نزّل ملف wheel من [أحدث إصدار](https://github.com/Mustafa-elsherif/splicairn/releases/latest). يحتاج التثبيت إلى الإنترنت لتنزيل التبعيات غير المخزّنة. يعمل المثال التالي دون اتصال ودون أوزان نماذج.

</div>

```sh
python -m pip install ./splicairn-*-py3-none-any.whl
splicairn --version
splicairn --lexical workspace --sample Dispatch
```

<div dir="rtl">

ينشئ الأمر الأخير سجلات وهمية لمشروع Dispatch في مجلد `Dispatch` جديد أو فارغ، ويفتح رابطًا محليًا خاصًا. اختر العربية من رأس الصفحة، ثم اختر **تجهيز السياق** أو اكتب `retry policy` في **استوديو السياق**. ابحث عن الحد الأقصى لإعادة المحاولة وهو 30 ثانية، والتصحيح الذي استبدل إعادة المحاولة الفورية القديمة، والتعليمة التي تمنع تسجيل بيانات webhook. أوقف الخادم بالضغط على Ctrl+C. تشغيل `splicairn` دون وسائط يطبع دليل بدء قصيرًا.

## افتح مشروعك

شغّل الأوامر داخل نسخة مشروع راجعتها. تُحفظ الحالة خارج المشروع، ومفتاحها المسار الكامل للمشروع.

</div>

```sh
splicairn workspace . --manage
splicairn connect claude-code --print
splicairn plan "retry policy"
```

<div dir="rtl">

- يعرض `workspace .` اسم المجلد الذي سيفهرسه ويطلب التأكيد. استخدم `--yes` للتشغيل دون تفاعل، أو كرّر `--project DIR` لما يصل إلى 16 مجلدًا. احذف `--manage` للفحص بالقراءة فقط.
- يطبع `connect` إعداد MCP لأحد العملاء `claude-code` أو `codex` أو `cursor` أو `vscode` أو `gemini` أو `generic`. يحفظ الخيار `--write` الإعداد داخل مجلد المشروع فقط ويرفض ملفات الإعداد على مستوى المستخدم. تبقى أدوات الأحداث ونقاط الحفظ معطّلة ما لم تضف `--allow-events` أو `--allow-checkpoint`. راجع [العملاء الذين جرى التحقق منهم](docs/clients.md).
- يجمّع `plan` حزمة مهمة موثّقة بالمصادر فيها القواعد الإلزامية والأدلة ضمن النطاق وفحص المصادر القديمة. يفحص `guard` إجراءً مقترحًا مقابل السياسة المسجّلة، ويسجّل `finish` و`outcome` ما حدث. فحوص السياسة استشارية فقط.

## الثقة والدعم

تعامل مع النص المسترجع على أنه غير موثوق. الحالة والنقل الافتراضي والنسخ الاحتياطية نص غير مشفّر. قد تفوّت مرشحات الأسرار بيانات حساسة. وقد يرسل الوكيل المتصل السياق إلى مزوّده. راجع [الأمان والخصوصية](SECURITY.md) قبل الفهرسة. طابق تجزئات الملفات المنزّلة مع `SHA256SUMS` في [صفحة الإصدار](https://github.com/Mustafa-elsherif/splicairn/releases/latest).

[المساهمة](CONTRIBUTING.md) · [خارطة الطريق](ROADMAP.md) · [سجل التغييرات](CHANGELOG.md) · [رخصة MIT](LICENSE)

أنشأه Mustafa ElSherif.

</div>

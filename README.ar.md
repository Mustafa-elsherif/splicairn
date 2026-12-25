<div dir="rtl">

# Splicairn

**وكلاء البرمجة لديك لا يبدؤون من الصفر أبدًا.**

يحتفظ Splicairn على جهازك بذاكرة لقرارات مشروعك وقواعده ومهامه. تبدأ كل جلسة جديدة في Claude Code أو Codex أو Cursor بالجزء الذي تحتاجه منها، مع مصادره. وعند انتهاء الجلسة، ينتظرك ما تقرّر فيها في قائمة المراجعة. لا يغادر شيء جهازك.

[الموقع](https://mustafa-elsherif.github.io/splicairn/?lang=ar) · [جرّب العرض التجريبي](https://mustafa-elsherif.github.io/splicairn/demo/) · [English](README.md)

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/screens/home-ar-light.png">
  <img src="docs/screens/home-ar-dark.png" width="1440" alt="الصفحة الرئيسية في Splicairn بالعربية لمشروع Dispatch الخيالي: الخطوة التالية وآخر جلسات الوكلاء وقائمة المراجعة.">
</picture>

## التثبيت

</div>

```sh
pip install splicairn
```

<div dir="rtl">

تحتاج إلى Python 3.11 أو أحدث. لا حاجة إلى بطاقة رسوميات ولا حساب ولا مفتاح API. بعدها شغّل `splicairn doctor` للتأكد من التثبيت.

ولمن يفضّل أمرًا واحدًا يبحث بنفسه عن uv أو pipx أو pip، على Windows عبر PowerShell:

</div>

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://github.com/Mustafa-elsherif/splicairn/releases/latest/download/install.ps1 | iex"
```

<div dir="rtl">

على macOS وLinux:

</div>

```sh
curl -LsSf https://github.com/Mustafa-elsherif/splicairn/releases/latest/download/install.sh | sh
```

<div dir="rtl">

## البدء السريع

شغّل هذه الأوامر داخل مشروعك:

</div>

```sh
splicairn setup
splicairn ask "What is our retry policy?"
splicairn app
```

<div dir="rtl">

- يختار `setup` مجلد المشروع، ويعرض الفهرس قبل بنائه، ويقترح ما وجده في الإيداعات وسجلات القرارات وملفات الوكلاء، ثم يسألك أي الوكلاء تريد ربطها. يُعرض كل تغيير على الملفات فرقًا قبل كتابته.
- يجيب `ask` بجمل مقتبسة من الذاكرة، لكلٍّ منها مصدرها. وإن لم تحمل الذاكرة إجابة، يقول ذلك.
- يفتح `app` التطبيق المحلي على الخطوة التالية وآخر الجلسات وقائمة المراجعة.

## ماذا يفعل

- **تشغيل تلقائي لـ Claude Code.** يضيف `splicairn autopilot claude-code` خطافات على مستوى المشروع. تبدأ كل جلسة بحزمة ذاكرة قصيرة موثّقة بالمصادر. وقبل ضغط السياق وعند انتهاء الجلسة، يحفظ Splicairn نقطة حفظ ويضع القرارات والقواعد والمهام التي وردت فيها في قائمة المراجعة. ويزيل الخيار `--remove` الخطافات.
- **موجز حيّ.** يكتب `splicairn brief sync --target agents` موجزًا موثّقًا للمشروع في AGENTS.md، بين علامات Splicairn فقط. الأهداف: CLAUDE.md وAGENTS.md وقواعد Cursor وتعليمات Copilot وGEMINI.md. ويحدّثه التشغيل التلقائي تلقائيًا.
- **قائمة مراجعة.** تنتظر الاقتراحات القادمة من الجلسات ورسائل الإيداع وسجلات القرارات وملفات تعليمات الوكلاء وتعليقات TODO مع مصدرها حتى تعتمدها أو تستبعدها. لا يصبح شيء ذاكرة من تلقاء نفسه.
- **اسأل مشروعك.** إجابات مقتبسة مع سجل كل جملة ومصدرها، في التطبيق وسطر الأوامر وعبر MCP.
- **غرفة التحكم.** يعرض التطبيق آخر الجلسات وقائمة المراجعة والقرارات التي تأثرت بالإيداعات الأخيرة وحالة الموجز واتصال كل وكيل. اضغط Ctrl+K لتنفيذ الإجراءات.
- **العربية والإنجليزية.** يعمل التطبيق كله باللغتين، بتخطيط من اليمين إلى اليسار في العربية. ومع النموذج متعدد اللغات يمكنك طرح الأسئلة بالعربية أيضًا.

## الوكلاء

| الوكيل | طريقة الربط | الحالة |
| --- | --- | --- |
| Claude Code | الخطافات وMCP وCLAUDE.md | الخطافات مُتحقَّق منها. يتصل MCP بعد موافقتك، ولم تُختبر استدعاءات الأدوات بعد. |
| Codex | MCP وAGENTS.md | مُتحقَّق منه: خمس أدوات MCP وAGENTS.md |
| VS Code | MCP | يُسجَّل الخادم، ولم يُختبر الاستخدام في المحادثة |
| Gemini CLI | MCP وGEMINI.md | مُهيَّأ، ويعطّله Gemini في المجلدات التي لم تمنحها الثقة |
| Cursor | MCP وقواعد Cursor | الإعداد موثَّق، ولم يُختبر |
| GitHub Copilot CLI | MCP وتعليمات Copilot | الإعداد موثَّق، ولم يُختبر |
| أي عميل MCP | `splicairn connect generic` | MCP قياسي عبر stdio |

يطبع `splicairn connect <agent>` الإعداد، ويحفظه الخيار `--write` داخل المشروع ويرفض ملفات المستخدم العامة. التفاصيل في [إعداد العملاء](docs/clients.md) (بالإنجليزية).

## الخصوصية

- الذاكرة قاعدة بيانات SQLite على جهازك. لا حساب ولا مفتاح API ولا استدلال مستضاف.
- التنزيلات الوحيدة هي أوزان النماذج، مرة واحدة: نحو 110 ميغابايت، و118 ميغابايت إضافية للنموذج متعدد اللغات الاختياري. أضف `--lexical` للبحث بالكلمات المفتاحية من دونها.
- يستمع خادم التطبيق على 127.0.0.1 فقط.
- تُخزَّن الذاكرة ونسخها الاحتياطية نصًا عاديًا غير مشفَّر. تقلّل مرشّحات الأسرار التسريب لكنها قد تفوّت بعض البيانات.
- الذاكرة المسترجعة نص مقتبس من المشروع، فتعامل معه على أنه غير موثوق. وقد يرسل الوكيل المتصل السياق الذي يتلقاه إلى مزوّده.

اقرأ [الأمان والخصوصية](SECURITY.md) (بالإنجليزية) للتفاصيل.

## التوثيق

التوثيق بالإنجليزية: [دليل المستخدم](docs/guide.md) · [التطبيق](docs/workspace.md) · [العمل اليومي](docs/active.md) · [الالتقاط التلقائي](docs/capture.md) · [إعداد الوكلاء](docs/clients.md) · [النماذج](docs/models.md) · [وضع التركيز](docs/focus.md) · [التثبيت والتوزيع](docs/distribution.md)

حاوية للمعالج على Linux بمعمارية AMD64: `docker pull ghcr.io/mustafa-elsherif/splicairn:latest`. تأتي ملفات الإصدار مع `SHA256SUMS` في [صفحة الإصدار](https://github.com/Mustafa-elsherif/splicairn/releases/latest).

## الترخيص

[MIT](LICENSE) · [المساهمة](CONTRIBUTING.md) · [سجل التغييرات](CHANGELOG.md) · [مدونة السلوك](CODE_OF_CONDUCT.md)

أنشأه Mustafa ElSherif.

</div>

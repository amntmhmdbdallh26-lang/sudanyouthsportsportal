"""يولّد الوثائق المعتمدة على بيانات حقيقية (المخطط، الأدوار، الدورة، API، خريطة الصفحات)."""
import inspect, json, re, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent; sys.path.insert(0, str(ROOT))
from msy import rbac, workflow as wf
from msy.app import App
from msy.config import Config
from msy.db import connect
D = ROOT / "docs"; D.mkdir(exist_ok=True)
tmp = tempfile.mkdtemp(); app = App(Config(data_dir=tmp, public_dir=tmp, secret_key="x" * 20)); db = connect(app.cfg.db_path)

# ---- 03 مخطط قاعدة البيانات ----
out = ["# مخطط قاعدة البيانات", "", "مولَّد آلياً من القاعدة الفعلية (SQLite 3 مع WAL وFTS5). الجداول والقيود والمشغّلات أدناه هي ما يعمل فعلاً.", "", "## الجداول", ""]
for r in db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE 'content_fts_%' ORDER BY name"):
    out += [f"### `{r['name']}`", "```sql", r["sql"].strip(), "```", ""]
out += ["## المشغّلات (قواعد تُفرض في القاعدة نفسها)", ""]
desc = {"audit_no_update": "سجل التدقيق للإلحاق فقط: يمنع UPDATE", "audit_no_delete": "سجل التدقيق للإلحاق فقط: يمنع DELETE", "content_transition_guard": "لا انتقال حالة إلا ضمن جدول `allowed_transitions`",
        "content_approval_guard": "لا اعتماد/جدولة/نشر دون معتمِد، ولا اعتماد الكاتب لمحتواه (ما لم تسمح السياسة)", "content_delete_guard": "لا حذف إلا للمسودة أو الملغى"}
for r in db.execute("SELECT name FROM sqlite_master WHERE type='trigger' ORDER BY name"): out.append(f"- `{r['name']}`: {desc.get(r['name'], '')}")
out += ["", "## ملاحظة النقل إلى PostgreSQL", "المخطط يستخدم SQL قياسياً تقريباً. عند النقل: `INTEGER PRIMARY KEY` ← `BIGSERIAL`، `TEXT` للتواريخ ← `timestamptz`، `fts5` ← `tsvector`+GIN، المشغّلات ← `PL/pgSQL`، ويُضاف **Row-Level Security** لتطبيق النطاق على مستوى القاعدة (غير متاح في SQLite). انظر `02-ARCHITECTURE.md`."]
(D / "03-DB-SCHEMA.md").write_text("\n".join(out), encoding="utf-8")

# ---- 04 مصفوفة الأدوار ----
out = ["# مصفوفة الأدوار والصلاحيات", "", "> **الأدوار الـ17 مقترحة وغير معتمدة (`approved=0`).** لا تُعدّ تفويضاً رسمياً إلى أن تقرّها الوزارة من لوحة الإدارة (الأدوار ← تسجيل اعتماد الوزارة). كل تعديل على دور يعيده إلى «غير معتمد».", "",
       "الصلاحية = `النوع:الإجراء`. النطاق (قطاع/ولاية/نوع) يُحدَّد عند **تعيين** الدور للمستخدم. لا يمكن لأحد منح صلاحية لا يملكها (منع تصعيد الامتيازات).", ""]
acts = rbac.ACTIONS
for key, ar, en, desc_, perms, mfa in rbac.ROLES:
    ex = set(App._expand(None, perms)) if False else (set(rbac.all_perms()) if "*" in perms else set(perms))
    out += [f"## {ar} (`{key}`)" + ("  — يُلزم بالمصادقة الثنائية" if mfa else ""), desc_, ""]
    rows = [(t, [a for a in acts if f"{t}:{a}" in ex]) for t in rbac.TYPES]; rows = [r for r in rows if r[1]]
    if rows:
        out += ["| النوع | الإجراءات |", "|---|---|"] + [f"| {t} | {'، '.join(a)} |" for t, a in rows] + [""]
    sysp = [p for p in rbac.SYSTEM_PERMS if p in ex]
    out += ["صلاحيات النظام: " + ("، ".join(f"`{p}`" for p in sysp) if sysp else "لا شيء"), ""]
(D / "04-ROLES-MATRIX.md").write_text("\n".join(out), encoding="utf-8")

# ---- 05 دورة الاعتماد ----
out = ["# دورة الاعتماد والنشر", "", "يفرضها الخادم، وتفرض قاعدة البيانات جدول الانتقالات المسموحة (مشغّل) واشتراط المعتمِد ومنع اعتماد الكاتب لمحتواه.", "", "```mermaid", "stateDiagram-v2"]
for f, t in wf.transitions(): out.append(f"  {f} --> {t}")
out += ["```", "", "## الإجراءات", "| الإجراء | من | إلى | الصلاحية المطلوبة | السبب مطلوب |", "|---|---|---|---|---|"]
for a, (frm, to, pa, rr) in wf.ACTIONS.items(): out.append(f"| `{a}` | {'، '.join(sorted(frm))} | {to} | `النوع:{pa}` | {'نعم' if rr else 'لا'} |")
out += ["", "## قواعد إضافية", "- **فصل المهام** (سياسة `policy.separate_reviewer`، افتراضياً مفعّلة): لا يراجع الكاتب محتواه.", "- **منع الاعتماد الذاتي** (`policy.allow_self_approval=0`): يُفرض في التطبيق وفي مشغّل قاعدة البيانات.",
        "- التعديل مسموح في: مسودة، قيد التحرير، يحتاج إلى تعديل. التعديل للكاتب أو لمن يملك صلاحية المراجعة.", "- كل انتقال يُسجَّل في `workflow_events` وسجل التدقيق مع المنفِّذ والسبب.", "- كل حفظ ينشئ نسخة في `content_versions`؛ الاستعادة تنشئ نسخة جديدة ولا تمحو التاريخ.",
        "- النشر المجدول: خدمة `manage.py scheduler` تنشر عند حلول الموعد (تُسجَّل كـ«النظام»).", "- إلغاء النشر يعيد المحتوى إلى «مسودة» ويمسح المعتمِد فتلزم دورة اعتماد جديدة.", "- **غير مدعوم**: تعديل محتوى منشور دون إلغاء نشره (لا «نسخة حيّة + مسودة تعديل»). مدرج في التوصيات."]
(D / "05-WORKFLOW.md").write_text("\n".join(out), encoding="utf-8")

# ---- 06 API ----
out = ["# مرجع واجهة API", "", "JSON عبر HTTPS. الجلسة بكوكي `sid` (HttpOnly, SameSite=Strict). كل طلب غير GET يتطلب ترويسة `X-CSRF-Token` (تُعاد من `/api/auth/login` و`/api/me`). الأخطاء: `{\"error\":\"code\",\"message\":\"…\"}`.", "",
       "| الطريقة | المسار | المصادقة | الصلاحية |", "|---|---|---|---|"]
for method, rx, fn, auth, csrf in app.routes:
    src = inspect.getsource(fn); perms = sorted(set(re.findall(r'need\(f?"([^"]+)"', src))) + (["(حسب نوع المحتوى والإجراء)"] if "get_c(" in src or "ACTIONS" in src else [])
    out.append(f"| {method} | `{rx.pattern.strip('^$')}` | {'عامة' if not auth else 'جلسة'} | {'، '.join('`'+p+'`' for p in perms) or ('—' if not auth else 'أي مستخدم مسجَّل')} |")
out += ["", "## ملاحظات", "- المسارات العامة `/api/public/*` تعيد **المنشور فقط**.", "- رفع الملفات: `POST /api/assets?filename=…&category=…&official=0|1` والجسم هو بايتات الملف (PNG/JPG/GIF/WEBP/PDF فقط، يُفحص المحتوى الفعلي).", "- التقارير: `GET /api/reports/<الاسم>.csv|xlsx`."]
(D / "06-API.md").write_text("\n".join(out), encoding="utf-8")

# ---- خريطة الصفحات (من تحليل الموقع الأصلي) ----
pages = json.load(open(D / "site_pages.json")) if (D / "site_pages.json").exists() else []
def mapto(r):
    if r.startswith("/media/news/") and "demo" not in r: return ("news", "مُدار ومُرحَّل ✔")
    if r.startswith("/media/news/") or r == "/media": return ("news", "تجريبي: القائمة تتغذى من CMS، والتجريبي لا يُرحَّل")
    if r in ("/contact", "/community"): return ("submissions", "النموذج مربوط بالخادم ✔")
    if r.startswith("/leadership") or r == "/admin/leaders": return ("leader", "قائم؛ إدارة قديمة في المتصفح (LocalStorage) تُستبدل")
    if r.startswith("/services"): return ("service", "جاهز في CMS؛ لم يُرحَّل")
    if r.startswith("/events"): return ("event", "جاهز في CMS؛ لم يُرحَّل")
    if r.startswith("/opportunities") or r == "/initiatives": return ("initiative", "جاهز في CMS؛ لم يُرحَّل")
    if r in ("/youth", "/sport"): return ("program", "جاهز في CMS؛ لم يُرحَّل")
    if r in ("/data", "/map", "/achievements"): return ("statistic", "جاهز في CMS؛ لم يُرحَّل")
    if r.startswith("/stories"): return ("article", "جاهز في CMS؛ لم يُرحَّل")
    return ("page", "جاهز في CMS؛ لم يُرحَّل")
out = ["# خريطة الصفحات ومصدر بياناتها", "", f"عدد المسارات المفحوصة: **{len(pages)}**. «CMS» = نوع المحتوى في المنصة الجديدة. معظم الصفحات ما زال نصاً ثابتاً في ملف الموقع؛ المرحَّل فعلياً الأخبار الحقيقية الثلاثة فقط.", "",
       "| المسار | العنوان | نماذج | علامات «تجريبي» | نوع CMS | حالة الإدارة |", "|---|---|---:|---:|---|---|"]
for p in pages:
    t, st = mapto(p["route"]); out.append(f"| `{p['route']}` | {p['title']} | {p['forms']} | {p['demo']} | {t} | {st} |")
(D / "01b-PAGE-MAP.md").write_text("\n".join(out), encoding="utf-8")
print("docs generated:", sorted(p.name for p in D.glob("*.md")))

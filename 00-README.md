# منصة وزارة الشباب والرياضة الرقمية — الموقع العام + لوحة الإدارة + الخادم

> **الحالة:** منصة تعمل وتُختبر محلياً، **وغير منشورة** على أي نطاق. انظر `13-DELIVERY-REPORT.md` لما أُنجز وما بقي.

## ما الذي في الحزمة
| المجلد/الملف | المحتوى |
|---|---|
| `msy/` | الخادم (WSGI، بلا إطار خارجي): المصادقة، الصلاحيات، CMS، الاعتماد، الأصول، التدقيق، التقارير، النسخ الاحتياطي |
| `migrations/` | مخطط قاعدة البيانات (SQL) |
| `admin/` | لوحة الإدارة (عربية RTL، CSP صارم، بلا مكتبات) |
| `public/` | الموقع العام (الملف الأصلي + سكربت ربط المحتوى والنماذج `msy-dynamic.js`) |
| `tests/` | 59 اختبار وحدة/تكامل + اختبار طرف إلى طرف بمتصفح + قياس الأداء والوصول |
| `deploy/` | Dockerfile، docker-compose، Caddyfile، `.env.example`، CI، سكربت فحص ما بعد النشر |
| `manage.py` | أوامر: `init-db` `create-superuser` `migrate-site` `serve` `scheduler` `backup` `restore` `verify-audit` `purge-submissions` |
| `docs/` | هذه الوثائق |

## تشغيل محلي (تطوير)
```bash
pip install -r requirements.txt
export MSY_SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(48))')"
export MSY_BACKUP_PASSPHRASE="$(python -c 'import secrets;print(secrets.token_urlsafe(24))')"
python manage.py init-db
python manage.py create-superuser --email you@ministry.example     # يسأل عن كلمة المرور؛ لا حسابات افتراضية
python manage.py migrate-site public/index.html                      # ترحيل الأخبار الحقيقية الثلاثة
python manage.py serve                                               # http://127.0.0.1:8080  (الموقع)  و /admin/ (اللوحة)
```
عند أول دخول للأدوار الحساسة تُفرض المصادقة الثنائية (TOTP) قبل أي شيء آخر.

## الاختبارات
`python -m unittest tests.test_platform` · `python tests/e2e.py` (يتطلب playwright وChromium) · `python tests/perf_a11y.py`

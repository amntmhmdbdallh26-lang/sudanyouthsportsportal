#!/usr/bin/env python3
"""أوامر الإدارة: init-db | create-superuser | serve | backup | restore | verify-audit | migrate-site"""
import argparse, getpass, json, logging, os, sys
from socketserver import ThreadingMixIn
from wsgiref.simple_server import make_server, WSGIServer, WSGIRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from msy import audit, rbac, security as sec, backup as bk
from msy.app import App, now
from msy.config import Config
from msy.db import connect, tx


class Threaded(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class Quiet(WSGIRequestHandler):
    def log_message(self, *a): pass


def create_superuser(cfg, email, name, password, role="super_admin"):
    App(cfg)  # يهيّئ القاعدة والأدوار
    pr = sec.password_problems(password, cfg.min_password)
    if pr: raise SystemExit("كلمة مرور ضعيفة: " + ",".join(pr))
    db = connect(cfg.db_path)
    with tx(db):
        cur = db.execute("INSERT INTO users(email,name,pw_hash,must_change_pw,created_at) VALUES(?,?,?,?,?)", (email.lower(), name, sec.hash_password(password, cfg.scrypt_n), 0, now()))
        db.execute("INSERT INTO user_roles(user_id,role_id,scope_json,granted_at) VALUES(?,(SELECT id FROM roles WHERE key=?),'{}',?)", (cur.lastrowid, role, now()))
        audit.log(db, None, "user.create_superuser", "user", cur.lastrowid, {"email": email, "via": "manage.py"}, "cli")
    db.close()
    return cur.lastrowid


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("init-db"); s = sp.add_parser("create-superuser"); s.add_argument("--email", required=True); s.add_argument("--name", default="مدير النظام"); s.add_argument("--role", default="super_admin")
    sv = sp.add_parser("serve"); sv.add_argument("--host", default="127.0.0.1"); sv.add_argument("--port", type=int, default=8080)
    sp.add_parser("backup"); r = sp.add_parser("restore"); r.add_argument("file"); r.add_argument("--to", required=True)
    sp.add_parser("verify-audit"); pg = sp.add_parser("purge-submissions"); pg.add_argument("--days", type=int, required=True); sp.add_parser("scheduler"); m = sp.add_parser("migrate-site"); m.add_argument("html")
    a = ap.parse_args(); cfg = Config(); logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if a.cmd == "init-db": App(cfg); print("OK: قاعدة البيانات جاهزة في", cfg.db_path)
    elif a.cmd == "create-superuser":
        pw = os.environ.get("MSY_INITIAL_PASSWORD") or getpass.getpass("كلمة المرور (12 حرفاً على الأقل): ")
        print("تم إنشاء المستخدم id=%d. فعّل المصادقة الثنائية عند أول دخول." % create_superuser(cfg, a.email, a.name, pw, a.role))
    elif a.cmd == "serve":
        if not cfg.secret_key: raise SystemExit("MSY_SECRET_KEY مطلوب")
        app = App(cfg); app.start_scheduler(); print("http://%s:%d  (خادم تطوير؛ للإنتاج استخدم gunicorn: انظر docs/DEPLOYMENT.md)" % (a.host, a.port))
        make_server(a.host, a.port, app, server_class=Threaded, handler_class=Quiet).serve_forever()
    elif a.cmd == "purge-submissions":
        from datetime import datetime, timedelta, timezone
        cut = (datetime.now(timezone.utc) - timedelta(days=a.days)).strftime("%Y-%m-%dT%H:%M:%SZ"); db = connect(cfg.db_path)
        with tx(db):
            n = db.execute("DELETE FROM submissions WHERE status='closed' AND created_at<?", (cut,)).rowcount; audit.log(db, None, "submission.purge", "submission", "", {"days": a.days, "deleted": n}, "cli")
        print("حُذفت %d رسالة مغلقة أقدم من %d يوماً" % (n, a.days))
    elif a.cmd == "scheduler":
        import time
        app = App(cfg); print("المجدول يعمل (نشر المحتوى المجدول كل 20 ثانية)")
        while True:
            try: app.run_scheduler_once()
            except Exception: logging.exception("scheduler")
            time.sleep(20)
    elif a.cmd == "backup": print(bk.create(cfg))
    elif a.cmd == "restore":
        try: print("استُعيدت إلى", bk.restore(cfg, a.file, a.to))
        except RuntimeError as e: sys.exit("فشلت الاستعادة: " + str(e).splitlines()[0])
    elif a.cmd == "verify-audit":
        db = connect(cfg.db_path); res = audit.verify(db); print(json.dumps(res)); sys.exit(0 if res["ok"] else 1)
    elif a.cmd == "migrate-site":
        from tools_migrate import migrate_site; migrate_site(cfg, a.html)


if __name__ == "__main__":
    main()

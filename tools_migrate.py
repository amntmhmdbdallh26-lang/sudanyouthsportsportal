"""ترحيل المحتوى الحقيقي من الموقع الأصلي (HTML) إلى قاعدة البيانات عبر دورة الاعتماد نفسها.
يُرحَّل فقط ما هو محتوى معتمد فعلياً (3 أخبار حقيقية). الأخبار التجريبية («محتوى تجريبي») لا تُرحَّل."""
import base64, hashlib, html as H, json, re, uuid
from msy import audit, security as sec
from msy.app import App, now
from msy.db import connect, tx

REAL = ["disability-day-procession-2026", "sports-city-beautification-initiative-2026", "doha-youth-forum-2026"]


def _sys_user(db, email, name):
    r = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if r: return r
    db.execute("INSERT INTO users(email,name,pw_hash,status,is_system,created_at) VALUES(?,?,NULL,'disabled',1,?)", (email, name, now()))
    return db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()


def parse_news(site, slug):
    i = site.find('<section class="page" data-route="/media/news/%s"' % slug)
    if i < 0: return None
    sec_ = site[i:site.find("</section>", i)]
    g = lambda rx, d="": (re.search(rx, sec_, re.S) or [None, d])[1]
    title = H.unescape(re.sub(r"<[^>]+>", "", g(r"<h1[^>]*>(.*?)</h1>")))
    body_start = sec_.find('<div class="byline">'); body_start = sec_.find("</div>", body_start) + 6 if body_start > 0 else 0
    body_end = sec_.find('<div class="share share-ic">')
    paras = re.findall(r"<p>(.*?)</p>", sec_[body_start:body_end], re.S)
    img = re.search(r'<img[^>]+src="data:image/(webp|jpeg|png);base64,([A-Za-z0-9+/=]+)"', sec_)
    loc = H.unescape(re.sub(r"<[^>]+>", "", g(r'<span class="bl-loc">(.*?)</span>')))
    return {"slug": slug, "title": H.unescape(title), "summary": H.unescape(g(r'data-desc="([^"]*)"')), "date": g(r'<time datetime="([^"]+)"'),
            "location": loc.strip(), "paras": [H.unescape(p) for p in paras], "img": base64.b64decode(img.group(2)) if img else None,
            "author": H.unescape(re.sub(r"<[^>]+>", "", g(r'<span class="bl-au">(.*?)</span>'))).strip()}


def migrate_site(cfg, html_path, quiet=False):
    app = App(cfg); site = open(html_path, encoding="utf-8").read(); db = connect(cfg.db_path); done = []
    with tx(db):
        author = _sys_user(db, "migration-author@localhost", "ترحيل المحتوى (كاتب)"); approver = _sys_user(db, "migration-approver@localhost", "ترحيل المحتوى (معتمِد)")
    for slug in REAL:
        n = parse_news(site, slug)
        if not n or db.execute("SELECT 1 FROM content WHERE type='news' AND slug=?", (slug,)).fetchone(): continue
        aid = None
        with tx(db):
            if n["img"]:
                mime, ext = sec.sniff(n["img"]); name = uuid.uuid4().hex + "." + ext
                (cfg.upload_dir / name).write_bytes(n["img"])
                aid = db.execute("INSERT INTO assets(original_name,stored_name,mime,size,sha256,title,category,uploaded_by,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                                 (slug + "." + ext, name, mime, len(n["img"]), hashlib.sha256(n["img"]).hexdigest(), n["title"][:200], "news", author["id"], now())).lastrowid
            body = sec.sanitize_html("".join("<p>%s</p>" % H.escape(p) for p in n["paras"]))
            fields = {"location": n["location"], "date": n["date"], "migrated_from": "site-html"}
            if n["author"]: fields["author"] = n["author"]
            ts = n["date"] + "T09:00:00Z" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", n["date"] or "") else now()
            cid = db.execute("INSERT INTO content(type,slug,status,title_ar,summary,body,fields_json,sector,cover_asset_id,author_id,created_at,updated_at) VALUES('news',?,'draft',?,?,?,?,'media',?,?,?,?)",
                             (slug, n["title"], n["summary"], body, json.dumps(fields, ensure_ascii=False), aid, author["id"], ts, ts)).lastrowid
            c = db.execute("SELECT * FROM content WHERE id=?", (cid,)).fetchone()
            db.execute("INSERT INTO content_versions(content_id,version,snapshot_json,by_user,note,created_at) VALUES(?,?,?,?,?,?)", (cid, 1, app.snapshot(c), author["id"], "ترحيل من الموقع الأصلي", now()))
            audit.log(db, dict(author), "content.migrate", "news", cid, {"slug": slug, "source": "site-html"}, "cli")
            for act, who in (("submit", author), ("take_review", approver), ("mark_ready", approver), ("approve", approver), ("publish", approver)):
                c = app._apply(db, db.execute("SELECT * FROM content WHERE id=?", (cid,)).fetchone(), act, dict(who), "ترحيل", "cli")
            db.execute("UPDATE content SET published_at=? WHERE id=?", (ts, cid))
        done.append(slug)
    db.close()
    if not quiet: print("رُحِّل:", done or "لا جديد")
    return done

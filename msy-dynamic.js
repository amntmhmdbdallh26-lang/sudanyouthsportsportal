/* يربط الموقع العام بالمحتوى المنشور من لوحة الإدارة. إن لم يتوفر الخادم يبقى الموقع كما هو (تدهور سلس).
   المصدر الوحيد: /api/public (المنشور فقط). المحتوى يُعقَّم في الخادم، ويُعاد تعقيمه هنا بقائمة سماح (دفاع متعدد الطبقات). */
(function () {
  'use strict';
  var TEMPLATE = 'doha-youth-forum-2026', MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
  var OK = { P: 1, BR: 1, STRONG: 1, B: 1, EM: 1, I: 1, U: 1, H2: 1, H3: 1, H4: 1, UL: 1, OL: 1, LI: 1, BLOCKQUOTE: 1, A: 1, IMG: 1, TABLE: 1, THEAD: 1, TBODY: 1, TR: 1, TH: 1, TD: 1, FIGURE: 1, FIGCAPTION: 1, HR: 1, SPAN: 1 };
  function clean(node) {
    Array.prototype.slice.call(node.childNodes).forEach(function (n) {
      if (n.nodeType === 3) return;
      if (n.nodeType !== 1 || !OK[n.tagName]) { n.remove(); return; }
      Array.prototype.slice.call(n.attributes).forEach(function (a) {
        var k = a.name.toLowerCase(), v = a.value.trim().toLowerCase(), keep = false;
        if (n.tagName === 'A' && k === 'href') keep = /^(https?:|mailto:|#|\/(?!\/))/.test(v) && v.indexOf('javascript:') < 0;
        else if (n.tagName === 'A' && (k === 'rel' || k === 'title')) keep = true;
        else if (n.tagName === 'IMG' && (k === 'alt' || k === 'loading')) keep = true;
        else if (n.tagName === 'IMG' && k === 'src') keep = /^(\/uploads\/|https:\/\/)/.test(v);
        else if ((n.tagName === 'TD' || n.tagName === 'TH') && (k === 'colspan' || k === 'rowspan')) keep = /^\d{1,2}$/.test(v);
        if (!keep) n.removeAttribute(a.name);
      });
      if (n.tagName === 'IMG' && !n.getAttribute('src')) { n.remove(); return; }
      clean(n);
    });
  }
  function dateAr(iso) { var d = new Date(iso); if (isNaN(d)) return ''; return d.getUTCDate() + ' ' + MONTHS[d.getUTCMonth()] + ' ' + d.getUTCFullYear(); }
  function q(r, s) { return r.querySelector(s); }
  function setText(el, t) { if (el) el.textContent = t; }

  function inject(items) {
    var cardT = null, secT = null, list = q(document, 'section[data-route="/media"] article.news');
    var tl = document.querySelector('a.stretch[href="#/media/news/' + TEMPLATE + '"]'); cardT = tl && tl.closest('article.news');
    secT = document.querySelector('section.page[data-route="/media/news/' + TEMPLATE + '"]');
    if (!cardT || !secT) return 0;
    var added = 0, firstCard = list || cardT;
    items.forEach(function (it) {
      var route = '/media/news/' + it.slug;
      if (document.querySelector('section.page[data-route="' + route + '"]')) return;           // موجود أصلاً في الصفحة
      var dateIso = (it.fields && it.fields.date) || (it.published_at || '').slice(0, 10), ds = dateAr(dateIso + 'T12:00:00Z'), cat = 'أخبار رسمية', loc = (it.fields && it.fields.location) || '';
      // البطاقة
      var card = cardT.cloneNode(true); card.setAttribute('data-cat', cat); card.setAttribute('data-text', (it.title + ' ' + it.summary + ' ' + cat).slice(0, 600)); card.setAttribute('data-msy', '1');
      var im = q(card, 'img'); if (it.cover) { im.src = it.cover; im.alt = it.title; } else { var th = q(card, '.thumb'); if (th) th.remove(); }
      var tm = q(card, 'time'); tm.setAttribute('datetime', dateIso); tm.textContent = ds;
      var a = q(card, 'h3 a'); a.setAttribute('href', '#' + route); a.textContent = it.title; setText(q(card, 'p'), it.summary);
      var fv = q(card, '[data-fav]'); if (fv) { fv.setAttribute('data-fav', route); fv.setAttribute('data-fav-title', it.title); fv.setAttribute('aria-label', 'حفظ «' + it.title + '» في المفضلة'); fv.setAttribute('aria-pressed', 'false'); }
      firstCard.parentNode.insertBefore(card, firstCard);
      // صفحة الخبر
      var s = secT.cloneNode(true); s.setAttribute('data-route', route); s.setAttribute('data-title', it.title); s.setAttribute('data-desc', it.summary); s.setAttribute('hidden', ''); s.setAttribute('data-msy', '1');
      setText(q(s, 'h1'), it.title); setText(q(s, '.crumbs [aria-current]'), cat);
      var fig = q(s, 'figure.art-gal'); if (it.cover) { var g = q(fig, 'img'); g.src = it.cover; g.alt = it.title; setText(q(fig, 'figcaption'), '© وزارة الشباب والرياضة'); } else if (fig) fig.remove();
      var badges = s.querySelectorAll('.art-meta .badge'); if (badges[1]) setText(badges[1], (it.fields && it.fields.category) || 'الأنشطة والفعاليات');
      var t2 = q(s, '.art-meta time'); if (t2) { t2.setAttribute('datetime', dateIso); t2.textContent = 'تاريخ النشر : ' + ds; }
      var bl = q(s, '.bl-loc'); if (bl) { var svg = bl.querySelector('svg'); bl.textContent = ''; if (svg) bl.appendChild(svg); bl.appendChild(document.createTextNode((loc ? loc + ' – ' : '') + ds)); }
      var au = q(s, '.bl-au'); if (au) { if (it.fields && it.fields.author) au.textContent = it.fields.author; else au.remove(); }
      var words = (it.body || '').replace(/<[^>]+>/g, ' ').split(/\s+/).length, mins = Math.max(1, Math.round(words / 180)), rt = q(s, '.bl-rt');
      if (rt) { var sv = rt.querySelector('svg'); rt.textContent = ''; if (sv) rt.appendChild(sv); rt.appendChild(document.createTextNode('وقت القراءة نحو ' + (mins === 1 ? 'دقيقة' : mins === 2 ? 'دقيقتين' : mins + ' دقائق'))); }
      var body = q(s, 'article.article-body'), share = q(body, '.share'), byline = q(body, '.byline');
      Array.prototype.slice.call(body.children).forEach(function (n) { if (n !== byline && n.tagName === 'P') n.remove(); });
      var tpl = document.createElement('template'); tpl.innerHTML = it.body || ''; clean(tpl.content);
      var ref = share || null; Array.prototype.slice.call(tpl.content.childNodes).forEach(function (n) { body.insertBefore(n, ref); });
      var fav = q(s, '[data-fav-page]'); if (fav) fav.setAttribute('aria-pressed', 'false');
      secT.parentNode.insertBefore(s, secT);
      // الشريط الإخباري
      document.querySelectorAll('.tk-set').forEach(function (set, i) { var tki = set.querySelector('a.tk-item'); if (!tki) return; var n = tki.cloneNode(true); n.setAttribute('href', '#' + route); n.textContent = it.title; set.insertBefore(n, set.firstChild); });
      added++;
    });
    if (added) {   // تحديث عدّاد «عرض X من Y» إن وُجد
      document.querySelectorAll('section[data-route="/media"] *').forEach(function (e) { if (!e.children.length && /^عرض \d+ من \d+$/.test(e.textContent.trim())) { var n = document.querySelectorAll('section[data-route="/media"] article.news').length; e.textContent = 'عرض ' + n + ' من ' + n; } });
    }
    return added;
  }

  /* نماذج الموقع (تواصل/مشاركة/نشرة): تُرسَل إلى الخادم بدل المعاينة المحلية. التحقق الأساسي هنا ثم التحقق الكامل في الخادم. */
  function bindForms() {
    document.addEventListener('submit', function (e) {
      var f = e.target; if (!f || !(f.matches && (f.matches('form[data-demo-form]') || f.matches('#nl-form')))) return;
      e.preventDefault(); e.stopImmediatePropagation();
      var nl = f.matches('#nl-form'), out = nl ? document.getElementById('nl-msg') : f.querySelector('.form-out'), val = function (n) { var i = f.querySelector('[name="' + n + '"]'); return i ? i.value : ''; };
      function say(t, ok) { if (!out) return; if (!nl) out.className = 'form-out form-msg ' + (ok ? 'ok' : 'warn'); out.textContent = t; }
      if (val('website')) return;
      var bad = null; f.querySelectorAll('.field').forEach(function (fd) { var i = fd.querySelector('.input'); if (!i) return; var b = !i.checkValidity() || (i.required && !i.value.trim()); fd.classList.toggle('err', b); i.setAttribute('aria-invalid', String(b)); if (b && !bad) bad = i; });
      if (nl) { var em = f.querySelector('[name="email"]'); if (!em.value.trim() || !em.checkValidity()) { say('أدخل بريدًا إلكترونيًا صحيحًا.', false); em.focus(); return; } }
      else if (bad) { say('راجع الحقول المحددة ثم أعد المحاولة.', false); bad.focus(); return; }
      var btn = f.querySelector('button[type=submit],button:not([type])'); if (btn) btn.disabled = true; say('جارٍ الإرسال…', true);
      fetch('/api/public/submissions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind: nl ? 'NEWSLETTER' : (val('kind') || 'CONTACT'), name: val('name'), email: val('email'), stateCode: val('stateCode'), subject: val('subject'), message: val('message'), website: val('website') }) })
        .then(function (r) { return r.json().then(function (j) { return { s: r.status, j: j }; }); })
        .then(function (x) { if (x.s === 201 || x.s === 200) { say(nl ? 'تم الاشتراك بنجاح. شكرًا لك.' : 'تم إرسال رسالتك إلى الوزارة. شكرًا لتواصلك.', true); f.reset(); } else if (x.s === 429) say('أرسلت عدداً كبيراً من الرسائل. حاول لاحقاً.', false); else say('تعذّر الإرسال. راجع الحقول ثم أعد المحاولة.', false); })
        .catch(function () { say('تعذّر الاتصال بالخادم. حاول لاحقاً.', false); })
        .then(function () { if (btn) btn.disabled = false; });
    }, true);
  }
  function run() {
    if (!window.fetch) return;
    fetch('/api/public/content?type=news&full=1&limit=100', { credentials: 'omit' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j || !j.items) return; var n = inject(j.items);
      if (n && location.hash.indexOf('#/media/news/') === 0) { var h = location.hash; location.hash = '#/'; location.hash = h; }   // إعادة التوجيه إن فُتح الرابط مباشرة
      document.documentElement.setAttribute('data-msy-dynamic', String(n));
    }).catch(function () { });
  }
  bindForms();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
})();

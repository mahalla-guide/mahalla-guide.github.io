// دليل المحلة الكبرى — سكربتات عامة (لا تتبع، لا خوادم خارجية)
(function () {
  var root = document.documentElement;
  var saved = null;
  try { saved = localStorage.getItem("mg-theme"); } catch (e) {}
  if (saved) root.setAttribute("data-theme", saved);
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-theme-toggle]");
    if (!b) return;
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("mg-theme", next); } catch (err) {}
    b.setAttribute("aria-pressed", next === "dark" ? "true" : "false");
  });
})();

// نسخ البريد الرسمي
(function () {
  document.addEventListener("click", function (e) {
    var b = e.target.closest(".contact-copy");
    if (!b) return;
    var text = b.getAttribute("data-copy"), box = b.closest("[data-contact]");
    var msg = box && box.querySelector(".contact-msg");
    function done(ok) {
      if (msg) msg.textContent = ok ? "تم النسخ" : "تعذّر النسخ، انسخه يدوياً";
      setTimeout(function () { if (msg) msg.textContent = ""; }, 2500);
    }
    function fallback() {
      var t = document.createElement("textarea");
      t.value = text; t.setAttribute("readonly", ""); t.style.position = "fixed"; t.style.opacity = "0";
      document.body.appendChild(t); t.select();
      var ok = false; try { ok = document.execCommand("copy"); } catch (err) {}
      document.body.removeChild(t); done(ok);
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, fallback);
    } else { fallback(); }
  });
})();

// المفضلة — أنشطة ومقالات محفوظة على جهاز الزائر (localStorage، بلا حساب ولا خادم)
(function () {
  var KEY = "mg-favorites-v1";
  function load() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || "[]");
      return Array.isArray(v) ? v.filter(function (f) {
        return f && (f.type === "business" || f.type === "article") && f.id && f.title &&
          /^\/(business\/b[0-9]+\/|blog\/[a-z0-9]+(-[a-z0-9]+)*\/)$/.test(f.url || "");
      }) : [];
    } catch (e) { return []; }
  }
  function save(list) { try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {} }
  function isFav(list, type, id) {
    return list.some(function (f) { return f.type === type && f.id === id; });
  }
  // Site root prefix from this script's own src (works at any page depth).
  var prefix = "";
  var scripts = document.querySelectorAll('script[src$="assets/js/main.js"]');
  if (scripts.length) prefix = scripts[0].getAttribute("src").replace(/assets\/js\/main\.js$/, "");

  function paint(btn, on) {
    btn.textContent = on ? "★ في المفضلة" : "☆ أضف للمفضلة";
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    btn.title = on ? "إزالة من المفضلة" : "حفظ في المفضلة على هذا الجهاز";
  }
  function paintAll() {
    var list = load();
    document.querySelectorAll("[data-fav-type]").forEach(function (btn) {
      paint(btn, isFav(list, btn.getAttribute("data-fav-type"), btn.getAttribute("data-fav-id")));
    });
    document.querySelectorAll("[data-fav-count]").forEach(function (el) {
      el.textContent = list.length ? " (" + list.length + ")" : "";
    });
  }
  function makeBtn(type, id, title, url, subtitle, compact) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn";
    if (compact) { btn.style.cssText = "min-height:32px;padding:2px 10px;font-size:13px;margin-inline-start:8px"; }
    btn.setAttribute("data-fav-type", type);
    btn.setAttribute("data-fav-id", id);
    btn.setAttribute("data-fav-title", title);
    btn.setAttribute("data-fav-url", url);
    btn.setAttribute("data-fav-subtitle", subtitle || "");
    btn.setAttribute("aria-label", "أضف «" + title + "» إلى المفضلة");
    return btn;
  }

  // Nav link «مفضلتي» with live count, on every page that has the main nav.
  var nav = document.querySelector(".nav");
  if (nav && !nav.querySelector('a[href$="favorites/"]')) {
    var a = document.createElement("a");
    a.href = prefix + "favorites/";
    a.textContent = "★ مفضلتي";
    var count = document.createElement("span");
    count.setAttribute("data-fav-count", "");
    a.appendChild(count);
    nav.appendChild(a);
  }

  var path = location.pathname;
  var mBiz = path.match(/\/business\/(b[0-9]+)\/?$/);
  var mArt = path.match(/\/blog\/([a-z0-9]+(?:-[a-z0-9]+)*)\/?$/);
  var h1 = document.querySelector("h1");
  if (h1 && (mBiz || (mArt && mArt[1] !== "suggest"))) {
    var type = mBiz ? "business" : "article";
    var id = mBiz ? mBiz[1] : mArt[1];
    var meta = document.querySelector('meta[name="description"]');
    var subtitle = meta ? (meta.getAttribute("content") || "").slice(0, 140) : "";
    var wrap = document.createElement("p");
    wrap.style.cssText = "margin:.75rem 0 0";
    wrap.appendChild(makeBtn(type, id, h1.textContent.trim(),
      type === "business" ? "/business/" + id + "/" : "/blog/" + id + "/", subtitle, false));
    var note = document.createElement("span");
    note.className = "mute";
    note.style.cssText = "margin-inline-start:8px;font-size:13px";
    note.textContent = "تُحفظ على هذا الجهاز";
    wrap.appendChild(note);
    h1.parentNode.insertBefore(wrap, h1.nextSibling);
  }

  // Compact buttons in blog cards and category tables.
  document.querySelectorAll(".card h2 a[href]").forEach(function (link) {
    var m = (link.getAttribute("href") || "").match(/^([a-z0-9]+(?:-[a-z0-9]+)*)\/$/);
    if (!m || !/\/blog\/?$/.test(path)) return;
    var card = link.closest(".card");
    var p = document.createElement("p");
    p.appendChild(makeBtn("article", m[1], link.textContent.trim(), "/blog/" + m[1] + "/", "", true));
    card.appendChild(p);
  });
  document.querySelectorAll("table.dt td a[href]").forEach(function (link) {
    var m = (link.getAttribute("href") || "").match(/business\/(b[0-9]+)\/$/);
    if (!m) return;
    link.parentNode.appendChild(makeBtn("business", m[1], link.textContent.trim(), "/business/" + m[1] + "/", "", true));
  });

  document.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-fav-type]");
    if (btn) {
      var type = btn.getAttribute("data-fav-type"), id = btn.getAttribute("data-fav-id");
      var list = load();
      if (isFav(list, type, id)) {
        list = list.filter(function (f) { return !(f.type === type && f.id === id); });
      } else {
        list.unshift({ type: type, id: id, title: btn.getAttribute("data-fav-title"),
          url: btn.getAttribute("data-fav-url"), subtitle: btn.getAttribute("data-fav-subtitle") || "",
          added_at: new Date().toISOString() });
      }
      save(list); paintAll(); renderList();
      return;
    }
    var rm = e.target.closest("[data-fav-remove]");
    if (rm) {
      var parts = rm.getAttribute("data-fav-remove").split(":");
      save(load().filter(function (f) { return !(f.type === parts[0] && f.id === parts[1]); }));
      paintAll(); renderList();
      return;
    }
    if (e.target.closest("[data-fav-clear]")) {
      if (confirm("حذف كل المفضلة من هذا الجهاز؟")) { save([]); paintAll(); renderList(); }
    }
  });

  function renderList() {
    var box = document.querySelector("[data-fav-list]");
    if (!box) return;
    var list = load();
    box.textContent = "";
    if (!list.length) {
      var empty = document.createElement("div");
      var p = document.createElement("p");
      p.textContent = "لا شيء في مفضلتك بعد. افتح أي نشاط أو مقال واضغط «☆ أضف للمفضلة» وسيظهر هنا على هذا الجهاز.";
      empty.appendChild(p);
      [["تصفح الأنشطة", prefix + "categories/"], ["اقرأ المقالات", prefix + "blog/"]].forEach(function (x) {
        var link = document.createElement("a");
        link.className = "btn pri"; link.href = x[1]; link.textContent = x[0];
        link.style.marginInlineEnd = "8px";
        empty.appendChild(link);
      });
      box.appendChild(empty);
      return;
    }
    [["business", "أنشطة مفضلة"], ["article", "مقالات مفضلة"]].forEach(function (group) {
      var items = list.filter(function (f) { return f.type === group[0]; });
      if (!items.length) return;
      var h = document.createElement("h2"); h.textContent = group[1] + " (" + items.length + ")";
      box.appendChild(h);
      items.forEach(function (f) {
        var card = document.createElement("article"); card.className = "card";
        var h3 = document.createElement("h3");
        var link = document.createElement("a"); link.href = f.url; link.textContent = f.title;
        h3.appendChild(link); card.appendChild(h3);
        if (f.subtitle) { var s = document.createElement("p"); s.textContent = f.subtitle; card.appendChild(s); }
        var rm = document.createElement("button");
        rm.type = "button"; rm.className = "btn"; rm.textContent = "إزالة من المفضلة";
        rm.setAttribute("data-fav-remove", f.type + ":" + f.id);
        card.appendChild(rm);
        box.appendChild(card);
      });
    });
    var clear = document.createElement("button");
    clear.type = "button"; clear.className = "btn"; clear.textContent = "حذف كل المفضلة";
    clear.setAttribute("data-fav-clear", "");
    box.appendChild(clear);
  }

  paintAll();
  renderList();
})();

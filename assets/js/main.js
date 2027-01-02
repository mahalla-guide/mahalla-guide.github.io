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
    nav.insertBefore(a, nav.querySelector(".nav-more"));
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

// مشاركة النشاط — كابشن جاهز مثل المقالات (طلب المستخدم 2026-12-30)
(function () {
  if (!/\/business\/b[0-9]+\/?$/.test(location.pathname)) return;
  if (document.querySelector("[data-activity-share]")) return;
  var h1 = document.querySelector("h1");
  if (!h1) return;
  var name = h1.textContent.trim();
  var url = location.origin + location.pathname.replace(/\/?$/, "/");
  function clean(s) { return (s || "").replace(/\s+/g, " ").trim(); }
  var fields = {};
  document.querySelectorAll("table tr").forEach(function (tr) {
    var th = tr.querySelector("th"), td = tr.querySelector("td");
    if (th && td) fields[clean(th.textContent)] = clean(td.textContent);
  });
  var sector = fields["القطاع"] || "", sub = fields["التصنيف الفرعي"] || "";
  var area = fields["المنطقة"] || "", address = fields["الحي / الشارع"] || "";
  if (address.length > 120) address = address.slice(0, 117).trim() + "…";
  var kind = [sector, sub].filter(Boolean).join(" · ");
  var where = [kind, area].filter(Boolean).join(" — ");
  // No phone in the caption: contact details stay behind the link, where
  // the owner's consent/admin visibility choice already governs them.
  var lines = ["«" + name + "»"];
  if (where) lines.push(where);
  if (address && address !== area) lines.push(address);
  lines.push("👇 شوف التفاصيل وبيانات التواصل من هنا:", url);
  var caption = lines.join("\n");
  var noUrl = caption.slice(0, caption.length - url.length - 1);
  var shortLines = lines.filter(function (l) { return l !== address; });
  var shortNoUrl = shortLines.slice(0, -1).join("\n");
  var q = encodeURIComponent;

  function copyCaption(btn, doneText) {
    function done(ok) {
      if (ok && btn) btn.textContent = doneText;
    }
    function fallback() {
      var t = document.createElement("textarea");
      t.value = caption; t.setAttribute("readonly", "");
      t.style.position = "fixed"; t.style.opacity = "0";
      document.body.appendChild(t); t.select();
      var ok = false; try { ok = document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(t); done(ok);
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(caption).then(function () { done(true); }, fallback);
    } else { fallback(); }
  }

  var section = document.createElement("section");
  section.setAttribute("data-activity-share", "");
  section.style.cssText = "margin:1.5rem 0";
  var h2 = document.createElement("h2"); h2.textContent = "شارك النشاط";
  section.appendChild(h2);
  var preview = document.createElement("p");
  lines.forEach(function (line, i) {
    if (i) preview.appendChild(document.createElement("br"));
    preview.appendChild(document.createTextNode(line));
  });
  section.appendChild(preview);
  var row = document.createElement("div");
  row.style.cssText = "display:flex;flex-wrap:wrap;gap:8px";
  section.appendChild(row);

  var native = document.createElement("button");
  native.type = "button"; native.className = "btn pri"; native.textContent = "مشاركة الآن";
  native.addEventListener("click", function () {
    if (navigator.share) {
      navigator.share({ title: name, text: noUrl, url: url }).catch(function () {});
    } else {
      copyCaption(native, "تم نسخ الكابشن ✓ الصقه في أي تطبيق");
    }
  });
  row.appendChild(native);

  // Facebook/LinkedIn ignore prefilled text, so clicking them also copies
  // the caption for pasting (same behaviour as article sharing).
  [["واتساب", "https://wa.me/?text=" + q(caption), false],
   ["فيسبوك", "https://www.facebook.com/sharer/sharer.php?u=" + q(url) + "&quote=" + q(noUrl), true],
   ["إكس", "https://twitter.com/intent/tweet?text=" + q(shortNoUrl) + "&url=" + q(url), false],
   ["تيليجرام", "https://t.me/share/url?url=" + q(url) + "&text=" + q(noUrl), false],
   ["لينكدإن", "https://www.linkedin.com/sharing/share-offsite/?url=" + q(url) + "&title=" + q(name) + "&summary=" + q(noUrl), true]
  ].forEach(function (item) {
    var a = document.createElement("a");
    a.className = "btn"; a.href = item[1]; a.target = "_blank";
    a.rel = "noopener noreferrer"; a.textContent = item[0];
    a.setAttribute("aria-label", "شارك على " + item[0]);
    if (item[2]) a.addEventListener("click", function () { copyCaption(null, ""); });
    row.appendChild(a);
  });

  var copyBtn = document.createElement("button");
  copyBtn.type = "button"; copyBtn.className = "btn"; copyBtn.textContent = "نسخ الكابشن والرابط";
  copyBtn.addEventListener("click", function () { copyCaption(copyBtn, "تم نسخ الكابشن ✓"); });
  row.appendChild(copyBtn);

  var note = document.createElement("p");
  note.className = "mute"; note.style.cssText = "margin:.6rem 0 0";
  note.textContent = "اضغط «مشاركة الآن» ليظهر الكابشن تلقائياً في تطبيقك. فيسبوك ولينكدإن قد لا يعرضان النص الجاهز، فعند الضغط عليهما يُنسخ الكابشن لتلصقه فوق الرابط.";
  section.appendChild(note);

  var similar = null;
  document.querySelectorAll("h2").forEach(function (el) {
    if (!similar && clean(el.textContent).indexOf("أنشطة مشابهة") === 0) similar = el;
  });
  if (similar) {
    similar.parentNode.insertBefore(section, similar);
  } else {
    var table = document.querySelector("table");
    if (table && table.parentNode) table.parentNode.insertBefore(section, table.nextSibling);
    else document.body.appendChild(section);
  }
})();

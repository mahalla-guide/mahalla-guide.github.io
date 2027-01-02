// تصفح وفلاتر متقدمة — مناطق + أنشطة.
// البيانات تُحمَّل بـfetch من data/browse-index.json (ملف مولّد مع كل بناء،
// حقول عرض فقط: بلا حقول مصدر وبلا أرقام هاتف — الهاتف/واتساب قيم منطقية
// لتوفر وسيلة معروضة بموافقة فقط). الترقيم 50 نتيجة في الصفحة.
(function () {
  "use strict";
  var PAGE_SIZE = 50;
  var data = [];
  var page = 1;
  var TP = { unit: "وحدة محلية", village: "قرية", main_village: "قرية رئيسية", dependent_village: "قرية تابعة", hamlet_izba: "عزبة", business: "نشاط" };
  function norm(s) {
    return (s || "").normalize("NFKD").replace(/[\u0300-\u036f\u064b-\u065f\u0670]/g, "")
      .replace(/[أإآ]/g, "ا").replace(/ؤ/g, "و").replace(/ئ/g, "ي")
      .replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/\s+/g, "").toLowerCase();
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function el(id) { return typeof document === "undefined" ? null : document.getElementById(id); }
  var q = el("b-q"), fu = el("b-unit"), fv = el("b-village"),
      fk = el("b-kind"), fc = el("b-coords"), fsec = el("b-sector"), fph = el("b-phone"), fw = el("b-whatsapp"),
      out = el("b-results"), cnt = el("b-count"), pager = el("b-pager");

  // منطق الفلترة نفسه كما كان قبل التخفيف (نفس الشروط ونفس الباراميترات).
  // ترتيب النتائج يأتي من ملف البيانات نفسه (مرتب عند البناء)، فلا حقل حالة هنا.
  function filter(records, f) {
    var nq = norm(f.q || "");
    return records.filter(function (r) {
      if (f.kind && r.kind !== f.kind) return false;
      if (f.village && r.id !== f.village && r.parent_id !== f.village) return false;
      if (f.unit && r.unit !== f.unit && r.name !== f.unit) return false;
      if (f.coords === "yes" && !r.coords) return false;
      if (f.coords === "no" && r.coords) return false;
      if (f.sector && (r.kind !== "business" || r.sector !== f.sector)) return false;
      if (f.phone) {
        if (r.kind !== "business") return false;
        if (f.phone === "yes" && !r.phone) return false;
        if (f.phone === "no" && r.phone) return false;
      }
      if (f.wa) {
        if (r.kind !== "business") return false;
        if (f.wa === "yes" && !r.whatsapp) return false;
        if (f.wa === "no" && r.whatsapp) return false;
      }
      if (nq && (r.norm || "").indexOf(nq) === -1) return false;
      return true;
    });
  }
  function paginate(hits, p) {
    var pages = Math.max(1, Math.ceil(hits.length / PAGE_SIZE));
    var cur = Math.min(Math.max(1, p || 1), pages);
    return { page: cur, pages: pages, items: hits.slice((cur - 1) * PAGE_SIZE, cur * PAGE_SIZE) };
  }
  // للاختبارات في Node دون متصفح
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { filter: filter, paginate: paginate, norm: norm, PAGE_SIZE: PAGE_SIZE };
    return;
  }

  function currentFilters() {
    return {
      q: q.value, unit: fu.value, village: fv.value, kind: fk ? fk.value : "",
      coords: fc.value, sector: fsec ? fsec.value : "",
      phone: fph ? fph.value : "", wa: fw ? fw.value : ""
    };
  }
  function fillVillages() {
    var u = fu.value, keep = fv.value;
    var vs = data.filter(function (r) { return r.kind === "village" && (!u || r.unit === u); });
    fv.innerHTML = '<option value="">كل القرى</option>' + vs.map(function (r) {
      return '<option value="' + esc(r.id) + '">' + esc(r.name) + "</option>";
    }).join("");
    fv.value = keep;
    if (fv.value !== keep) fv.value = "";
    fv.dispatchEvent(new Event("cb-refresh"));
  }
  function draw() {
    var hits = filter(data, currentFilters());
    var pg = paginate(hits, page);
    page = pg.page;
    var from = hits.length ? (pg.page - 1) * PAGE_SIZE + 1 : 0;
    var to = (pg.page - 1) * PAGE_SIZE + pg.items.length;
    cnt.textContent = hits.length + " نتيجة" + (hits.length > PAGE_SIZE ? " — عرض " + from + "–" + to : "");
    out.innerHTML = pg.items.map(function (r) {
      var secCell = r.kind === "business" ? (r.sector_name || "") : "";
      return "<tr><td><a href='" + esc(r.href) + "'>" + esc(r.name) + "</a></td><td>" + esc(TP[r.type] || r.type) +
        "</td><td>" + esc(r.unit || "—") + "</td><td>" + esc(secCell) + "</td><td>" +
        (r.coords ? "✓" : "—") + "</td></tr>";
    }).join("") || "<tr><td>لا نتائج مطابقة</td></tr>";
    if (pager) {
      pager.innerHTML = pg.pages > 1
        ? '<button type="button" class="btn ghost" id="b-prev"' + (pg.page <= 1 ? " disabled" : "") + ">السابق</button>" +
          '<span class="sub">صفحة ' + pg.page + " من " + pg.pages + "</span>" +
          '<button type="button" class="btn ghost" id="b-next"' + (pg.page >= pg.pages ? " disabled" : "") + ">التالي</button>"
        : "";
      var prev = el("b-prev"), next = el("b-next");
      if (prev) prev.addEventListener("click", function () { page -= 1; run(false); });
      if (next) next.addEventListener("click", function () { page += 1; run(false); });
    }
  }
  var FIELDS = { q: q, unit: fu, village: fv, kind: fk, coords: fc, sector: fsec, phone: fph, wa: fw };
  function toURL() {
    var p = new URLSearchParams();
    Object.keys(FIELDS).forEach(function (k) { if (FIELDS[k] && FIELDS[k].value) p.set(k, FIELDS[k].value); });
    if (page > 1) p.set("page", String(page));
    var qs = p.toString();
    if (window.history && history.replaceState) history.replaceState(null, "", location.pathname + (qs ? "?" + qs : ""));
  }
  function setVal(f, v) {
    f.value = v;
    if (f.tagName === "SELECT" && f.value !== v) f.value = "";
    f.dispatchEvent(new Event("cb-refresh"));
  }
  function run(resetPage) {
    if (resetPage) page = 1;
    draw(); toURL();
  }
  function bind() {
    [q, fv, fk, fc, fsec, fph, fw].forEach(function (x) {
      if (x) x.addEventListener("input", function () { run(true); });
    });
    fu.addEventListener("input", function () { fillVillages(); run(true); });
    el("b-reset").addEventListener("click", function () {
      Object.keys(FIELDS).forEach(function (k) { if (FIELDS[k]) { FIELDS[k].value = ""; FIELDS[k].dispatchEvent(new Event("cb-refresh")); } });
      fillVillages(); run(true);
    });
  }
  function init() {
    bind();
    fillVillages();
    var P = new URLSearchParams(location.search);
    if (P.get("unit")) { setVal(fu, P.get("unit")); fillVillages(); }
    Object.keys(FIELDS).forEach(function (k) { if (FIELDS[k] && P.get(k) && k !== "unit") setVal(FIELDS[k], P.get(k)); });
    var p = parseInt(P.get("page") || "1", 10);
    page = isNaN(p) || p < 1 ? 1 : p;
    draw(); toURL();
  }
  cnt.textContent = "جارٍ تحميل البيانات…";
  fetch("../data/browse-index.json")
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (d) {
      data = (d && d.records) || [];
      var sectorNames = {};
      if (fsec) Array.prototype.forEach.call(fsec.options, function (o) { sectorNames[o.value] = o.textContent; });
      data.forEach(function (r) {
        r.norm = norm(r.name);
        if (r.kind === "business" && !r.sector_name) r.sector_name = sectorNames[r.sector] || r.sector || "";
      });
      init();
    })
    .catch(function () {
      cnt.textContent = "تعذر تحميل بيانات التصفح، حدّث الصفحة وحاول مرة أخرى.";
      out.innerHTML = "<tr><td>تعذر تحميل البيانات</td></tr>";
    });
})();

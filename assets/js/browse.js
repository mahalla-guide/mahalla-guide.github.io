// تصفح وفلاتر متقدمة — مناطق + أنشطة بمصادر معلنة
(function () {
  var data = window.BROWSE_DATA || [];
  var ST = { verified_official: "مؤكد رسمياً", reported_secondary: "بيانات ثانوية قيد التحقق", UNVERIFIED: "مصدر مفتوح غير مؤكد", PUBLISHED: "منشور بمصدر معلن", VERIFIED: "مؤكد رسمياً", PENDING: "قيد المراجعة", INCOMPLETE: "بيانات ناقصة" };
  var TP = { unit: "وحدة محلية", village: "قرية", main_village: "قرية رئيسية", dependent_village: "قرية تابعة", hamlet_izba: "عزبة", business: "نشاط" };
  function norm(s) {
    return (s || "").replace(/[ً-ْٰ]/g, "").replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/\s+/g, "");
  }
  function el(id) { return document.getElementById(id); }
  var q = el("b-q"), fu = el("b-unit"), fv = el("b-village"), fs = el("b-status"),
      fk = el("b-kind"), fc = el("b-coords"), fsec = el("b-sector"), fph = el("b-phone"), fw = el("b-whatsapp"),
      out = el("b-results"), cnt = el("b-count");
  function fillVillages() {
    var u = fu.value;
    var vs = data.filter(function (r) { return r.kind === "village" && (!u || r.unit === u); });
    fv.innerHTML = '<option value="">كل القرى</option>' + vs.map(function (r) {
      return '<option value="' + r.id + '">' + r.name + "</option>";
    }).join("");
    fv.dispatchEvent(new Event("cb-refresh"));
  }
  function draw() {
    var nq = norm(q.value), u = fu.value, vid = fv.value, st = fs.value, co = fc.value,
        sec = fsec ? fsec.value : "", ph = fph ? fph.value : "", wa = fw ? fw.value : "";
    var kd = fk ? fk.value : "";
    var hits = data.filter(function (r) {
      if (kd && r.kind !== kd) return false;
      if (vid && r.id !== vid && r.parent_id !== vid) return false;
      if (u && r.unit !== u && r.name !== u) return false;
      if (st && r.status !== st) return false;
      if (co === "yes" && !r.coords) return false;
      if (co === "no" && r.coords) return false;
      if (sec && (r.kind !== "business" || r.sector !== sec)) return false;
      if (ph) {
        if (r.kind !== "business") return false;
        if (ph === "yes" && !r.phone) return false;
        if (ph === "no" && r.phone) return false;
      }
      if (wa) {
        if (r.kind !== "business") return false;
        if (wa === "yes" && !r.whatsapp) return false;
        if (wa === "no" && r.whatsapp) return false;
      }
      if (nq && r.norm.indexOf(nq) === -1) return false;
      return true;
    });
    var RANK = { verified_official: 0, VERIFIED: 0, PUBLISHED: 1, reported_secondary: 2, UNVERIFIED: 3 };
    hits.sort(function (a, b) {
      var ra = RANK[a.status] !== undefined ? RANK[a.status] : 4, rb = RANK[b.status] !== undefined ? RANK[b.status] : 4;
      if (ra !== rb) return ra - rb;
      return (a.name || "").localeCompare(b.name || "", "ar");
    });
    cnt.textContent = hits.length + " نتيجة";
    out.innerHTML = hits.slice(0, 300).map(function (r) {
      var secCell = r.kind === "business" ? (r.sector_name || "") : "";
      return "<tr><td><a href='" + r.href + "'>" + r.name + "</a></td><td>" + (TP[r.type] || r.type) +
        "</td><td>" + (r.unit || "—") + "</td><td>" + secCell + "</td><td>" +
        ((r.kind === "business" && r.status) ? '<span class="badge ' + ((r.status === "verified_official" || r.status === "VERIFIED") ? "v" : "s") + '">' + (ST[r.status] || r.status) + "</span>" : "") +
        "</td><td>" + (r.coords ? "✓ موسومة المصدر" : "—") + "</td></tr>";
    }).join("") || "<tr><td>لا نتائج مطابقة في البيانات الموثقة</td></tr>";
  }
  var FIELDS = { q: q, unit: fu, village: fv, kind: fk, status: fs, coords: fc, sector: fsec, phone: fph, wa: fw };
  function toURL() {
    var p = new URLSearchParams();
    Object.keys(FIELDS).forEach(function (k) { if (FIELDS[k] && FIELDS[k].value) p.set(k, FIELDS[k].value); });
    var qs = p.toString();
    if (window.history && history.replaceState) history.replaceState(null, "", location.pathname + (qs ? "?" + qs : ""));
  }
  function setVal(f, v) {
    f.value = v;
    if (f.tagName === "SELECT" && f.value !== v) f.value = "";
    f.dispatchEvent(new Event("cb-refresh"));
  }
  function run() { draw(); toURL(); }
  [q, fv, fk, fs, fc, fsec, fph, fw].forEach(function (x) { if (x) x.addEventListener("input", run); });
  fu.addEventListener("input", function () { fillVillages(); run(); });
  el("b-reset").addEventListener("click", function () {
    Object.keys(FIELDS).forEach(function (k) { if (FIELDS[k]) { FIELDS[k].value = ""; FIELDS[k].dispatchEvent(new Event("cb-refresh")); } });
    fillVillages(); run();
  });
  fillVillages();
  var P = new URLSearchParams(location.search);
  if (P.get("unit")) { setVal(fu, P.get("unit")); fillVillages(); }
  Object.keys(FIELDS).forEach(function (k) { if (FIELDS[k] && P.get(k) && k !== "unit") setVal(FIELDS[k], P.get(k)); });
  draw();
})();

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
      fc = el("b-coords"), fsec = el("b-sector"), fph = el("b-phone"), fw = el("b-whatsapp"),
      out = el("b-results"), cnt = el("b-count");
  function fillVillages() {
    var u = fu.value;
    var vs = data.filter(function (r) { return r.kind === "village" && (!u || r.unit === u); });
    fv.innerHTML = '<option value="">كل القرى</option>' + vs.map(function (r) {
      return '<option value="' + r.id + '">' + r.name + "</option>";
    }).join("");
  }
  function draw() {
    var nq = norm(q.value), u = fu.value, vid = fv.value, st = fs.value, co = fc.value,
        sec = fsec ? fsec.value : "", ph = fph ? fph.value : "", wa = fw ? fw.value : "";
    var hits = data.filter(function (r) {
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
        (r.status ? '<span class="badge ' + ((r.status === "verified_official" || r.status === "VERIFIED") ? "v" : "s") + '">' + (ST[r.status] || r.status) + "</span>" : "") +
        "</td><td>" + (r.coords ? "✓ موسومة المصدر" : "—") + "</td></tr>";
    }).join("") || "<tr><td>لا نتائج مطابقة في البيانات الموثقة</td></tr>";
  }
  [q, fu, fv, fs, fc, fsec, fph, fw].forEach(function (x) { if (x) x.addEventListener("input", draw); });
  fu.addEventListener("change", fillVillages);
  fillVillages(); draw();
})();

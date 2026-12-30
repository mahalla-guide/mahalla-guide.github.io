// بحث محلي فوري — يقرأ data/search-index.json ويقترح المناطق والتصنيفات.
// التطبيع العربي نفسه المستخدم عند بناء البيانات (همزات/تاء مربوطة/ألف مقصورة).
// نتائج المناطق تنقل إلى صفحاتها الفعلية؛ التصنيفات تعرض معلومة فقط حتى مرحلة صفحات القطاعات.
(function () {
  function norm(s) {
    return (s || "").replace(/[ً-ْٰ]/g, "")
      .replace(/[أإآ]/g, "ا").replace(/ؤ/g, "و").replace(/ئ/g, "ي").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/\s+/g, "");
  }
  var TYPES = { district: "حي", unit: "وحدة محلية", village: "قرية", hamlet: "عزبة", business: "نشاط", category: "قطاع", subcategory: "تصنيف فرعي" };
  var STATUS = { verified_official: "مؤكد رسمياً", reported_secondary: "بيانات ثانوية" };

  function init(box) {
    var input = box.querySelector("input[type=search]");
    var sug = box.querySelector(".sug");
    var index = null;
    function load(cb) {
      if (index) return cb();
      fetch("data/search-index.json").then(function (r) { return r.json(); })
        .then(function (d) { index = d.records; cb(); })
        .catch(function () { sug.innerHTML = "<button disabled>تعذر تحميل فهرس البحث</button>"; });
    }
    function variants(nq) {
      var vs = [nq];
      [/^عزبه/, /^قريه/].forEach(function (p) { if (p.test(nq)) vs.push(nq.replace(p, "")); });
      return vs;
    }
    function fuzzyVariants(nq) { // حذف حرف واحد — تسامح معقول مع الأخطاء الإملائية
      var out = [];
      for (var i = 0; i < nq.length; i++) out.push(nq.slice(0, i) + nq.slice(i + 1));
      return out;
    }
    function render(q) {
      var nq = norm(q);
      if (nq.length < 2) { sug.hidden = true; sug.innerHTML = ""; return; }
      var hits = [], seen = {};
      variants(nq).forEach(function (v) {
        index.forEach(function (r) {
          if (!seen[r.name + r.type] && r.norm.indexOf(v) !== -1) { seen[r.name + r.type] = 1; hits.push(r); }
        });
      });
      if (!hits.length && nq.length >= 4) {
        fuzzyVariants(nq).forEach(function (v) {
          index.forEach(function (r) {
            if (!seen[r.name + r.type] && r.norm.indexOf(v) !== -1) { seen[r.name + r.type] = 1; hits.push(r); }
          });
        });
      }
      hits = hits.slice(0, 12);
      if (!hits.length) {
        sug.innerHTML = "<button disabled>لا نتائج مطابقة في البيانات الموثقة حالياً</button>";
      } else {
        sug.innerHTML = hits.map(function (r) {
          var meta = TYPES[r.type] + (r.parent ? " · " + r.parent : "");
          var st = "";
          return "<button type='button' data-href='" + (r.href || "") + "'>" +
            "<span>" + r.name + "</span><small>" + meta + st + "</small></button>";
        }).join("");
      }
      sug.hidden = false;
    }
    input.addEventListener("focus", function () { load(function () { render(input.value); }); });
    input.addEventListener("input", function () { load(function () { render(input.value); }); });
    document.addEventListener("click", function (e) {
      if (!box.contains(e.target)) { sug.hidden = true; return; }
      var b = e.target.closest("button[data-href]");
      if (b) {
        var href = b.getAttribute("data-href");
        if (href) { window.location.href = href; } else { sug.hidden = true; }
      }
    });
  }
  document.querySelectorAll(".fld[data-search]").forEach(function (box) {
    init(box);
    var form = box.closest("form");
    if (form) form.addEventListener("submit", function (e) {
      e.preventDefault();
      var v = box.querySelector("input[type=search]").value.trim();
      var u = form.querySelector("select");
      var qs = [];
      if (v) qs.push("q=" + encodeURIComponent(v));
    if (u && u.value !== "") qs.push("unit=" + encodeURIComponent(u.options[u.selectedIndex].textContent));
      window.location.href = "browse/" + (qs.length ? "?" + qs.join("&") : "");
    });
  });
})();

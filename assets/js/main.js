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

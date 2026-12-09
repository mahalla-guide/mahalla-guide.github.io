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

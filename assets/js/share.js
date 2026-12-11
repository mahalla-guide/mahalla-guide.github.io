/* قسم مشاركة دليل المحلة الكبرى — بلا مكتبات خارجية */
(function () {
  var URL_SITE = "https://www.daleelelmahalla.com/";
  var TITLE = "دليل المحلة الكبرى";
  var TEXT = "دليل المحلة الكبرى — المدينة والقرى والخدمات في مكان واحد";
  var go = document.getElementById("share-native");
  var copy = document.getElementById("share-copy");
  var msg = document.getElementById("share-msg");
  var plats = document.getElementById("share-platforms");
  if (!go || !copy || !msg) return;
  var timer = null;
  function say(t) {
    msg.textContent = t;
    if (timer) clearTimeout(timer);
    timer = setTimeout(function () { msg.textContent = ""; }, 4000);
  }
  go.addEventListener("click", function () {
    if (navigator.share) {
      navigator.share({ title: TITLE, text: TEXT, url: URL_SITE }).catch(function (e) {
        if (e && e.name === "AbortError") return; // المستخدم أغلق القائمة بنفسه
        say("تعذّرت المشاركة. جرّب نسخ الرابط أو منصات المشاركة بالأسفل.");
      });
    } else if (plats) {
      // بديل عند عدم دعم Web Share API: نوجّه الزائر لمنصات المشاركة المباشرة
      plats.scrollIntoView({ behavior: "smooth", block: "center" });
      plats.classList.add("share-hint");
      setTimeout(function () { plats.classList.remove("share-hint"); }, 1600);
    }
  });
  function done(ok) {
    say(ok ? "تم نسخ رابط دليل المحلة الكبرى بنجاح." : "تعذّر النسخ. انسخ الرابط من شريط العنوان.");
  }
  function legacyCopy() {
    var ta = document.createElement("textarea");
    ta.value = URL_SITE;
    ta.setAttribute("readonly", "");
    ta.style.position = "absolute";
    ta.style.insetInlineStart = "-999px";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (err) {}
    document.body.removeChild(ta);
    done(ok);
  }
  copy.addEventListener("click", function () {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(URL_SITE).then(function () { done(true); }, legacyCopy);
    } else {
      legacyCopy();
    }
  });
})();

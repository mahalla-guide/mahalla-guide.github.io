// قائمة منسدلة قابلة للبحث بالكتابة. تُحسّن select[data-combobox] دون مكتبات.
// إن لم يعمل السكربت يبقى select الأصلي ظاهراً ويعمل كالمعتاد.
(function () {
  function norm(s) {
    return (s || "").replace(/[ً-ْٰ]/g, "").replace(/[أإآ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/\s+/g, "");
  }
  var uid = 0;
  function enhance(sel) {
    if (sel._cb) { sel._cb.rebuild(); return; }
    var id = "cb" + (++uid), lbl = document.querySelector('label[for="' + sel.id + '"]');
    var wrap = document.createElement("div"); wrap.className = "cb";
    var input = document.createElement("input");
    input.type = "text"; input.className = "cb-input"; input.autocomplete = "off"; input.spellcheck = false;
    input.setAttribute("role", "combobox"); input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-expanded", "false"); input.setAttribute("aria-controls", id + "-list");
    input.setAttribute("enterkeyhint", "done");
    if (lbl) input.setAttribute("aria-labelledby", lbl.id || (lbl.id = id + "-lbl"));
    var clear = document.createElement("button");
    clear.type = "button"; clear.className = "cb-clear"; clear.hidden = true; clear.setAttribute("aria-label", "مسح الاختيار"); clear.textContent = "×";
    var list = document.createElement("ul");
    list.id = id + "-list"; list.className = "cb-list"; list.setAttribute("role", "listbox"); list.hidden = true;
    var status = document.createElement("div"); status.className = "cb-status"; status.setAttribute("role", "status"); status.setAttribute("aria-live", "polite");
    wrap.appendChild(input); wrap.appendChild(clear); wrap.appendChild(list); wrap.appendChild(status);
    sel.parentNode.insertBefore(wrap, sel.nextSibling);
    sel.classList.add("cb-native"); sel.tabIndex = -1; sel.setAttribute("aria-hidden", "true");
    var opts = [], shown = [], active = -1, open = false;
    function rebuild() {
      opts = Array.prototype.map.call(sel.options, function (o) { return { v: o.value, t: o.textContent, n: norm(o.textContent) }; });
      input.placeholder = (opts[0] && opts[0].v === "") ? opts[0].t.replace(/…$/, "") + "… اكتب للبحث" : "اكتب للبحث";
      syncFromSelect();
    }
    function syncFromSelect() {
      var o = sel.options[sel.selectedIndex];
      input.value = (o && o.value !== "") ? o.textContent : "";
      clear.hidden = !input.value;
    }
    function render(q) {
      var nq = norm(q);
      shown = opts.filter(function (o) { return o.v !== "" && (!nq || o.n.indexOf(nq) !== -1); });
      list.innerHTML = "";
      if (opts[0] && opts[0].v === "" && !nq) shown.unshift(opts[0]);
      shown.forEach(function (o, i) {
        var li = document.createElement("li");
        li.id = id + "-o" + i; li.setAttribute("role", "option"); li.textContent = o.v === "" ? opts[0].t.replace(/…$/, "") : o.t;
        if (o.v === sel.value) li.setAttribute("aria-selected", "true");
        li.addEventListener("mousedown", function (e) { e.preventDefault(); });
        li.addEventListener("click", function () { choose(o); });
        list.appendChild(li);
      });
      if (!shown.length) { var e = document.createElement("li"); e.className = "cb-empty"; e.textContent = "لا نتائج مطابقة"; list.appendChild(e); }
      status.textContent = shown.length ? shown.length + " خيار متاح" : "لا نتائج مطابقة";
      setActive(shown.length && nq ? 0 : -1);
    }
    function setActive(i) {
      var items = list.querySelectorAll('[role=option]');
      if (active >= 0 && items[active]) items[active].classList.remove("on");
      active = i;
      if (i >= 0 && items[i]) { items[i].classList.add("on"); input.setAttribute("aria-activedescendant", items[i].id); items[i].scrollIntoView({ block: "nearest" }); }
      else input.removeAttribute("aria-activedescendant");
    }
    function show() { if (open) return; open = true; list.hidden = false; input.setAttribute("aria-expanded", "true"); }
    function hide() { open = false; list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); active = -1; syncFromSelect(); }
    function choose(o) {
      sel.value = o.v; sel.dispatchEvent(new Event("input", { bubbles: true })); sel.dispatchEvent(new Event("change", { bubbles: true }));
      hide();
    }
    input.addEventListener("focus", function () { input.select(); render(""); show(); });
    input.addEventListener("click", function () { if (!open) { render(""); show(); } });
    input.addEventListener("input", function () { render(input.value); show(); clear.hidden = !input.value; });
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); if (!open) { render(input.value); show(); } setActive(Math.min(shown.length - 1, active + 1)); }
      else if (e.key === "ArrowUp") { e.preventDefault(); setActive(Math.max(0, active - 1)); }
      else if (e.key === "Enter") { if (open && active >= 0 && shown[active]) { e.preventDefault(); choose(shown[active]); } }
      else if (e.key === "Escape") { if (open) { e.preventDefault(); hide(); } }
      else if (e.key === "Home" && open) { e.preventDefault(); setActive(0); }
      else if (e.key === "End" && open) { e.preventDefault(); setActive(shown.length - 1); }
    });
    input.addEventListener("blur", function () { setTimeout(hide, 120); });
    clear.addEventListener("click", function () { sel.value = ""; sel.dispatchEvent(new Event("input", { bubbles: true })); sel.dispatchEvent(new Event("change", { bubbles: true })); syncFromSelect(); input.focus(); });
    sel.addEventListener("cb-refresh", rebuild);
    sel._cb = { rebuild: rebuild };
    rebuild();
  }
  window.initComboboxes = function (root) { (root || document).querySelectorAll("select[data-combobox]").forEach(enhance); };
  initComboboxes();
})();

/* ux-bridges: SortableJS. Load it after common.js. */
(function () {
  "use strict";
  // An exact version and its hash: the browser refuses a file that is not this one.
  var SRC = "https://cdn.jsdelivr.net/npm/sortablejs@1.15.2/Sortable.min.js";
  var HASH = "sha256-ymhDBwPE9ZYOkHNYZ8bpTSm1o943EH2BAOWjAQB+nm4=";

  function mount(el, props, emit) {
    var list = document.createElement("ul");
    var hint = uxBridges.hidden(), status = uxBridges.hidden();
    var sortable = null, ended = false, dragging = false, waiting = null;
    hint.id = el.getAttribute("data-channel-bridge-id") + "--hint";
    status.setAttribute("role", "status");
    el.replaceChildren(list, hint, status);

    function order() {
      return Array.from(list.children, function (item) { return item.dataset.id; });
    }

    // The items in the order on the page, new ones at the end.
    function arranged(next) {
      var now = order();
      function place(it) { return now.indexOf(it.id) + 1 || Infinity; }
      var items = (next.items || []).slice().sort(function (a, b) { return place(a) === place(b) ? 0 : place(a) - place(b); });
      return Object.assign({}, next, { items: items });
    }

    function show(given) {
      props = given;
      var focused = document.activeElement;
      var place = Array.from(list.children).indexOf(focused);
      var old = {};
      Array.from(list.children).forEach(function (item) { old["id " + item.dataset.id] = item; });
      if (props.label) list.setAttribute("aria-label", props.label);
      else list.removeAttribute("aria-label");
      hint.textContent = props.hint || "";
      (props.items || []).forEach(function (it, i) {
        var key = "id " + it.id;
        var item = old[key] || document.createElement("li");
        delete old[key];
        item.dataset.id = it.id;
        if (item.textContent !== it.text) item.textContent = it.text;
        item.className = props.itemClass || "";
        if (props.disabled) {
          ["tabindex", "aria-keyshortcuts", "aria-describedby"].forEach(function (name) { item.removeAttribute(name); });
        } else {
          item.tabIndex = 0;
          item.setAttribute("aria-keyshortcuts", "Alt+ArrowUp Alt+ArrowDown");
          item.setAttribute("aria-describedby", hint.id);
        }
        if (list.children[i] !== item) list.insertBefore(item, list.children[i] || null);
      });
      Object.keys(old).forEach(function (key) { old[key].remove(); });
      if (place >= 0 && document.activeElement !== focused) {
        // The item, or the one that took its place.
        var next = focused.parentNode === list ? focused : list.children[Math.min(place, list.children.length - 1)];
        if (next) next.focus({ preventScroll: true });
      }
      if (sortable) sortable.option("disabled", !!props.disabled);
    }

    function changed(item) {
      var now = order();
      props = arranged(props); // or the next update of another property would undo the move
      status.textContent = (props.moved || "").replace(/\{(item|place|count)\}/g, function (all, name) {
        return { item: item.textContent, place: now.indexOf(item.dataset.id) + 1, count: now.length }[name];
      });
      emit("change", { order: now });
    }

    // Dragging shuts out the keyboard, so the keys do the same.
    list.addEventListener("keydown", function (ev) {
      var up = ev.key === "ArrowUp";
      if (!ev.altKey || ev.ctrlKey || ev.metaKey || ev.shiftKey || (!up && ev.key !== "ArrowDown") || props.disabled || dragging) return;
      var item = ev.target;
      var other = up ? item.previousElementSibling : item.nextElementSibling;
      ev.preventDefault();
      if (!other) return;
      // The other one moves, so this one keeps the focus.
      list.insertBefore(other, up ? item.nextElementSibling : item);
      changed(item);
    });

    show(props);
    // Not `ready`: the keys work before the library is here, and without it.
    uxBridges.library("Sortable", SRC, HASH).then(function (Sortable) {
      if (ended) return;
      sortable = Sortable.create(list, {
        animation: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 150,
        disabled: !!props.disabled,
        onStart: function () { dragging = true; },
        onEnd: function (ev) {
          var next = waiting;
          dragging = false;
          waiting = null;
          if (ev.oldIndex !== ev.newIndex && !(next && next.disabled)) {
            changed(ev.item);
            if (next) next = arranged(next);
          }
          if (next) show(next);
        },
      });
    }).catch(function (error) { console.error("[ux-bridges] sortable:", error); });

    return {
      update: function (next, replace) {
        next = replace ? next : Object.assign({}, waiting || props, next);
        // Not under the visitor's hand.
        if (dragging) waiting = next;
        else show(next);
      },
      destroy: function () {
        ended = true;
        if (sortable) sortable.destroy();
        el.replaceChildren();
      },
    };
  }

  uxBridges.add("sortable", mount);
})();

/* Motion library (SITE-FRONT-R037): the one API pages use. Pages mark elements with data-motion and may call
   motion.reveal, motion.stagger, motion.draw, motion.count, motion.transition and motion.init. The code behind the
   API is small and replaceable; no page touches it. No dependency. */
(function () {
  "use strict";
  var root = document.documentElement;
  var reduced = false;
  try { reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { /* keep false */ }
  window.__moReady = true;
  var MAX_ANIMATED = 24;
  var io = null;

  function visible(el) {
    el.classList.add("is-in");
    if (el.getAttribute("data-motion") === "count") startCount(el);
    el.dispatchEvent(new CustomEvent("motion:in", { bubbles: true }));
  }
  function observe(el) {
    if (reduced || !io) { visible(el); return; }
    if (el.__moSeen) return;
    el.__moSeen = true;
    io.observe(el);
  }
  if (!reduced && "IntersectionObserver" in window) {
    io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        io.unobserve(entry.target);
        visible(entry.target);
      });
    }, { rootMargin: "0px 0px -6% 0px", threshold: 0.1 });
  }

  function startCount(el) {
    if (reduced || el.getAttribute("data-state") === "run") return;
    el.setAttribute("data-state", "run");
    // the overlay ends with the animation; the formatted text underneath shows again
    el.addEventListener("animationend", function done(ev) {
      if (ev.target !== el && ev.animationName !== "mo-count") return;
      el.removeAttribute("data-state");
      el.removeEventListener("animationend", done, true);
    }, true);
  }

  var api = {
    reduced: reduced,
    reveal: function (el) { if (el) { if (!el.hasAttribute("data-motion")) el.setAttribute("data-motion", "reveal"); observe(el); } },
    stagger: function (el) {
      if (!el) return;
      el.setAttribute("data-motion", "stagger");
      var kids = el.children, cap = parseInt(getComputedStyle(root).getPropertyValue("--stagger-max"), 10) || 10;
      for (var i = 0; i < kids.length; i++) {
        if (i >= MAX_ANIMATED) kids[i].classList.add("no-mo");
        else kids[i].style.setProperty("--i", Math.min(i, cap));
      }
      observe(el);
    },
    draw: function (el) {
      if (!el) return;
      el.setAttribute("data-motion", "draw");
      var parts = el.querySelectorAll("path,line,polyline,circle,rect");
      for (var i = 0; i < parts.length; i++) {
        if (!parts[i].hasAttribute("pathLength")) parts[i].setAttribute("pathLength", "1");
        if (!parts[i].style.getPropertyValue("--i") && el.hasAttribute("data-draw-stagger")) parts[i].style.setProperty("--i", i);
      }
      observe(el);
    },
    count: function (el) {
      if (!el) return;
      var to = el.getAttribute("data-to") || (el.textContent || "").replace(/[^0-9]/g, "");
      el.setAttribute("data-motion", "count");
      el.style.setProperty("--n", to);
      observe(el);
    },
    /* run a DOM change inside a view transition when the browser has one */
    transition: function (fn) {
      if (!reduced && typeof document.startViewTransition === "function") return document.startViewTransition(fn);
      fn();
      return null;
    },
    init: function (scope) {
      scope = scope || document;
      [].forEach.call(scope.querySelectorAll("[data-motion]"), function (el) {
        var kind = el.getAttribute("data-motion");
        if (kind === "stagger") api.stagger(el);
        else if (kind === "draw") api.draw(el);
        else if (kind === "count") api.count(el);
        else api.reveal(el);
      });
    }
  };
  window.motion = api;

  /* the theme switch cross-fades instead of snapping (SITE-FRONT-R035) */
  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest && ev.target.closest("[data-sx-theme]");
    if (!btn || reduced || typeof document.startViewTransition !== "function") return;
    ev.stopImmediatePropagation();
    var dark = root.getAttribute("data-theme") === "dark" ||
      (!root.getAttribute("data-theme") && window.matchMedia("(prefers-color-scheme: dark)").matches);
    root.classList.add("vt-theme");
    var run = api.transition(function () {
      var next = dark ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("sx-theme", next); } catch (e) { /* storage may be blocked */ }
    });
    if (run && run.finished) run.finished.then(function () { root.classList.remove("vt-theme"); }, function () { root.classList.remove("vt-theme"); });
    else root.classList.remove("vt-theme");
  }, true);

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { api.init(); });
  else api.init();
})();

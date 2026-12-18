/* The home page hero: a slow glacier-lake gradient drawn on one canvas (SITE-FRONT-R042).
   The static gradient behind it is the poster; this script only adds the movement. It loads after the page has
   settled, only where WebGL works and motion and data are allowed, pauses when the hero is out of view or the tab
   is hidden (the shader module does both), and costs about ten kilobytes compressed. */
(function () {
  "use strict";
  var host = document.querySelector("[data-hero-fx]");
  if (!host) return;
  var conn = navigator.connection || {};
  var reduced = false;
  try { reduced = matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { /* keep false */ }
  if (reduced || conn.saveData || /(^|-)2g$/.test(conn.effectiveType || "")) return;
  try {
    var probe = document.createElement("canvas");
    if (!probe.getContext("webgl2")) return;
  } catch (e) { return; }

  function hex(value) {
    value = (value || "").trim();
    var m = /^#([0-9a-f]{6})$/i.exec(value);
    if (!m) return null;
    var n = parseInt(m[1], 16);
    return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255, 1];
  }
  function colours() {
    var s = getComputedStyle(document.documentElement);
    var names = ["--glacier-vivid", "--lagoon-vivid", "--surf-2", "--jungle-vivid", "--glacier-soft", "--mango-vivid"];
    var out = names.map(function (n) { return hex(s.getPropertyValue(n)); }).filter(Boolean);
    return out.length >= 3 ? out : null;
  }
  function uniforms(c) {
    return {
      u_colors: c, u_colorsCount: c.length, u_distortion: 0.8, u_swirl: 0.35, u_grainMixer: 0, u_grainOverlay: 0,
      u_fit: 2, u_scale: 1.1, u_rotation: 0, u_offsetX: 0, u_offsetY: 0, u_originX: 0.5, u_originY: 0.5,
      u_worldWidth: 0, u_worldHeight: 0
    };
  }

  function start() {
    var c = colours();
    if (!c) return;
    import("/assets/vendor/paper-shaders/shader-mount.js").then(function (mount) {
      return import("/assets/vendor/paper-shaders/shaders/mesh-gradient.js").then(function (mesh) {
        // slow, small and capped: the pixel count stays well under a quarter of a 1080p frame
        var shader = new mount.ShaderMount(host, mesh.meshGradientFragmentShader, uniforms(c), undefined, 0.12, 0, 1, 520000);
        host.setAttribute("data-live", "true");
        var refresh = function () { var n = colours(); if (n) shader.setUniforms(uniforms(n)); };
        new MutationObserver(refresh).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
        try { matchMedia("(prefers-color-scheme: dark)").addEventListener("change", refresh); } catch (e) { /* older engines */ }
      });
    }).catch(function () { /* the poster stays */ });
  }
  if (document.readyState === "complete") setTimeout(start, 200); else addEventListener("load", function () { setTimeout(start, 200); });
})();

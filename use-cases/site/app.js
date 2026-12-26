/* Use-case explorer. Spec: ORG-CATALOGUE-R013 to R018. Vanilla, no network:
   the page carries its own data (built and verified at publication). */
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var D = JSON.parse(document.getElementById("uc-data").textContent);
  var root = document.getElementById("uc-app");
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  var cases = D.cases;
  var byId = {};
  var alias = {};
  cases.forEach(function (c) {
    byId[c.id] = c;
    (c.aliases || []).forEach(function (a) { alias[a] = c.id; });
  });
  var agents = D.agents || [];
  var agentById = {};
  agents.forEach(function (a) { agentById[a.id] = a; });
  var state = { who: "", want: "", status: "", q: "", aq: "", awho: "" };

  function h(tag, attrs, kids) {
    var el = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "class") el.className = v;
      else if (k === "text") el.textContent = v;
      else if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    });
    (kids || []).forEach(function (kid) {
      if (kid === null || kid === undefined || kid === false) return;
      el.appendChild(typeof kid === "string" ? document.createTextNode(kid) : kid);
    });
    return el;
  }
  function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); }
  function sys(id) { return D.systems[id] || { name: id, url: "#" }; }
  var STATUS = D.status;
  function badge(word, small) {
    var s = STATUS[word];
    return h("span", { class: "uc-badge uc-" + word + (small ? " uc-small" : ""), title: s.long, text: s.label });
  }
  /* Inline icons in one outline family (24px grid, 2px stroke). The shared
     site icon set replaces these paths when the shell ships it. */
  var ICONS = {
    read: ["M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z", "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z"],
    reason: ["M12 2l2.6 6.4L21 11l-6.4 2.6L12 20l-2.6-6.4L3 11l6.4-2.6z"],
    act: ["M4 12h14", "M13 6l6 6-6 6"],
    input: ["M12 5v14", "M5 12h14"],
    lock: ["M5 11h14v10H5z", "M8 11V7a4 4 0 0 1 8 0v4"],
    store: ["M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z", "M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6"]
  };
  function icon(name) {
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "uc-icon");
    svg.setAttribute("aria-hidden", "true");
    ICONS[name].forEach(function (d) {
      var p = document.createElementNS(NS, "path");
      p.setAttribute("d", d);
      svg.appendChild(p);
    });
    return svg;
  }
  var KIND = {
    read: { label: "Reads" },
    reason: { label: "Reasons" },
    act: { label: "Acts, after approval" },
    input: { label: "You provide" }
  };
  function sysIcon(id) {
    var s = sys(id);
    return s.icon ? h("img", { class: "uc-sysicon", src: s.icon, alt: "", width: "16", height: "16" }) : null;
  }

  /* ---------- routing: keep the old #uc-qN anchors working ---------- */
  function route() {
    var hash = decodeURIComponent(location.hash.replace(/^#/, ""));
    window.scrollTo(0, 0);
    if (!hash || hash === "/" ) return index();
    if (hash === "agents") return agentsIndex();
    if (hash.indexOf("agent/") === 0) {
      var ag = agentById[hash.slice(6)];
      /* Each agent has a page of its own inside the site (SITE-FRONT-R027): the old address opens it. */
      if (ag && /^https?:$/.test(location.protocol)) { location.replace("/agents/" + ag.id + "/"); return; }
      return ag ? agentPage(ag) : agentsIndex();
    }
    if (byId[hash]) return detail(byId[hash]);
    var key = hash.toLowerCase();
    if (alias[key]) { history.replaceState(null, "", "#" + alias[key]); return detail(byId[alias[key]]); }
    if (/^uc-q\d+$/.test(key)) return retired(key);
    return index();
  }

  /* ---------- index ---------- */
  function matches(c) {
    if (state.who && c.who.indexOf(state.who) < 0) return false;
    if (state.want && c.wants.indexOf(state.want) < 0) return false;
    if (state.status && c.avail.word !== state.status) return false;
    if (state.q) {
      var hay = (c.title + " " + c.question + " " + c.summary + " " +
        c.systems.map(function (s) { return sys(s).name; }).join(" ")).toLowerCase();
      var parts = state.q.toLowerCase().split(/\s+/).filter(Boolean);
      for (var i = 0; i < parts.length; i++) if (hay.indexOf(parts[i]) < 0) return false;
    }
    return true;
  }
  function card(c, big) {
    return h("a", { class: "uc-card" + (big ? " uc-feature" : ""), href: "#" + c.id }, [
      h("div", { class: "uc-card-top" }, [badge(c.avail.word, true)]),
      h("h3", { text: c.title }),
      h("p", { class: "uc-card-sum", text: c.summary }),
      c.standing ? h("p", { class: "uc-card-stand", text: "Standing job. It starts on: " + c.standing.when }) : null,
      h("div", { class: "uc-card-sys" }, c.systems.slice(0, 5).map(function (s) { return h("span", { class: "uc-chip" }, [sysIcon(s), sys(s).name]); })
        .concat(c.systems.length > 5 ? [h("span", { class: "uc-chip uc-more", text: "+" + (c.systems.length - 5) })] : [])),
      c.parallelText ? h("p", { class: "uc-card-par", text: c.parallelText }) : null
    ]);
  }
  function chips(list, key, allLabel, after) {
    var box = h("div", { class: "uc-chips", role: "group" });
    function one(id, label) {
      box.appendChild(h("button", {
        type: "button", class: "uc-fchip", "aria-pressed": String(state[key] === id), text: label,
        onclick: function () { state[key] = id; (after || renderIndexBody)(); syncChips(); }
      }));
    }
    one("", allLabel);
    list.forEach(function (x) { one(x.id, x.label); });
    return box;
  }
  function syncChips() {
    var groups = root.querySelectorAll(".uc-chips");
    var keys = ["who", "want", "status"];
    groups.forEach(function (g, i) {
      var vals = g.__vals;
      g.querySelectorAll("button").forEach(function (b, j) { b.setAttribute("aria-pressed", String(state[keys[i]] === vals[j])); });
    });
  }
  var bodyEl;
  function renderIndexBody() {
    clear(bodyEl);
    var list = cases.filter(matches);
    var filtered = state.who || state.want || state.status || state.q;
    var open = list.filter(function (c) { return c.avail.word !== "planned"; });
    var planned = list.filter(function (c) { return c.avail.word === "planned"; });
    if (!filtered) {
      var feat = open.filter(function (c) { return c.featured; });
      bodyEl.appendChild(h("h2", { class: "uc-h2", text: "Start with these" }));
      bodyEl.appendChild(h("div", { class: "uc-grid uc-grid-feature" }, feat.map(function (c) { return card(c, true); })));
      var core = open.concat(planned).filter(function (c) { return c.core; }).sort(function (x, y) { return x.core - y.core; });
      if (core.length) {
        bodyEl.appendChild(h("h2", { class: "uc-h2", text: "The core use cases" }));
        bodyEl.appendChild(h("p", { class: "uc-sub", text: "What the platform is for. Each has its own page, labelled with what is released." }));
        bodyEl.appendChild(h("ul", { class: "uc-core" }, core.map(function (c) {
          return h("li", null, [h("a", { href: "#" + c.id, text: c.title }), " ", badge(c.avail.word, true)]);
        })));
      }
      var jobs = open.filter(function (c) { return c.standing && !c.featured && !c.core; });
      if (jobs.length) {
        bodyEl.appendChild(h("h2", { class: "uc-h2", text: "Standing jobs" }));
        bodyEl.appendChild(h("p", { class: "uc-sub", text: "Work an agent does on its own, on a trigger, without a question. Each says what starts it." }));
        bodyEl.appendChild(h("div", { class: "uc-grid uc-jobs" }, jobs.map(function (c) { return card(c); })));
      }
      var rest = open.filter(function (c) { return !c.featured && !c.core && !c.standing; });
      planned = planned.filter(function (c) { return !c.core; });
      if (rest.length) bodyEl.appendChild(h("h2", { class: "uc-h2", text: "By what you want to do" }));
      var cluster = null;
      D.wants.forEach(function (w) {
        var group = rest.filter(function (c) { return c.wants[0] === w.id; });
        if (!group.length) return;
        var shown = 6;
        var small = group.length <= 3;
        var grid = h("div", { class: "uc-grid" + (small ? " uc-grid-fit" : "") });
        var more = h("button", { type: "button", class: "uc-btn uc-ghost uc-more-btn" });
        function paint() {
          clear(grid);
          group.slice(0, shown).forEach(function (c) { grid.appendChild(card(c)); });
          more.hidden = shown >= group.length;
          if (!more.hidden) more.textContent = "Show " + (group.length - shown) + " more";
        }
        more.addEventListener("click", function () { shown = group.length; paint(); });
        paint();
        var sec = h("section", { class: "uc-group" }, [
          h("h3", { class: "uc-h3", text: w.label + " (" + group.length + ")" }), grid, more
        ]);
        if (small) {
          if (!cluster) { cluster = h("div", { class: "uc-groups-small" }); bodyEl.appendChild(cluster); }
          cluster.appendChild(sec);
        } else { cluster = null; bodyEl.appendChild(sec); }
      });
      open = [];
    } else {
      bodyEl.appendChild(h("h2", { class: "uc-h2", text: list.length + (list.length === 1 ? " use case" : " use cases") }));
    }
    if (open.length) bodyEl.appendChild(h("div", { class: "uc-grid" }, open.map(function (c) { return card(c); })));
    if (!list.length) {
      bodyEl.appendChild(h("p", { class: "uc-empty", text: "Nothing matches. Clear a filter or search for a system by name." }));
      return;
    }
    if (planned.length) {
      bodyEl.appendChild(h("details", { class: "uc-planned-sec", open: filtered ? true : null }, [
        h("summary", { text: "Planned: " + planned.length + (planned.length === 1 ? " use case" : " use cases") + " that need work that is written down but not built" }),
        h("div", { class: "uc-grid" }, planned.map(function (c) { return card(c); }))
      ]));
    }
  }
  function heroExample() {
    var c = cases.filter(function (x) { return x.featured; })[0];
    if (!c) return null;
    var f = flow(c, true);
    return h("aside", { class: "uc-hero-ex", "aria-label": "A live example" }, [
      h("p", { class: "uc-eyebrow", text: "An example, drawn live" }),
      h("blockquote", { class: "uc-q uc-q-small" }, [h("p", { text: c.question })]),
      f,
      h("p", { class: "uc-hero-ans" }, [h("b", { text: "Comes back: " }), c.answer.intro]),
      h("a", { class: "uc-link", href: "#" + c.id, text: "Open this example" })
    ]);
  }
  function index() {
    document.title = "Use cases: what you can ask and what comes back";
    clear(root);
    var who = chips(D.who, "who", "Anyone"); who.__vals = [""].concat(D.who.map(function (x) { return x.id; }));
    var want = chips(D.wants, "want", "Anything"); want.__vals = [""].concat(D.wants.map(function (x) { return x.id; }));
    var st = chips(Object.keys(STATUS).map(function (k) { return { id: k, label: STATUS[k].label }; }), "status", "Any state");
    st.__vals = [""].concat(Object.keys(STATUS));
    var search = h("input", {
      type: "search", class: "uc-search", placeholder: "Search by question or system, for example nextcloud", "aria-label": "Search use cases",
      value: state.q, oninput: function (e) { state.q = e.target.value; renderIndexBody(); }
    });
    bodyEl = h("div", { class: "uc-body" });
    root.appendChild(h("section", { class: "uc-hero" }, [
      h("div", { class: "uc-hero-text" }, [
        h("p", { class: "uc-eyebrow", text: "Use cases" }),
        h("h1", { text: "Ask in plain words. Get an answer you can check." }),
        h("p", { class: "uc-lede", text: D.intro })
      ]),
      heroExample()
    ]));
    root.appendChild(h("p", { class: "uc-note", text: D.foot }));
    root.appendChild(h("p", { class: "uc-agents-link" }, [link("Browse all " + agents.length + " agents that ship with arbora and the connectors", "#agents")]));
    root.appendChild(h("p", { class: "uc-agents-link" }, [link("What you can ask and do, by connector", "by-connector/")]));
    root.appendChild(h("section", { class: "uc-filters", "aria-label": "Find a use case" }, [
      search,
      h("div", { class: "uc-frow" }, [h("span", { class: "uc-flabel", text: "I am" }), who]),
      h("details", { class: "uc-more-filters" }, [
        h("summary", { text: "More filters" }),
        h("div", { class: "uc-frow" }, [h("span", { class: "uc-flabel", text: "I want to" }), want]),
        h("div", { class: "uc-frow" }, [h("span", { class: "uc-flabel", text: "Availability" }), st])
      ])
    ]));
    root.appendChild(bodyEl);
    renderIndexBody();
    syncChips();
    drawWires();
    var ex = root.querySelector(".uc-flow");
    if (ex && !reduce.matches) { ex.classList.add("uc-play"); setTimeout(function () { ex.classList.remove("uc-play"); }, 2600); }
  }

  /* ---------- retired anchor ---------- */
  function retired(key) {
    index();
    document.title = "Use cases";
    var note = h("p", { class: "uc-note", role: "status", text: "The example you followed (" + key.toUpperCase() + ") is no longer on this page. The earlier version held several hundred generated examples; each one is now checked against the real connectors and agents, and the ones that could not be proven were removed." });
    root.insertBefore(note, root.firstChild);
  }

  /* ---------- detail ---------- */
  function section(title, id, kids) {
    return h("section", { class: "uc-sec", id: id }, [h("h2", { class: "uc-h2", text: title })].concat(kids));
  }
  function techBox(rows) {
    return h("details", { class: "uc-tech" }, [
      h("summary", { text: "Technical detail" }),
      h("dl", null, rows.reduce(function (acc, r) { acc.push(h("dt", { text: r[0] }), h("dd", null, [r[1]])); return acc; }, []))
    ]);
  }
  function link(text, href, ext) {
    return h("a", { href: href, class: "uc-link", target: ext ? "_blank" : null, rel: ext ? "noopener" : null, text: text });
  }
  function detail(c) {
    document.title = c.title + " - Use cases";
    clear(root);
    root.appendChild(h("nav", { class: "uc-crumb", "aria-label": "Breadcrumb" }, [link("\u2190 All use cases", "#")]));
    root.appendChild(h("header", { class: "uc-dhead" }, [
      h("div", { class: "uc-dhead-badges" }, [badge(c.avail.word), null,
        h("span", { class: "uc-tag", text: c.whoLabels.join(", ") })]),
      h("h1", { text: c.title }),
      c.serves ? h("p", { class: "uc-dim uc-serves", text: "Core use case " + c.serves.n + " of 14: " + c.serves.title }) : null,
      h("p", { class: "uc-lede", text: c.summary })
    ]));

    /* 1 the question + 2 the answer, side by side when wide */
    var q = h("blockquote", { class: "uc-q" }, [h("p", { text: c.question }), h("footer", { text: "Asked by: " + c.askedBy })]);
    var ans = c.answer;
    var ansEl = h("div", { class: "uc-answer" }, [
      h("p", { class: "uc-example-flag", text: "Example answer. Illustrative data, not a real result." }),
      h("p", { class: "uc-answer-intro", text: ans.intro }),
      h("ul", { class: "uc-stmts" }, ans.statements.map(function (s) {
        return h("li", null, [
          h("span", { text: s.text }),
          h("span", { class: "uc-ev" }, s.evidence.map(function (e) {
            return h("a", { class: "uc-evchip uc-k-" + e.kind, href: "#step-" + e.step, title: "Comes from this step: " + e.label,
              onclick: function (ev) { ev.preventDefault(); focusStep(e.step); }, text: e.label });
          }))
        ]);
      }))
    ]);
    if (c.situation) {
      root.appendChild(section("The situation", "situation", [h("p", { class: "uc-situation", text: c.situation })]));
    }
    root.appendChild(h("div", { class: "uc-two" }, [
      h("div", null, [h("h2", { class: "uc-h2", text: "The question" }), q]),
      h("div", null, [h("h2", { class: "uc-h2", text: "What comes back" }), ansEl])
    ]));

    /* 3 the flow */
    root.appendChild(section("How it is answered", "flow", [
      h("p", { class: "uc-sub", text: c.flowIntro }),
      legend(c),
      placesChoice(c),
      flow(c),
      h("div", { class: "uc-flow-actions" }, [
        h("button", { type: "button", class: "uc-btn uc-ghost", onclick: function () { replay(c); }, text: "Replay the order" })
      ])
    ]));

    /* the same case as prompt and saved workflow, and the specs behind it */
    root.appendChild(section("Start it", "start", [
      h("p", { class: "uc-sub", text: "The next release of arbora serves each use case as a prompt to every connected assistant. The prompt carries the whole plan above, so independent steps run at the same time." + (c.avail.word === "works_today" ? "" : " This one follows as soon as every part of it is released and connected.") }),
      h("p", null, ["Prompt in your assistant: ", h("code", { text: "usecase/" + c.id })]),
      h("p", null, ["Saved workflow, with the same name: planned. ", c.workflowRow ? link("See the requirement", c.workflowRow) : null])
    ]));
    root.appendChild(section("The specs behind it", "specs", [
      h("p", { class: "uc-sub", text: specsText(c) }),
      c.ownRow ? h("p", null, ["This use case: ", link(c.ownRow.row, c.ownRow.url)]) : null,
      h("details", { class: "uc-tech" }, [h("summary", { text: "Every part and its requirement" }),
        h("ul", null, c.parts.map(function (part) {
          return h("li", null, [h("code", { text: part.part }), " in " + (sys(part.repo) ? sys(part.repo).name : part.repo) + ": "].concat(
            part.rows.length ? part.rows.reduce(function (all, row, i) { return all.concat(i ? [", "] : [], [link(row.row, row.url)]); }, []) : [h("b", { text: "no requirement names it yet" })]));
        }))])
    ]));

    /* 4 agents */
    root.appendChild(section("Who takes part", "agents", c.agents.length ? [
      h("p", { class: "uc-sub", text: "These are the agents the connectors and arbora already serve. Each is a written prompt; open one to read exactly what it is told." }),
      h("div", { class: "uc-agents" }, c.agents.map(agentCard))
    ] : [h("p", { class: "uc-sub", text: "No served agent takes part in this one." })]));

    /* 5 approvals */
    root.appendChild(section("What needs approval", "approval", c.approvals.length ? [
      h("p", { class: "uc-sub", text: "For each change below, this says who is asked first: a person, or only your assistant's own permission prompt. Where a read also stores a copy of what it fetched, the step says so." }),
      h("ul", { class: "uc-appr" }, c.approvals.map(function (a) {
        return h("li", null, [
          h("b", { text: a.label }),
          h("p", null, [icon("lock"), a.asks ? " A person is asked: " : " Who is asked: ", h("b", { text: a.who }), "."]),
          h("ul", { class: "uc-rules" }, a.rules.map(function (r) {
            return h("li", { class: "uc-rule uc-rule-" + r.polarity }, [
              r.unreleased ? h("span", { class: "uc-chip uc-planned-chip", text: "Not yet released" }) : null,
              h("p", { text: r.plain }),
              h("details", { class: "uc-tech" }, [
                h("summary", { text: "Technical detail: the exact wording" }),
                h("p", null, [h("code", { text: r.exact })]),
                h("p", null, ["Written in ", link(r.source_label, r.source_url, true)])
              ])
            ]);
          }))
        ]);
      }))
    ] : [h("p", { class: "uc-sub", text: "No step here changes another system. Where a read stores a copy of what it fetched, the step says so." })]));

    /* 6 availability */
    root.appendChild(section("Does it work today?", "avail", [
      h("div", { class: "uc-avail uc-" + c.avail.word }, [
        h("div", null, [badge(c.avail.word), h("p", { class: "uc-avail-long", text: STATUS[c.avail.word].long })]),
        h("ul", null, c.avail.why.filter(function (w) { return !(c.missing || []).some(function (m) { return m.text === w; }); }).map(function (w) { return h("li", { text: w }); })),
        (c.missing && c.missing.length) ? h("div", null, [
          h("h3", { text: "What is not yet released" }),
          h("ul", null, c.missing.map(function (m) { return h("li", null, [m.text, m.url ? " " : "", m.url ? link("Owning specs", m.url, true) : null]); }))
        ]) : null,
        c.steps.some(function (s) { return s.planned_link; }) ? h("div", null, [
          h("h3", { text: "The requirements behind the missing parts" }),
          h("ul", null, c.steps.filter(function (s) { return s.planned_link; }).map(function (s) {
            return h("li", null, [link(s.planned_row, s.planned_link, true), " (" + s.label + ")"]);
          }))
        ]) : null
      ])
    ]));

    /* 7 links */
    root.appendChild(section("Go further", "links", [
      h("div", { class: "uc-linkgrid" }, [
        h("div", null, (c.systems.length ? [h("h3", { text: "The systems" })] : []).concat(c.systems.map(function (s) {
          return h("p", null, [sys(s).url ? link(sys(s).name, sys(s).url, true) : h("b", { text: sys(s).name }), " ", h("span", { class: "uc-dim", text: sys(s).what })]);
        }))),
        h("div", null, [h("h3", { text: "The engine" }), h("p", null, [
          "The reasoning and joining happen in the engine. See where each capability sits on the ",
          link("architecture map", D.canopy), "."
        ])].concat(c.engineUsed.map(function (e) { return h("p", { class: "uc-dim", text: e.label }); }))),
        h("div", null, [h("h3", { text: "Run this question" }), runBox(c)])
      ])
    ]));

    root.appendChild(techBox(c.technical.map(function (t) { return [t[0], h("span", { text: t[1] })]; })));
    startMotion(c);
  }

  function runBox(c) {
    var text = c.question;
    var out = h("div", { class: "uc-run" }, [
      h("p", { text: "Ask arbora in plain words, through any connected assistant or its ask tool:" }),
      h("pre", { class: "uc-pre", text: text }),
      h("button", { type: "button", class: "uc-btn", text: "Copy the question", onclick: function (e) {
        if (navigator.clipboard) navigator.clipboard.writeText(text);
        e.target.textContent = "Copied";
      } })
    ]);
    if (c.standing) {
      out.appendChild(h("p", { class: "uc-stand-run", text: "This is a standing job. It starts on: " + c.standing.when + ". Arbora sets a schedule up with schedules.create and lists what each run produced with schedules.runs." }));
    }
    out.appendChild(h("p", { class: "uc-dim", text: "Good to know: " + c.run.note }));
    return out;
  }

  function legend(c) {
    return h("ul", { class: "uc-legend", "aria-label": "How to read the steps" }, [
      h("li", null, [h("span", { class: "uc-swatch uc-k-read" }), " Reads from a system"]),
      h("li", null, [h("span", { class: "uc-swatch uc-k-reason" }), " Reasons over what was read"]),
      h("li", null, [h("span", { class: "uc-swatch uc-k-act" }), " Changes something in a system"]),
      h("li", null, [h("span", { class: "uc-swatch uc-k-join" }), " Connects two systems through a shared thing"]),
      h("li", null, [h("span", { class: "uc-swatch uc-k-yes" }), " Dashed arrow: waits for your yes, passes no data"])
    ]);
  }

  function waitsText(s, waits) {
    var data = waits.filter(function (w) { return s.yes.indexOf(w.id) < 0; });
    var yes = waits.filter(function (w) { return s.yes.indexOf(w.id) >= 0; });
    var parts = [];
    if (data.length) parts.push("Waits for: " + data.map(function (w) { return w.n + ". " + w.short; }).join("; "));
    if (yes.length) parts.push("Waits for your yes on: " + yes.map(function (w) { return w.n + ". " + w.short; }).join("; ") + " (nothing is passed on)");
    return parts.join(". ");
  }
  /* The agent of a step, as a link to its own page (ORG-CATALOGUE-R047). */
  function doneBy(c, s) {
    var a = c.agents.filter(function (x) { return x.steps.some(function (st) { return st.id === s.id; }); })[0];
    return a && agentById[a.id] ? link(s.agent, "#agent/" + a.id) : h("b", { text: s.agent });
  }
  function stepCard(c, s, compact) {
    var sysName = s.engine ? "Arbora engine" : (s.system ? sys(s.system).name : "");
    var waits = s.after.map(function (id) { return c.steps.filter(function (x) { return x.id === id; })[0]; });
    return h("div", { class: "uc-step uc-k-" + s.kind, id: compact ? null : "step-" + s.id, "data-step": s.id, tabindex: compact ? null : "0" }, [
      h("div", { class: "uc-step-head" }, [
        h("span", { class: "uc-step-n", text: String(s.n) }),
        icon(s.kind),
        h("span", { class: "uc-step-kind", text: s.kind === "act" && (compact || s.free) ? "Acts" : KIND[s.kind].label })
      ]),
      h("b", { class: "uc-step-label", text: s.label }),
      sysName ? h("span", { class: "uc-chip uc-step-sys" }, [s.system ? sysIcon(s.system) : null, sysName]) : null,
      s.planned ? h("span", { class: "uc-chip uc-planned-chip", text: "Planned" }) : null,
      s.agent && !compact ? h("p", { class: "uc-by" }, ["Done by ", doneBy(c, s), s.unreleased ? " (not yet released)" : ""]) : null,
      compact ? null : (waits.length ? h("p", { class: "uc-waits", text: waitsText(s, waits) })
        : h("p", { class: "uc-waits uc-go", text: "Starts right away" })),
      s.join ? h("p", { class: "uc-join" }, [h("span", { class: "uc-swatch uc-k-join" }), " Joined on: " + s.join]) : null,
      s.approval ? h("p", { class: s.free ? "uc-waits" : "uc-lock" }, [s.free ? null : icon("lock"), " " + s.approval]) : null,
      s.stores && !compact ? h("p", { class: "uc-stores" }, [icon("store"), " " + s.stores]) : null,
      compact ? null : techBox([["Tool or capability", h("code", { text: s.tool || s.crate || s.planned_row || "" })]].concat(s.records ? [["Record kind", h("code", { text: s.records })]] : []))
    ]);
  }
  /* Many steps that run at once stand in lanes: the steps of a lane feed the same results (ORG-CATALOGUE-R049.30). */
  var LANES_FROM = 5;
  function stepOf(c, id) { return c.steps.filter(function (x) { return x.id === id; })[0]; }
  function lanesOf(c, ids) {
    var lanes = [];
    ids.forEach(function (id) {
      var feeds = c.steps.filter(function (x) { return x.after.indexOf(id) >= 0; });
      var key = feeds.map(function (x) { return x.id; }).join(" ");
      var lane = lanes.filter(function (l) { return l.key === key; })[0];
      if (!lane) lanes.push(lane = { key: key, feeds: feeds, ids: [] });
      lane.ids.push(id);
    });
    return lanes.sort(function (a, b) { return b.ids.length - a.ids.length; });
  }
  function agentsOf(steps) {
    return steps.map(function (s) { return s.agent; }).filter(function (a, i, all) { return a && all.indexOf(a) === i; });
  }
  function laneBox(c, lane) {
    var names = lane.feeds.map(function (s) { return s.short || s.label; });
    var n = agentsOf(lane.ids.map(function (id) { return stepOf(c, id); })).length;
    return h("div", { class: "uc-lane", "data-lane": lane.key, style: "--n:" + lane.ids.length }, [
      h("p", { class: "uc-lane-head", text: (n > 1 ? n + " agents side by side" : "One agent") + (names.length ? ", for " + names.join(" and ") : ": the answer") }),
      h("div", { class: "uc-lane-steps" }, lane.ids.map(function (id) { return stepCard(c, stepOf(c, id), false); }))
    ]);
  }
  function specsText(c) {
    var open = c.parts.filter(function (p) { return !p.rows.length; }).length;
    if (!c.parts.length) return "This use case uses no connector tool.";
    return open ? (c.parts.length - open) + " of " + c.parts.length + " parts are named in a requirement of the repository that owns them; the others are listed as gaps." : "Each part is named in a requirement of the repository that owns it.";
  }
  function togetherText(c) {
    var most = Math.max.apply(null, c.stages.map(function (ids) { return agentsOf(ids.map(function (id) { return stepOf(c, id); })).length; }));
    var rounds = c.stages.length === 1 ? "in one round" : "in " + c.stages.length + " rounds";
    return c.steps.length + " steps " + rounds + (most > 1 ? "; up to " + most + " different agents work at the same time. A step waits only for the results it needs." : ".");
  }
  /* The rounds of the plan when only `places` agents may work at once: a step starts when its
     inputs are there and a place is free; the step with the longest way to the answer goes first
     (ORG-CATALOGUE-R049.31). Without a limit these are the stages of the plan itself. */
  function roundsFor(c, places) {
    var way = {}, done = {}, rounds = [], left = c.steps.map(function (s) { return s.id; });
    function wayOf(id) {
      if (way[id] === undefined) way[id] = 1 + Math.max.apply(null, [0].concat(c.steps.filter(function (s) { return s.after.indexOf(id) >= 0; }).map(function (s) { return wayOf(s.id); })));
      return way[id];
    }
    while (left.length) {
      var ready = left.filter(function (id) { return stepOf(c, id).after.every(function (p) { return done[p]; }); });
      if (!ready.length) return c.stages;
      ready.sort(function (a, b) { return wayOf(b) - wayOf(a) || stepOf(c, a).n - stepOf(c, b).n; });
      var now = ready.slice(0, places);
      now.forEach(function (id) { done[id] = true; });
      left = left.filter(function (id) { return !done[id]; });
      rounds.push(now);
    }
    return rounds;
  }
  function placesChoice(c) {
    var most = Math.max.apply(null, c.stages.map(function (ids) { return ids.length; }));
    if (most <= LANES_FROM) return null;
    var given = [1, 4, 8, 16].filter(function (n) { return n < most; }).concat([most]);
    var box = h("div", { class: "uc-places", role: "group", "aria-label": "How many agents may work at the same time" }, [h("span", { text: "Agents at the same time: " })]);
    given.forEach(function (n) {
      box.appendChild(h("button", { type: "button", class: "uc-btn uc-ghost", "aria-pressed": String(n === most), text: n === most ? "as many as the plan allows (" + n + ")" : String(n), onclick: function (ev) {
        box.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b === ev.currentTarget)); });
        var view = Object.assign({}, c, { stages: n === most ? c.stages : roundsFor(c, n) });
        document.getElementById("uc-flow").replaceWith(flow(view));
        drawWires();
      } }));
    });
    return box;
  }
  function flow(c, compact) {
    var many = !compact && c.stages.some(function (ids) { return ids.length > LANES_FROM; }) || !compact && c.steps.length > 3 * LANES_FROM;
    var wrap = h("div", { class: "uc-flow" + (compact ? " uc-flow-compact" : "") + (many ? " uc-flow-rounds" : ""), id: compact ? null : "uc-flow" });
    var cols = h("ol", { class: "uc-cols" });
    c.stages.forEach(function (ids, i) {
      var col = h("li", { class: "uc-col", "data-stage": i }, [
        h("p", { class: "uc-col-head", text: i === 0 ? (ids.length > 1 ? "Start together" : "Start") : "Then, once ready" })
      ]);
      if (many) {
        col.firstChild.textContent = "Round " + (i + 1) + ": " + (ids.length === 1 ? "one step" : ids.length + " steps at the same time");
        col.appendChild(h("div", { class: "uc-lanes" }, lanesOf(c, ids).map(function (lane) { return laneBox(c, lane); })));
      } else ids.forEach(function (id) { col.appendChild(stepCard(c, stepOf(c, id), compact)); });
      cols.appendChild(col);
    });
    if (!compact) wrap.appendChild(h("p", { class: "uc-together", text: togetherText(c) }));
    var svgEl = document.createElementNS(NS, "svg");
    svgEl.setAttribute("class", "uc-wires");
    svgEl.setAttribute("aria-hidden", "true");
    wrap.appendChild(svgEl);
    wrap.appendChild(cols);
    wrap.__c = c;
    return wrap;
  }
  /* A step that waits for several inputs sits level with the middle of them. */
  function centre(wrap) {
    var c = wrap.__c;
    wrap.querySelectorAll(".uc-step").forEach(function (el) { el.style.marginTop = ""; });
    if (wrap.classList.contains("uc-flow-rounds")) return;
    var top = wrap.getBoundingClientRect().top;
    c.stages.forEach(function (ids, i) {
      if (!i) return;
      ids.forEach(function (id) {
        var s = c.steps.filter(function (x) { return x.id === id; })[0];
        if (!s.after.length) return;
        var el = wrap.querySelector('[data-step="' + id + '"]');
        var mids = s.after.map(function (p) { var r = startOf(wrap, p).getBoundingClientRect(); return r.top - top + r.height / 2; });
        var want = mids.reduce(function (a, b) { return a + b; }, 0) / mids.length;
        var r = el.getBoundingClientRect();
        var pad = want - r.height / 2 - (r.top - top);
        if (pad > 1) el.style.marginTop = Math.round(pad) + "px";
      });
    });
  }
  /* A line starts at the step, or at its lane when the step stands in one. */
  function startOf(wrap, id) {
    var el = wrap.querySelector('[data-step="' + id + '"]');
    return el.closest(".uc-lane") || el;
  }
  function drawWires() {
    document.querySelectorAll(".uc-flow").forEach(function (wrap) { drawOne(wrap); });
  }
  function drawOne(wrap) {
    var svg = wrap.querySelector("svg");
    var c = wrap.__c;
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var narrow = wrap.clientWidth < 820 && !wrap.classList.contains("uc-flow-compact") || wrap.clientWidth < 560;
    wrap.classList.toggle("uc-narrow", narrow);
    if (narrow) { svg.style.display = "none"; wrap.querySelectorAll(".uc-step").forEach(function (el) { el.style.marginTop = ""; }); return; }
    svg.style.display = "";
    centre(wrap);
    var box = wrap.getBoundingClientRect();
    svg.setAttribute("width", wrap.scrollWidth);
    svg.setAttribute("height", wrap.scrollHeight);
    var defs = document.createElementNS(NS, "defs");
    var mid = "uc-arrow-" + c.id;
    defs.innerHTML = '<marker id="' + mid + '" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L8,4 L0,8 z" fill="currentColor"/></marker>';
    svg.appendChild(defs);
    c.steps.forEach(function (s) {
      var drawn = [];
      s.after.forEach(function (p, idx) {
        var a = startOf(wrap, p), b = wrap.querySelector('[data-step="' + s.id + '"]');
        if (a.contains(b) || drawn.indexOf(a) >= 0) return;
        drawn.push(a);
        var ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
        var x1 = ra.right - box.left, y1 = ra.top - box.top + ra.height / 2;
        var x2 = rb.left - box.left, y2 = rb.top - box.top + rb.height / 2 + (idx - (s.after.length - 1) / 2) * 8;
        var dx = Math.max(24, (x2 - x1) / 2);
        var path = document.createElementNS(NS, "path");
        if (wrap.classList.contains("uc-flow-rounds")) {
          var goal = (b.closest(".uc-lane") || b).getBoundingClientRect();
          x1 = ra.left - box.left + ra.width / 2; y1 = ra.bottom - box.top;
          x2 = rb.left - box.left + rb.width / 2; y2 = goal.top - box.top;
          var dy = Math.max(16, (y2 - y1) / 2);
          path.setAttribute("d", "M" + x1 + "," + y1 + " C" + x1 + "," + (y1 + dy) + " " + x2 + "," + (y2 - dy) + " " + x2 + "," + y2);
        } else path.setAttribute("d", "M" + x1 + "," + y1 + " C" + (x1 + dx) + "," + y1 + " " + (x2 - dx) + "," + y2 + " " + x2 + "," + y2);
        path.setAttribute("class", "uc-wire" + (s.kind === "act" ? " uc-wire-act" : "") + (s.join ? " uc-wire-join" : "") + (s.yes.indexOf(p) >= 0 ? " uc-wire-yes" : ""));
        path.setAttribute("marker-end", "url(#" + mid + ")");
        path.setAttribute("data-from", p);
        path.setAttribute("data-to", s.id);
        path.style.setProperty("--stage", String(stageOf(c, s.id)));
        path.style.setProperty("--len", String(Math.ceil(Math.abs(x2 - x1) + Math.abs(y2 - y1)) * 1.4 + 20));
        svg.appendChild(path);
      });
    });
  }
  function stageOf(c, id) {
    for (var i = 0; i < c.stages.length; i++) if (c.stages[i].indexOf(id) >= 0) return i;
    return 0;
  }
  function focusStep(id) {
    var el = document.getElementById("step-" + id);
    if (!el) return;
    el.scrollIntoView({ block: "center", behavior: reduce.matches ? "auto" : "smooth" });
    el.classList.add("uc-flash");
    setTimeout(function () { el.classList.remove("uc-flash"); }, 1600);
    el.focus({ preventScroll: true });
  }
  function startMotion(c) {
    drawWires();
    if (!reduce.matches) replay(c);
  }
  function replay(c) {
    var wrap = document.getElementById("uc-flow");
    if (!wrap || reduce.matches) return;
    wrap.classList.remove("uc-play");
    void wrap.offsetWidth;
    wrap.classList.add("uc-play");
    clearTimeout(wrap.__t);
    wrap.__t = setTimeout(function () { wrap.classList.remove("uc-play"); }, 2600);
  }
  window.addEventListener("resize", function () { drawWires(); });
  if (window.ResizeObserver) new ResizeObserver(function () { drawWires(); }).observe(root);

  /* ---------- agents ---------- */
  var RULE_HEAD = { must_not: "Must not", must: "Always", rule: "Rule" };
  var promptFiles = {};
  /* Prompt texts are not part of this page: each repository's prompts load from agents/<repo>.json when one is opened. */
  function loadPrompt(a, done, fail) {
    var file = "agents/" + a.owner + ".json";
    if (!promptFiles[file]) {
      promptFiles[file] = fetch(file).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
    }
    promptFiles[file].then(function (all) {
      var d = all[a.id.split("/").slice(1).join("/")];
      if (d) done(d); else fail();
    }, function () { delete promptFiles[file]; fail(); });
  }
  function promptBlocks(d, head) {
    var rules = d.rules.map(function (r) { return h("li", null, [r.polarity === "rule" ? "" : h("b", { text: RULE_HEAD[r.polarity] + ": " }), r.text]); });
    return [
      d.goal ? h("div", null, [h(head, { class: "uc-h3", text: "Goal" }), h("p", { text: d.goal })]) : null,
      d.directive ? h("div", null, [h(head, { class: "uc-h3", text: "What it is told" }), h("p", { class: "uc-pre-text", text: d.directive })]) : null,
      d.workflow.length ? h("div", null, [h(head, { class: "uc-h3", text: "How it works" }), h("ol", null, d.workflow.map(function (w) { return h("li", { text: w }); }))]) : null,
      rules.length ? h("div", null, [h(head, { class: "uc-h3", text: "Its rules" }), h("ul", null, rules)]) : null,
      h("p", null, ["Served as written in ", link(d.source_label, d.source_url, true), "."])
    ];
  }
  function agentCard(c) {
    var a = agentById[c.id] || c;
    var body = h("div", { class: "uc-prompt", hidden: true });
    var loaded = false;
    var btn = h("button", { type: "button", class: "uc-btn uc-ghost", "aria-expanded": "false", text: "Show the prompt", onclick: function () {
      var open = body.hidden; body.hidden = !open; btn.setAttribute("aria-expanded", String(open)); btn.textContent = open ? "Hide the prompt" : "Show the prompt";
      if (open && !loaded) {
        body.appendChild(h("p", { class: "uc-dim", text: "Loading the prompt." }));
        loadPrompt(a, function (d) { loaded = true; clear(body); promptBlocks(d, "h4").forEach(function (k) { if (k) body.appendChild(k); }); },
          function () { clear(body); body.appendChild(h("p", { class: "uc-dim" }, ["The prompt could not be loaded here. ", link("Open the agent", "#agent/" + a.id)])); });
      }
    } });
    return h("article", { class: "uc-agent" }, [
      h("h3", { text: c.name }),
      h("p", { class: "uc-dim", text: c.builtin ? "Built into arbora" : "Served by the " + (sys(c.owner) || {}).name + " connector" }),
      h("p", { text: c.role_line }),
      h("p", { class: "uc-steps-of" }, ["Does "].concat(c.steps.map(function (st) {
        return h("a", { class: "uc-evchip", href: "#step-" + st.id, title: st.label,
          onclick: function (ev) { ev.preventDefault(); focusStep(st.id); }, text: "step " + st.n });
      }))),
      c.unreleased ? h("p", { class: "uc-chip uc-planned-chip", text: "Not yet released" })
        : h("div", { class: "uc-agent-foot" }, [btn]),
      agentById[c.id] ? h("p", null, [link("Open this agent", "#agent/" + a.id)]) : null,
      c.unreleased ? null : body
    ]);
  }

  /* ---------- agents directory ---------- */
  function agentMatches(a) {
    if (state.awho && a.who.indexOf(state.awho) < 0) return false;
    if (!state.aq) return true;
    var hay = (a.name + " " + a.ownerName + " " + a.role_line).toLowerCase();
    return state.aq.toLowerCase().split(/\s+/).filter(Boolean).every(function (p) { return hay.indexOf(p) >= 0; });
  }
  function agentsIndex() {
    document.title = "Agents - Use cases";
    clear(root);
    root.appendChild(h("nav", { class: "uc-crumb", "aria-label": "Breadcrumb" }, [link("\u2190 All use cases", "#")]));
    root.appendChild(h("header", { class: "uc-dhead" }, [
      h("h1", { text: "Agents" }),
      h("p", { class: "uc-lede", text: "Every agent that ships, read from the prompts the connectors and arbora serve. Each one is a written prompt: its purpose, what it is told, what needs a person's approval, and the use cases it takes part in." })
    ]));
    var list = h("div", { class: "uc-agent-groups" });
    var count = h("p", { class: "uc-sub", role: "status" });
    function paint() {
      clear(list);
      var groups = {}, order = [], total = 0;
      agents.filter(agentMatches).forEach(function (a) {
        var key = a.builtin ? "Built into arbora" : a.ownerName;
        if (!groups[key]) { groups[key] = []; order.push(key); }
        groups[key].push(a); total++;
      });
      count.textContent = total + (total === 1 ? " agent" : " agents") + (state.awho || state.aq ? " match" : "");
      if (!order.length) list.appendChild(h("p", { class: "uc-empty", text: "No agent matches. Clear the search or choose Anyone." }));
      order.forEach(function (key) {
        list.appendChild(h("details", { class: "uc-agent-group", open: state.aq || state.awho || groups[key][0].builtin ? true : null }, [
          h("summary", { text: key + " (" + groups[key].length + ")" }),
          h("ul", { class: "uc-agent-list" }, groups[key].map(function (a) {
            return h("li", null, [
              h("a", { href: "#agent/" + a.id, text: a.name }), " ",
              a.usecases.length ? h("span", { class: "uc-chip", text: a.usecases.length + (a.usecases.length === 1 ? " use case" : " use cases") }) : null,
              h("span", { class: "uc-dim", text: " " + a.role_line })
            ]);
          }))
        ]));
      });
    }
    var who = chips(D.who, "awho", "Anyone", paint);
    who.__vals = [""].concat(D.who.map(function (x) { return x.id; }));
    root.appendChild(h("section", { class: "uc-filters", "aria-label": "Find an agent" }, [
      h("input", { type: "search", class: "uc-search", placeholder: "Search agents by name, connector or purpose", "aria-label": "Search agents", value: state.aq,
        oninput: function (e) { state.aq = e.target.value; paint(); } }),
      h("div", { class: "uc-frow" }, [h("span", { class: "uc-flabel", text: "I am" }), who]),
      h("p", { class: "uc-dim", text: "An agent is filed under the people who ask the use cases it takes part in; agents no use case uses yet appear under Anyone." })
    ]));
    root.appendChild(count);
    root.appendChild(list);
    paint();
  }
  function agentPage(a) {
    document.title = a.name + " - Agents";
    clear(root);
    root.appendChild(h("nav", { class: "uc-crumb", "aria-label": "Breadcrumb" }, [link("\u2190 All agents", "#agents")]));
    root.appendChild(h("header", { class: "uc-dhead" }, [
      h("div", { class: "uc-dhead-badges" }, [badge(a.avail, false), h("span", { class: "uc-tag", text: a.builtin ? "Built into arbora" : "Served by the " + a.ownerName + " connector" })]),
      h("h1", { text: a.name }),
      h("p", { class: "uc-lede", text: a.role_line })
    ]));
    var change = h("div", null, [h("p", { class: "uc-sub", text: "Loading." })]);
    var told = h("div", null, [h("p", { class: "uc-sub", text: "Loading." })]);
    root.appendChild(section("What it may change", "may-change", [change]));
    root.appendChild(section("What it is told", "prompt", [told]));
    root.appendChild(section("Use cases it takes part in", "uses", a.usecases.length
      ? [h("ul", { class: "uc-agent-list" }, a.usecases.map(function (u) {
          return h("li", null, [h("a", { href: "#" + u.id, text: u.title }), " ", h("span", { class: "uc-dim", text: "step " + u.steps.join(", ") })]);
        }))]
      : [h("p", { class: "uc-sub", text: "No use case on this page uses this agent yet." })]));
    loadPrompt(a, function (d) {
      clear(change); clear(told);
      change.appendChild(d.approval.length
        ? h("p", { class: "uc-sub", text: "Its prompt names these tools or actions as needing a person's approval first (" + d.approval.length + "):" })
        : h("p", { class: "uc-sub", text: "Its prompt lists no tool that needs approval." }));
      if (d.approval.length) change.appendChild(h("details", { class: "uc-tech" }, [
        h("summary", { text: "Technical detail: the tool names" }),
        h("p", null, d.approval.map(function (t) { return h("code", { text: t }); }).reduce(function (acc, e) { acc.push(e, " "); return acc; }, []))
      ]));
      promptBlocks(d, "h3").forEach(function (k) { if (k) told.appendChild(k); });
    }, function () {
      clear(change); clear(told);
      told.appendChild(h("p", { class: "uc-sub", text: "The prompt text could not be loaded. Serve this folder over http, or read the source file in the repository." }));
    });
  }

  window.addEventListener("hashchange", route);
  route();
})();

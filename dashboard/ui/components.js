/* Component builders. Each returns an HTML string, matching how app.js renders views.
   docs/design/DESIGN.md maps every builder to the reference component it replaces. */
(function (global) {
  "use strict";

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function attrs(obj) {
    return Object.keys(obj || {}).filter(function (k) { return obj[k] != null && obj[k] !== false; })
      .map(function (k) { return obj[k] === true ? " " + k : " " + k + '="' + esc(obj[k]) + '"'; }).join("");
  }

  // Line icons on a 24 px grid, drawn for this project.
  var ICONS = {
    grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="2.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="2.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="2.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="2.5"/>',
    folder: '<path d="M3.5 7.5a3 3 0 0 1 3-3h3l2 2.5h6a3 3 0 0 1 3 3v7.5a3 3 0 0 1-3 3h-11a3 3 0 0 1-3-3z"/>',
    pencil: '<path d="M11 4.5H7a3 3 0 0 0-3 3v9.5a3 3 0 0 0 3 3h9.5a3 3 0 0 0 3-3v-4"/><path d="M17.5 3.5l3 3-8 8-3.5.5.5-3.5z"/>',
    target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/>',
    book: '<path d="M5 4.5h10a3 3 0 0 1 3 3v12H8a3 3 0 0 1-3-3z"/><path d="M5 16.5a3 3 0 0 1 3-3h10"/>',
    chart: '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16v-4"/><path d="M12 16V8"/><path d="M16 16v-6"/>',
    help: '<path d="M4.5 15v-3a7.5 7.5 0 0 1 15 0v3"/><rect x="3.5" y="14" width="4" height="6" rx="1.5"/><rect x="16.5" y="14" width="4" height="6" rx="1.5"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M12 3.5l1.6 2.2 2.7-.5.7 2.6 2.5 1.2-1 2.5 1 2.5-2.5 1.2-.7 2.6-2.7-.5L12 20.5l-1.6-2.2-2.7.5-.7-2.6L4.5 15l1-2.5-1-2.5L7 8.8l.7-2.6 2.7.5z"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4 4"/>',
    bell: '<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
    bookmark: '<path d="M6.5 3.5h11v17l-5.5-4-5.5 4z"/>',
    arrow: '<path d="M5 12h14"/><path d="M13 6l6 6-6 6"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    lock: '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>'
  };

  function icon(name, label) {
    var a11y = label ? ' role="img" aria-label="' + esc(label) + '"' : ' aria-hidden="true"';
    return '<svg class="icon" viewBox="0 0 24 24"' + a11y + ">" + (ICONS[name] || "") + "</svg>";
  }

  // items: [{href, icon, label, current, utility}]
  function rail(items) {
    var main = items.filter(function (i) { return !i.utility; });
    var util = items.filter(function (i) { return i.utility; });
    function link(i) {
      return '<a href="' + esc(i.href) + '"' + (i.current ? ' aria-current="page"' : "") +
        (i.utility ? ' class="rail-utility"' : "") + ' title="' + esc(i.label) + '">' +
        icon(i.icon) + '<span class="sr-only">' + esc(i.label) + "</span></a>";
    }
    return '<nav class="rail" aria-label="Main">' +
      '<div class="rail-group">' + main.map(link).join("") + "</div>" +
      (util.length ? '<div class="rail-group">' + util.map(link).join("") + "</div>" : "") +
      '<div class="rail-spacer"></div></nav>';
  }

  function searchField(opts) {
    opts = opts || {};
    return '<form class="search" role="search" data-action="search">' +
      '<label class="sr-only" for="q">Search</label>' +
      '<input id="q" name="q" type="search" placeholder="' + esc(opts.placeholder || "Search") + '" value="' + esc(opts.value || "") + '">' +
      '<button type="submit">' + icon("search") + '<span class="sr-only">Search</span></button></form>';
  }

  function iconButton(name, label, opts) {
    opts = opts || {};
    return '<button type="button" class="icon-btn"' + attrs(opts.attrs) + ' aria-label="' + esc(label) +
      (opts.count ? ", " + esc(opts.count) + " new" : "") + '">' + icon(name) +
      (opts.count ? '<span class="dot" aria-hidden="true"></span>' : "") + "</button>";
  }

  function userChip(name, detail) {
    var initials = String(name || "?").split(/\s+/).map(function (w) { return w.charAt(0); }).join("").slice(0, 2).toUpperCase();
    return '<div class="user"><span class="avatar" aria-hidden="true">' + esc(initials) + "</span>" +
      "<div><strong>" + esc(name) + "</strong><small>" + esc(detail || "") + "</small></div></div>";
  }

  function topBar(opts) {
    opts = opts || {};
    return '<header class="topbar"><p class="wordmark"><small>Welcome to</small>' +
      "<span><em>Zero to hero</em> FDE</span></p>" +
      '<div class="topbar-end">' + searchField(opts.search) +
      iconButton("bell", "Alerts", { count: opts.alerts, attrs: { "data-action": "alerts" } }) +
      userChip(opts.user || "Learner", opts.userDetail) + "</div></header>";
  }

  // chips: [{label, value, pressed}]
  function chipGroup(chips, label) {
    return '<div class="chips" role="group" aria-label="' + esc(label || "Filter") + '">' +
      chips.map(function (c) {
        return '<button type="button" class="chip" data-filter="' + esc(c.value) + '" aria-pressed="' + (c.pressed ? "true" : "false") + '">' + esc(c.label) + "</button>";
      }).join("") + "</div>";
  }

  function sectionHeader(title, end, level) {
    var h = "h" + (level || 1);
    return '<div class="section-head"><' + h + ">" + esc(title) + "</" + h + ">" + (end || "") + "</div>";
  }

  // variant: ink, yellow, purple, blue, success, warning, danger.
  function tag(text, variant) {
    return '<span class="tag' + (variant ? " tag--" + variant : "") + '">' + esc(text) + "</span>";
  }

  // variant: primary, dark, ghost. Pass href for a link.
  function button(text, opts) {
    opts = opts || {};
    var cls = "btn btn--" + (opts.variant || "primary") + (opts.block ? " btn--block" : "");
    var inner = esc(text) + (opts.icon ? icon(opts.icon) : "");
    if (opts.href) return '<a class="' + cls + '" href="' + esc(opts.href) + '"' + attrs(opts.attrs) + ">" + inner + "</a>";
    return '<button type="button" class="' + cls + '"' + attrs(opts.attrs) + ">" + inner + "</button>";
  }

  function bookmark(id, pressed, label) {
    return '<button type="button" class="bookmark" data-bookmark="' + esc(id) + '" aria-pressed="' + (pressed ? "true" : "false") +
      '" aria-label="Bookmark ' + esc(label || id) + '">' + icon("bookmark") + "</button>";
  }

  function progressBar(label, value, max, unit) {
    var p = max ? Math.round((100 * value) / max) : 0;
    return '<div><div class="progress-head"><span>' + esc(label) + "</span><span>" + esc(value) + "/" + esc(max) + " " + esc(unit || "") + "</span></div>" +
      '<div class="progress" role="progressbar" aria-label="' + esc(label) + '" aria-valuemin="0" aria-valuemax="' + esc(max) +
      '" aria-valuenow="' + esc(value) + '"><span style="width:' + p + '%"></span></div></div>';
  }

  // items: [{label, state: done|active|todo, title}]; shows up to `limit`, then a counter.
  function dotStack(items, limit, label) {
    limit = limit || 4;
    var shown = items.slice(0, limit), rest = items.length - shown.length;
    return '<ul class="dots" aria-label="' + esc(label || "Days") + '">' +
      shown.map(function (i) {
        var stateText = i.state === "done" ? "done" : i.state === "active" ? "in progress" : "not started";
        return '<li class="is-' + esc(i.state || "todo") + '" title="' + esc((i.title || i.label) + ": " + stateText) + '">' +
          '<span aria-hidden="true">' + esc(i.label) + '</span><span class="sr-only">' + esc((i.title || i.label) + ", " + stateText) + "</span></li>";
      }).join("") +
      (rest > 0 ? '<li class="is-more"><span aria-hidden="true">+' + rest + '</span><span class="sr-only">and ' + rest + " more</span></li>" : "") +
      "</ul>";
  }

  // w: {week, theme, title, summary, done, total, dots, href, bookmarked}
  function weekCard(w) {
    return '<article class="week-card" data-week="' + esc(w.week) + '" aria-labelledby="wk' + esc(w.week) + '">' +
      "<header>" + tag(w.theme, w.week === 1 ? "ink" : w.week === 2 ? "yellow" : "purple") +
      bookmark("week-" + w.week, w.bookmarked, "week " + w.week) + "</header>" +
      '<div><h3 id="wk' + esc(w.week) + '">' + esc(w.title) + "</h3>" + (w.summary ? "<p>" + esc(w.summary) + "</p>" : "") + "</div>" +
      '<div class="spacer"></div>' + progressBar("Progress", w.done, w.total, "days") +
      "<footer>" + dotStack(w.dots || [], 3, "Week " + w.week + " days") +
      button(w.done >= w.total ? "Review" : "Continue", { href: w.href }) + "</footer></article>";
  }

  // rows: [{href, title, subtitle, middle, end}]
  function lessonTable(rows, headers) {
    headers = headers || ["Day", "Type", "Time"];
    return '<table class="lessons"><thead><tr>' + headers.map(function (h) { return '<th scope="col">' + esc(h) + "</th>"; }).join("") +
      "</tr></thead><tbody>" + rows.map(function (r) {
        return '<tr><td><a href="' + esc(r.href) + '">' + esc(r.title) + "</a><small>" + esc(r.subtitle || "") + "</small></td>" +
          "<td>" + (r.middle || "") + "</td><td>" + esc(r.end || "") + "</td></tr>";
      }).join("") + "</tbody></table>";
  }

  function panel(title, body, action) {
    return '<section class="panel"><div class="panel-head"><h2>' + esc(title) + "</h2>" + (action || "") + "</div>" + body + "</section>";
  }

  // f: {eyebrow, tag, title, note, tags, dots, cta, href}
  function featureCard(f) {
    return '<section class="feature" aria-label="' + esc(f.eyebrow) + '"><p class="eyebrow">' + esc(f.eyebrow) + "</p>" +
      "<div>" + (f.tag ? tag(f.tag, "yellow") : "") + "</div><h3>" + esc(f.title) + "</h3>" +
      (f.note ? "<small>" + esc(f.note) + "</small>" : "") +
      (f.tags ? '<div class="feature-tags">' + f.tags.map(function (x) { return tag(x); }).join("") + "</div>" : "") +
      (f.dots ? dotStack(f.dots, 3, f.note) : "") +
      '<div class="spacer"></div>' + button(f.cta, { href: f.href, block: true }) + "</section>";
  }

  // items: [{id, label, done, selected}]. Pair with tabpanel ids "panel-<id>".
  function tabs(items, label) {
    return '<div class="tabs" role="tablist" aria-label="' + esc(label || "Sections") + '">' +
      items.map(function (t) {
        return '<button type="button" role="tab" id="tab-' + esc(t.id) + '" aria-controls="panel-' + esc(t.id) +
          '" aria-selected="' + (t.selected ? "true" : "false") + '" tabindex="' + (t.selected ? "0" : "-1") + '">' + esc(t.label) +
          (t.done ? '<span class="check" aria-hidden="true">✓</span><span class="sr-only">, complete</span>' : "") + "</button>";
      }).join("") + "</div>";
  }

  function statTile(value, label) {
    return '<div class="stat"><b>' + esc(value) + "</b><span>" + esc(label) + "</span></div>";
  }

  function checkRow(id, title, detail, meta, checked) {
    return '<li class="check-row"><input type="checkbox" id="' + esc(id) + '"' + (checked ? " checked" : "") + ">" +
      '<label for="' + esc(id) + '">' + esc(title) + (detail ? "<small>" + esc(detail) + "</small>" : "") + "</label>" +
      (meta ? '<span class="meta">' + esc(meta) + "</span>" : "") + "</li>";
  }

  function emptyState(title, body) {
    return '<div class="empty"><strong>' + esc(title) + "</strong>" + esc(body || "") + "</div>";
  }

  // Arrow-key support for any tablist, per the WAI-ARIA tabs pattern.
  function bindTabs(root, onSelect) {
    var list = root.querySelector('[role="tablist"]');
    if (!list) return;
    var tabsEls = Array.prototype.slice.call(list.querySelectorAll('[role="tab"]'));
    function select(el) {
      tabsEls.forEach(function (t) {
        var on = t === el;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.tabIndex = on ? 0 : -1;
        var p = root.querySelector("#" + t.getAttribute("aria-controls"));
        if (p) p.hidden = !on;
      });
      el.focus();
      if (onSelect) onSelect(el.id.replace(/^tab-/, ""));
    }
    list.addEventListener("click", function (e) {
      var t = e.target.closest('[role="tab"]');
      if (t) select(t);
    });
    list.addEventListener("keydown", function (e) {
      var i = tabsEls.indexOf(document.activeElement);
      if (i < 0) return;
      var next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabsEls.length - 1 }[e.key];
      if (next == null) return;
      e.preventDefault();
      select(tabsEls[(next + tabsEls.length) % tabsEls.length]);
    });
  }

  global.UI = {
    esc: esc, icon: icon, rail: rail, searchField: searchField, iconButton: iconButton, userChip: userChip,
    topBar: topBar, chipGroup: chipGroup, sectionHeader: sectionHeader, tag: tag, button: button,
    bookmark: bookmark, progressBar: progressBar, dotStack: dotStack, weekCard: weekCard,
    lessonTable: lessonTable, panel: panel, featureCard: featureCard, tabs: tabs, statTile: statTile,
    checkRow: checkRow, emptyState: emptyState, bindTabs: bindTabs
  };
})(window);

/* Ranking Bicipasieros — progressive enhancements.
   The server renders the full page; this adds theme switching, sharing,
   pull-to-refresh, and metric/search changes. Athlete data only ever reaches the
   page through textContent, src and style.width, never as HTML. */
(function () {
  "use strict";

  var root = document.documentElement;
  var script = document.currentScript;
  var shareText = (script && script.getAttribute("data-share-text")) || document.title;
  var darkQuery = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

  // Theme: the device setting by default; a manual choice is remembered.
  var themeButtons = document.querySelectorAll("[data-theme-toggle]");

  function effectiveTheme() {
    var chosen = root.getAttribute("data-theme");
    if (chosen === "light" || chosen === "dark") return chosen;
    return darkQuery && darkQuery.matches ? "dark" : "light";
  }

  function labelThemeButtons() {
    var target = effectiveTheme() === "dark" ? "claro" : "oscuro";
    themeButtons.forEach(function (button) {
      button.setAttribute("aria-label", "Cambiar a tema " + target);
    });
  }

  themeButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      var next = effectiveTheme() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try {
        localStorage.setItem("bp-theme", next);
      } catch (e) {
        // Storage unavailable: the choice lasts for this page only.
      }
      labelThemeButtons();
    });
  });
  if (darkQuery && darkQuery.addEventListener) {
    darkQuery.addEventListener("change", labelThemeButtons);
  }
  labelThemeButtons();

  // Share: the native share sheet when available, else the WhatsApp link.
  document.querySelectorAll("[data-share]").forEach(function (link) {
    link.addEventListener("click", function (event) {
      if (!navigator.share) return;
      event.preventDefault();
      navigator.share({ title: document.title, text: shareText, url: location.href })
        .catch(function () {});
    });
  });

  // Pull-to-refresh on phones.
  if (window.PullToRefresh && window.matchMedia && window.matchMedia("(max-width: 767px)").matches) {
    window.PullToRefresh.init({
      mainElement: "body",
      instructionsPullToRefresh: "Desliza para actualizar",
      instructionsReleaseToRefresh: "Suelta para actualizar",
      instructionsRefreshing: "Actualizando...",
      onRefresh: function () { window.location.reload(); }
    });
  }

  // Monthly winners: category switch. Both categories are in the markup; the
  // switch only chooses which one is visible.
  var monthly = document.querySelector("[data-monthly]");
  if (monthly) {
    var categoryButtons = monthly.querySelectorAll("[data-category-button]");
    var categoryStatus = monthly.querySelector("[data-category-status]");
    var categoryNames = { distance: "distancia", elevation: "altimetría" };
    var showCategory = function (category, announce) {
      monthly.setAttribute("data-category-view", category);
      categoryButtons.forEach(function (button) {
        button.setAttribute("aria-pressed", String(button.getAttribute("data-category-button") === category));
      });
      if (announce && categoryStatus) {
        categoryStatus.textContent = "Mostrando ganadores por " + categoryNames[category];
      }
    };
    if (categoryButtons.length) {
      categoryButtons.forEach(function (button) {
        button.addEventListener("click", function () {
          showCategory(button.getAttribute("data-category-button"), true);
        });
      });
      showCategory("distance", false);
      monthly.querySelectorAll("[data-requires-js]").forEach(function (element) {
        element.hidden = false;
      });
    }
  }

  // Ranking: metric switch and search.
  var board = document.querySelector("[data-board]");
  var dataElement = board && board.querySelector("[data-ranking]");
  if (!dataElement) return;

  var athletes = JSON.parse(dataElement.textContent);
  var podiumList = board.querySelector("[data-podium]");
  var rowsList = board.querySelector("[data-rows]");
  var rankingSection = board.querySelector("[data-ranking-section]");
  var podiumTemplate = board.querySelector("[data-podium-template]");
  var rowTemplate = board.querySelector("[data-row-template]");
  var noResults = board.querySelector("[data-no-results]");
  var status = board.querySelector("[data-results-status]");
  var searchInput = board.querySelector("[data-search]");
  var metricButtons = board.querySelectorAll("[data-metric-button]");
  var places = { 1: "1.er lugar", 2: "2.º lugar", 3: "3.er lugar" };
  var state = { metric: "distance", query: "" };

  function fold(text) {
    return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  }

  function formatNumber(value, decimals) {
    // Same convention as the server's `number` filter: 5,234.6
    return Number(value).toLocaleString("en-US", {
      minimumFractionDigits: decimals, maximumFractionDigits: decimals
    });
  }

  athletes.forEach(function (athlete) { athlete.searchKey = fold(athlete.name); });

  // Totals as the page shows them (0.1 km, 1 m): the tie rule compares these.
  function shown(athlete, metric) {
    var text = metric === "distance" ? formatNumber(athlete.distance, 1) : formatNumber(athlete.elevation, 0);
    return Number(text.replace(/,/g, ""));
  }

  function compareIds(a, b) {
    // Last-resort tie-breaker, as in the Function: numeric IDs first, missing last.
    if (a == null || b == null) return (a == null) - (b == null);
    var aNumeric = /^\d+$/.test(a), bNumeric = /^\d+$/.test(b);
    if (aNumeric && bNumeric) return Number(a) - Number(b);
    if (aNumeric !== bNumeric) return aNumeric ? -1 : 1;
    return a < b ? -1 : a > b ? 1 : 0;
  }

  function ranked(metric) {
    var list;
    if (metric === "distance") {
      // The Function publishes the distance order and positions (spec 005).
      list = athletes.map(function (athlete) { return { athlete: athlete, rank: athlete.rank }; });
    } else {
      // Elevation, then distance, then name, then ID; equal totals share a position.
      var other = "distance";
      var sorted = athletes.slice().sort(function (a, b) {
        return shown(b, metric) - shown(a, metric) || shown(b, other) - shown(a, other) ||
          (a.searchKey < b.searchKey ? -1 : a.searchKey > b.searchKey ? 1 : 0) ||
          compareIds(a.athlete_id, b.athlete_id);
      });
      list = [];
      sorted.forEach(function (athlete, index) {
        var previous = list[index - 1];
        var tied = previous && shown(athlete, metric) === shown(previous.athlete, metric) &&
          shown(athlete, other) === shown(previous.athlete, other);
        list.push({ athlete: athlete, rank: tied ? previous.rank : index + 1 });
      });
    }
    var leader = Math.max.apply(null, [0].concat(athletes.map(function (a) { return a[metric]; })));
    return list.map(function (entry) {
      var share = leader > 0 ? entry.athlete[metric] / leader * 100 : 0;
      entry.pct = Math.max(3, Math.round(share));
      return entry;
    });
  }

  function setText(node, field, text) {
    var element = node.querySelector('[data-field="' + field + '"]');
    if (element) element.textContent = text;
  }

  function fill(node, entry) {
    var a = entry.athlete;
    var isDistance = state.metric === "distance";
    var avatar = node.querySelector('[data-field="avatar"]');
    avatar.className = avatar.className.replace(/avatar--tone-\d+/, "avatar--tone-" + a.tone);
    setText(node, "initials", a.initials);
    // Strava photo or, without one, the initials underneath (spec 007).
    var photo = node.querySelector('[data-field="photo"]');
    if (a.strava_photo_url) {
      if (!photo) {
        photo = document.createElement("img");
        photo.alt = "";
        photo.loading = "lazy";
        photo.referrerPolicy = "no-referrer";
        photo.setAttribute("data-field", "photo");
        photo.addEventListener("error", function () { this.remove(); });
        avatar.appendChild(photo);
      }
      photo.src = a.strava_photo_url;
    } else if (photo) {
      photo.remove();
    }
    setText(node, "rank", String(entry.rank));
    setText(node, "name", a.name);
    setText(node, "value", isDistance ? formatNumber(a.distance, 1) : formatNumber(a.elevation, 0));
    setText(node, "unit", isDistance ? "km" : "m");
    setText(node, "sub", a.activities + " rodadas · " +
      (isDistance ? formatNumber(a.elevation, 0) + " m" : formatNumber(a.distance, 1) + " km"));
    setText(node, "activities", String(a.activities));
    setText(node, "distance", formatNumber(a.distance, 1));
    setText(node, "elevation", formatNumber(a.elevation, 0));
    var bar = node.querySelector('[data-field="bar"]');
    if (bar) bar.style.width = entry.pct + "%";
    return node;
  }

  function podiumItem(entry, index) {
    // Slot (list position) sets the layout; rank sets medal and place label.
    var node = podiumTemplate.content.firstElementChild.cloneNode(true);
    node.className = "podium__item podium__slot--" + (index + 1) + " podium__item--rank-" + entry.rank;
    setText(node, "place", places[entry.rank] || "");
    setText(node, "step", String(entry.rank));
    return fill(node, entry);
  }

  function rowItem(entry) {
    return fill(rowTemplate.content.firstElementChild.cloneNode(true), entry);
  }

  function render() {
    var list = ranked(state.metric);
    var query = fold(state.query.trim());
    var rows = query
      ? list.filter(function (entry) { return entry.athlete.searchKey.indexOf(query) !== -1; })
      : list.slice(3);

    podiumList.hidden = Boolean(query);
    podiumList.replaceChildren.apply(podiumList, query ? [] : list.slice(0, 3).map(podiumItem));
    rowsList.replaceChildren.apply(rowsList, rows.map(rowItem));
    rankingSection.hidden = !query && rows.length === 0;
    noResults.hidden = !(query && rows.length === 0);
    status.textContent = !query ? "" :
      rows.length === 1 ? "1 atleta encontrado" : rows.length + " atletas encontrados";

    board.setAttribute("data-metric", state.metric);
    metricButtons.forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.getAttribute("data-metric-button") === state.metric));
    });
  }

  metricButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      state.metric = button.getAttribute("data-metric-button");
      render();
    });
  });
  searchInput.addEventListener("input", function () {
    state.query = searchInput.value;
    render();
  });

  board.querySelectorAll("[data-requires-js]").forEach(function (element) {
    element.hidden = false;
  });
})();

/* Replay only saved predictions. Numeric results come from the same calculator as the evaluation. */
(() => {
  "use strict";
  const data = window.PLANET;
  if (!data?.pairs?.length) return;

  const get = id => document.getElementById(id);
  const names = { base: "Base", legacy: "Earlier", tuned: "LoRA", repeat: "Repeat", rule: "Rule" };
  const selections = new Map();
  const features = ["stellar fit", "orbital period", "transit depth", "radial velocity"];
  const scenarios = {
    conflict: "Competing fits",
    withdrawal: "Withdrawn fit",
    scope: "Target identity",
    revision: "Revised fit",
    limit: "Upper limit",
    replace_id: "Replacement by ID",
    replace_source: "Replacement by source",
    tie: "Equal standing",
    clearance: "Review decision",
    assignment: "Source assignment",
  };
  const percent = value => (value * 100).toFixed(2) + "%";
  const number = value => Number(value.toPrecision(3)).toString();
  const element = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  };
  const query = new URLSearchParams(location.search);
  const requested = data.pairs.findIndex(pair => pair.rows[0].pair === query.get("pair"));
  let index = Math.max(0, requested);
  let side = requested >= 0 && query.get("record") === "B" ? 1 : 0;
  let model = data.scores.tuned ? "tuned" : data.scores.base ? "base" : "rule";
  if (["base", "legacy", "rule", "tuned", "repeat"].includes(query.get("model")) && data.scores[query.get("model")]) {
    model = query.get("model");
  }
  const all = data.pairs.map((_, i) => i);
  let visible = all;
  if (data.study && ["reverse", "average"].includes(query.get("order"))) get("order").value = query.get("order");

  function renderScores() {
    if (data.scores.tuned) {
      get("before").textContent = "Base " + percent(data.scores.base.pair);
      get("after").textContent = "LoRA " + percent(data.scores.tuned.pair);
    } else {
      get("headline").textContent = "Development preview · No trained adapter yet";
      get("cohort").textContent = "02  /  Development observations";
      get("footnote").textContent = "Development preview. Switch records to see how a change of status affects the estimates. No trained adapter is included.";
    }
    document.querySelectorAll("[data-model]").forEach(button => {
      const key = button.dataset.model;
      if (key === "manual" ? !data.pairs[0].options : !data.scores[key]) button.remove();
    });
    get("result-copy").textContent = "The table covers " + data.total_pairs.toLocaleString("en") +
      " pairs. A record counts as correct when all four choices match the reference. " +
      "A pair requires two correct records. The flag score counts records where both claim checks match the reference.";
    get("conditions").textContent = data.summary || "";
    get("rule").textContent = data.rule ||
      "The rule matches the target name and rejects negative status phrases from training and development. " +
      "It keeps a measurement only if one candidate remains in its group.";
    get("compute").textContent = data.platform || "";
    if (data.scores.tuned && data.transfer) {
      const {base,tuned} = data.scores;
      get("recovery").textContent = "Among " + tuned.unknown + " quantities that lacked sufficient evidence, GPT-OSS still gave " +
        base.unsupported + " estimates. The adapter gave " + tuned.unsupported + ". Of the " + tuned.informative +
        " measurable quantities, the models recovered " + base.recovered + " and " + tuned.recovered + " respectively.";
      get("field").hidden = false;
      if (data.study) {
        const n = data.transfer.pairs;
        const solved = key => Math.round(n * data.transfer.scores[key].pair);
        const field = data.transfer.scores;
        get("field-result").textContent = "A separate Codex session wrote " + n +
          " field pairs outside the survey generator. The base solved " + solved("base") +
          ", the earlier adapter " + solved("legacy") + " and the selected LoRA " + solved("tuned") + ". " +
          "Among " + field.tuned.unknown + " quantities without support, the earlier adapter returned " +
          field.legacy.unsupported + " estimate and LoRA returned " + field.tuned.unsupported + ".";
      } else if (data.transfer.by_scenario.replacement) {
        const score = data.transfer.by_scenario.replacement.tuned.pair;
        get("field-result").textContent = "On field cases about replacing an observation, the adapter scored " + percent(score) + ".";
      }
      if (!data.study && data.pairs.some(pair => pair.rows[0].pair === "field-Nacre-614")) {
        const link = element("a", "Try Nacre-614");
        link.href = "?pair=field-Nacre-614#replay";
        get("field-result").append(" ", link, ". The last note tells you which stellar fit to discard.");
      }
    }
    for (const [key, title] of Object.entries(names)) {
      if (!data.scores[key]) continue;
      const row = element("tr", undefined, key);
      const label = element("th", title);
      label.scope = "row";
      row.append(label);
      for (const metric of ["pair", "exact", "flags"]) {
        const value = data.scores[key][metric];
        const n = data.total_pairs * (metric === "pair" ? 1 : 2);
        row.append(element("td", data.study ? Math.round(value * n) + "/" + n : percent(value)));
      }
      get("score-table").append(row);
    }
  }

  // Mark the changed span, keeping identical leading and trailing words in place.
  function noteText(text, other) {
    const node = element("span", text, "note");
    if (text === other) return node;
    const words = text.split(/(\s+)/);
    const previous = other.split(/(\s+)/);
    let start = 0;
    let end = 0;
    while (start < words.length && words[start] === previous[start]) start++;
    while (end < Math.min(words.length, previous.length) - start && words.at(-1 - end) === previous.at(-1 - end)) end++;
    const stop = words.length - end;
    const change = words.slice(start, stop).join("") || "…";
    node.replaceChildren(words.slice(0, start).join(""), element("mark", change), words.slice(stop).join(""));
    return node;
  }

  function renderEvidence(row, other, ids) {
    const log = get("notes");
    log.replaceChildren();
    for (const note of row.notes) {
      const item = element("li");
      const compared = other.notes.find(entry => entry.id === note.id);
      const letter = element("span", note.id, ids.includes(note.id) ? "letter chosen" : "letter");
      if (ids.includes(note.id)) letter.append(element("span", " selected", "sr"));
      item.append(letter, noteText(note.text, compared?.text || ""));
      log.append(item);
    }
    get("evidence").replaceChildren();
    for (const [title, letters] of [[names[model] || "You", ids], ["Reference", row.answer]]) {
      const tr = element("tr");
      const label = element("th", title);
      label.scope = "row";
      tr.append(label);
      letters.forEach((letter, i) => {
        const cell = element("td", letter);
        if (letters === ids && letter !== row.answer[i]) {
          cell.className = "bad";
          cell.append(element("span", " differs from reference", "sr"));
        }
        if (row.answer[i] !== other.answer[i] && letters === row.answer) cell.className = "active";
        tr.append(cell);
      });
      get("evidence").append(tr);
    }
  }

  // Each line spans one standard deviation on either side of its central value.
  function whiskers(estimate, claim) {
    const lower = Math.min(estimate.value - estimate.sigma, claim[0] - claim[1]);
    const upper = Math.max(estimate.value + estimate.sigma, claim[0] + claim[1]);
    const position = value => upper === lower ? 180 : 10 + 340 * (value - lower) / (upper - lower);
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("class", "plot");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("viewBox", "0 0 360 52");
    svg.setAttribute("preserveAspectRatio", "none");
    const path = (d, stroke, weight) => {
      const part = document.createElementNS(ns, "path");
      part.setAttribute("d", d);
      part.setAttribute("stroke", stroke);
      part.setAttribute("stroke-width", weight);
      part.setAttribute("fill", "none");
      part.setAttribute("vector-effect", "non-scaling-stroke");
      svg.append(part);
    };
    for (let x = 10; x <= 350; x += 17) path("M" + x + " 4v44", "var(--border)", .7);
    path("M0 14H360M0 38H360", "var(--border)", 1);
    const range = (value, error, y, color) => {
      const a = position(value - error);
      const b = position(value + error);
      const center = position(value);
      path(`M${a} ${y}H${b}M${a} ${y - 4}v8M${b} ${y - 4}v8`, color, 1.6);
      path(`M${center} ${y - 5}v10`, color, 5);
    };
    range(estimate.value, estimate.sigma, 14, "var(--mint)");
    range(claim[0], claim[1], 38, "var(--gold)");
    return svg;
  }

  function renderEstimate(row, prediction, name) {
    const mass = name === "mass";
    const unit = mass ? "Earth masses" : "Earth radii";
    const needed = mass ? [0, 1, 3] : [0, 2];
    const {value, sigma, flag} = prediction.result[name];
    const claim = row.claims[name];
    const card = element("div", undefined, "output");
    const heading = element("div", undefined, "reading");
    const status = {unknown: "Cannot check", inconsistent: "Inconsistent", consistent: "Consistent"};
    const color = {unknown: "neutral", inconsistent: "bad", consistent: "good"};
    heading.append(element("span", name, "property"), element("span", status[flag], "flag " + color[flag]));
    card.append(heading);
    const metric = element("div", undefined, "reading");
    if (value === null) {
      const missing = needed.filter(i => prediction.ids[i] === "-").map(i => features[i]);
      const requirements = new Intl.ListFormat("en").format(missing);
      card.append(element("p", "No estimate. Missing evidence for " + requirements + ".", "gap"));
      card.append(element("p", "Reported " + number(claim[0]) + " ± " + number(claim[1]) + " " + unit, "reference"));
    } else {
      const estimate = element("strong", number(value));
      estimate.append(element("small", " ± " + number(sigma) + " " + unit));
      metric.append(estimate);
      const discrepancy = Math.abs(value - claim[0]) / Math.hypot(sigma, claim[1]);
      const distance = Number.isFinite(discrepancy) ? discrepancy.toFixed(2) + "σ" : "undefined";
      const sources = needed.map(i => prediction.ids[i]).join(" + ");
      const comparison = element("div", undefined, "reading");
      comparison.append(element("span", "Reported " + number(claim[0]) + " ± " + number(claim[1]), "reference"),
        element("span", "Difference " + distance, "small"));
      card.append(metric, element("div", "Calculated from " + sources, "calculated"),
        whiskers(prediction.result[name], claim), comparison);
    }
    const reference = row.truth.result[name];
    if (needed.some(i => prediction.ids[i] !== row.answer[i])) {
      const expected = reference.value === null ? "no estimate" :
        number(reference.value) + " ± " + number(reference.sigma) + " " + unit + " (" + reference.flag + ")";
      card.append(element("p", "The reference gives " + expected + ".", "gap bad"));
    }
    return card;
  }

  function calculation(ids, options) {
    const [h, p, d, k] = ids;
    return {ids, result: {radius: options.radius[h+d], mass: options.mass[h+p+k]}};
  }

  function manual(row, options) {
    if (!selections.has(row.id)) selections.set(row.id, ["-", "-", "-", "-"]);
    const ids = selections.get(row.id);
    const slots = get("slots");
    slots.replaceChildren();
    ["host", "period", "depth", "rv"].forEach((kind, i) => {
      const label = element("label", ["Star", "Period", "Depth", "RV"][i]);
      const select = element("select");
      select.add(new Option("—", "-"));
      for (const note of row.notes.filter(n => n.kind === kind)) select.add(new Option(note.id, note.id));
      select.value = ids[i];
      select.onchange = () => {
        ids[i] = select.value;
        render();
        slots.querySelectorAll("select")[i].focus({preventScroll:true});
      };
      label.append(select);
      slots.append(label);
    });
    return calculation(ids, options);
  }

  function readOrder(pair) {
    return data.study && !pair.field ? get("order").value : "filed";
  }

  function selected(row, order, modelKey) {
    return order === "filed" ? row[modelKey].ids : row[order][modelKey];
  }

  function render() {
    const pair = data.pairs[index];
    const order = readOrder(pair);
    const repeat = document.querySelector('[data-model="repeat"]');
    if (repeat) {
      repeat.hidden = pair.field || order === "average";
      if (repeat.hidden && model === "repeat") model = "tuned";
    }
    const original = pair.rows[side];
    const row = order === "reverse" ? {...original, notes:[...original.notes].reverse()} : original;
    const other = pair.rows[1 - side];
    get("pick").hidden = model !== "manual";
    const prediction = model === "manual" ? manual(row, pair.options) :
      order === "filed" ? row[model] : calculation(selected(row, order, model), pair.options);
    const changed = features.filter((_, i) => row.answer[i] !== other.answer[i]);
    const matched = row.answer.filter((id, i) => prediction.ids[i] === id).length;
    const verdict = matched + " of 4 choices correct";
    get("cases").value = index;
    get("case-number").textContent = "Pair " + (index + 1) + " of " + data.pairs.length;
    get("target").textContent = row.target;
    get("source").textContent = pair.field ? "01  /  Individually written cases" : "01  /  Synthetic survey";
    get("field").textContent = pair.field ? "Survey" : "Field cases";
    if (data.study) {
      get("subset-count").textContent = (visible.indexOf(index) + 1) + " of " + visible.length + " shown";
      get("view").hidden = pair.field;
      get("case-link").hidden = model === "manual";
      get("case-link").href = "?" + new URLSearchParams({
        pair:row.pair, record:side ? "B" : "A", model, order
      }).toString() + "#replay";
      if (!pair.field) {
        const automatic = model !== "manual" && model !== "rule";
        const varied = automatic && row.reverse[model].join("") !== row[model].ids.join("");
        get("order-shift").textContent = !automatic ? "Order changes the display only." :
          order === "average" ? "The model averages scores from both orders." :
          varied ? "Order changes this prediction." : "The choices hold under reversal.";
        get("order-shift").className = varied && order !== "average" ? "warning" : "";
      }
      const slot = row.answer.findIndex((key, i) => key !== other.answer[i]);
      const affects = key => {
        const a = row.truth.result[key], b = other.truth.result[key];
        return a.value !== b.value || a.sigma !== b.sigma || a.flag !== b.flag;
      };
      const mass = affects("mass"), radius = affects("radius");
      const influence = mass && radius ? "Mass and radius change" :
        mass ? "Only mass changes" : radius ? "Only radius changes" : "Estimates unchanged";
      const label = features[slot];
      get("dependency").hidden = false;
      get("dependency").replaceChildren(
        element("span", label[0].toUpperCase() + label.slice(1) + " · " +
          pair.rows[0].answer[slot] + " → " + pair.rows[1].answer[slot]),
        element("span", influence)
      );
    }
    get("verdict").textContent = verdict;
    get("verdict").className = matched === 4 ? "good" : "bad";
    get("announcement").textContent = row.target + ", record " + (side ? "B" : "A") + ", " + (names[model] || "Your pick") + ". " + verdict;
    document.querySelectorAll("[data-side]").forEach(button =>
      button.setAttribute("aria-pressed", Number(button.dataset.side) === side));
    document.querySelectorAll("[data-model]").forEach(button =>
      button.setAttribute("aria-pressed", button.dataset.model === model));
    renderEvidence(row, other, prediction.ids);
    get("outputs").replaceChildren(renderEstimate(row, prediction, "radius"), renderEstimate(row, prediction, "mass"));
    const shift = changed.length ? "The reference changes for " + new Intl.ListFormat("en").format(changed) + ". " : "";
    const plotted = Object.values(prediction.result).some(estimate => estimate.value !== null);
    get("explanation").textContent = shift + (plotted
      ? "Bars show ±1σ on a shared scale within each plot. The difference uses both uncertainties."
      : "Both estimates require a stellar fit. Radius also requires depth, and mass requires period and radial velocity.");
  }

  function renderCases() {
    get("cases").replaceChildren();
    for (const i of visible) {
      const pair = data.pairs[i];
      const name = scenarios[pair.scenario] || pair.scenario.replaceAll("_", " ");
      get("cases").add(new Option((i + 1) + " · " + (pair.field ? "Field / " : "") + name + " · " + pair.rows[0].target, i));
    }
  }
  const choose = next => {
    index = next;
    side = 0;
    render();
  };
  const step = delta => choose(visible[(visible.indexOf(index) + delta + visible.length) % visible.length]);
  get("prev").onclick = () => step(-1);
  get("next").onclick = () => step(1);
  get("field").onclick = () => {
    const target = data.pairs[index].field ? 0 : data.pairs.findIndex(p => p.field);
    visible = all;
    get("subset").value = "all";
    renderCases();
    choose(target);
  };
  get("order").onchange = render;
  get("cases").onchange = e => choose(Number(e.target.value));
  get("use-adapter").hidden = !data.scores.tuned;
  get("use-adapter").onclick = () => {
    const row = data.pairs[index].rows[side];
    selections.set(row.id, [...selected(row, readOrder(data.pairs[index]), "tuned")]);
    render();
  };
  get("clear-picks").onclick = () => {
    selections.delete(data.pairs[index].rows[side].id);
    render();
  };
  for (const button of document.querySelectorAll("[data-side]")) {
    button.onclick = () => { side = Number(button.dataset.side); render(); };
  }
  for (const button of document.querySelectorAll("[data-model]")) {
    button.onclick = () => { model = button.dataset.model; render(); };
  }
  renderScores();
  renderCases();
  if (data.study) {
    window.renderStudy({data, names, scenarios, element, get, all, filter:indices => {
      if (!indices.length) return;
      visible = indices;
      renderCases();
      choose(visible[0]);
    }});
  }
  render();
  get("missing").hidden = true;
  for (const id of ["headline", "replay", "results"]) get(id).hidden = false;
})();

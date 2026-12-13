"use strict";

(() => {
  const element = id => document.getElementById(id);
  const set = (id, value) => { element(id).textContent = value; };
  const study = JSON.parse(element("observations-data").textContent);
  const choicesText = element("output-data").textContent;
  const replies = choicesText.trim().split("\n").map(line => JSON.parse(line));
  const { cases, report } = study;
  const kinds = ["Host", "Period", "Depth", "Velocity"];
  const cohorts = {
    authored: ["Independent notes", "Four Codex authors wrote 16 pairs each. Every edit affects a different group, with two candidates per group."],
    same: ["Ruling beside a contender", "These synthetic cases use new wording. The deciding sentence sits on a note in the group that changes."],
    distant: ["Ruling in another group", "These are the same 128 synthetic pairs with the sentence moved. Use the button in the inspector to switch placements."],
    survey: ["Original survey task", "These new examples use the original held-out survey generator. They check what happens when the new fits return to a familiar task."]
  };
  const signed = n => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n * 100).toFixed(1);
  const interval = c => c.bootstrap_95.map(signed).join(" to ");
  const point = report.authored.contrasts.distant_minus_same;
  const radius = Math.max(10, Math.ceil(Math.max(...point.bootstrap_95.map(Math.abs)) * 10) * 10 + 5);
  const offset = n => 50 + n * 5000 / radius;
  element("range").style.left = offset(point.bootstrap_95[0]) + "%";
  element("range").style.width = (offset(point.bootstrap_95[1]) - offset(point.bootstrap_95[0])) + "%";
  element("point").style.left = offset(point.mean_rate_difference) + "%";
  set("low", "−" + radius);
  set("high", "+" + radius);
  set("checksum", "SHA-256 · " + report.prediction_sha256);
  if (typeof URL.createObjectURL === "function") {
    const file = new Blob([choicesText], { type: "application/x-ndjson" });
    element("download").href = URL.createObjectURL(file);
  }
  const interaction = report.interaction.distant_minus_same;
  set("interaction", "When the rule moves to another group at test time, the training difference changes by " +
    signed(interaction.mean_rate_difference) + " percentage points across the two seeds. The paired 95% interval runs from " +
    interval(interaction) + " points. We keep both placements together in every resample.");

  const group = () => element("group").value;
  const seed = () => element("seed").value;
  const view = () => Number(element("reversed").checked);
  const same = () => "same_" + seed();
  const distant = () => "distant_" + seed();
  const methods = () => [
    ["Other group", distant()], ["Same group", same()],
    ["Varied", seed() === "8219" ? "tuned" : "repeat"],
    ["Earlier D", "legacy"], ["Base", "base"], ["Keyword", "rule"], ["Abstain", "abstain"]
  ];
  const tint = id => id === distant() || id === same();

  function row(body, name, key) {
    const tr = element(body).insertRow();
    const label = document.createElement("th");
    label.scope = "row";
    label.textContent = name;
    tr.append(label);
    if (tint(key)) tr.dataset.fit = key;
    if (key === "truth") tr.className = "reference";
    return tr;
  }

  function showScores() {
    const grid = report[group()];
    const scores = grid.scores;
    showPartition();
    set("caption", "Original order · seed " + seed());
    set("cohort", cohorts[group()][0]);
    set("description", cohorts[group()][1]);
    element("scores").replaceChildren();
    for (const [label, key] of methods()) {
      const current = scores[key];
      const tr = row("scores", label, key);
      for (const count of [current.correct_pairs, grid.robustness[key].stable_pairs, current.recovered, current.unsupported]) {
        tr.insertCell().textContent = count;
      }
    }
    const a = scores[same()];
    const b = scores[distant()];
    set("denominators", grid.pairs + " pairs · " + a.available + " supported estimates · " + a.missing + " missing");
    set("contrast", "Seed " + seed() + " · " + b.correct_pairs + " versus " + a.correct_pairs + " pairs solved");
    const c = grid.contrasts.distant_minus_same;
    const d = grid.contrasts.distant_minus_varied;
    set("both-seeds", "Across both seeds, other group minus same group is " +
      signed(c.mean_rate_difference) + " percentage points. The 95% interval runs from " + interval(c) + " points.");
    set("versus", "Other group minus Varied is " + signed(d.mean_rate_difference) +
      " points across both seeds. The 95% interval runs from " + interval(d) + " points.");
  }

  let selected = [];
  let side = 0;
  const active = () => selected[element("pick").selectedIndex];

  function decision(log, key, order) {
    if (key === "abstain") return "- - - -";
    if (key === "truth" || key === "rule") return log[key];
    return replies[log.idx][key][order];
  }

  function showPartition() {
    const subset = cases.filter(item => item.group === group());
    set("partition-name", subset.length + " pairs · seed " + seed() + " · original order");
    element("partition").replaceChildren();
    for (const [label, key] of methods()) {
      let disputed = 0, background = 0, all = 0, ignored = 0;
      for (const item of subset) {
        const picks = item.sides.map(s => decision(s, key, 0).split(" "));
        const ok = item.sides.map((s, i) => s.truth.split(" ").map((g, j) => picks[i][j] === g));
        const focus = item.focus;
        const first = ok.every(matches => matches[focus]);
        const rest = ok.every(matches => matches.every((hit, j) => j === focus || hit));
        disputed += Number(first);
        background += Number(rest);
        all += Number(first && rest);
        ignored += Number(picks[0][focus] === picks[1][focus]);
      }
      const tr = row("partition", label, key);
      for (const count of [disputed, background, all, ignored]) tr.insertCell().textContent = count;
    }
  }

  function showSubset() {
    element("breakdown").hidden = group() !== "authored";
    if (group() !== "authored") return;
    const count = key => selected.filter(item => item.sides.every(s => decision(s, key, 0) === s.truth)).length;
    set("subset", selected.length + " pairs · seed " + seed() + " · original order. Other group solved " +
      count(distant()) + ", same group solved " + count(same()) + ".");
  }

  function list(keep) {
    const author = element("author").value;
    const event = element("event").value;
    selected = cases.filter(item => group() === "authored"
      ? item.group === "authored" && (author === "all" || author === item.source) && (event === "all" || event === item.event)
      : item.group === group());
    const pick = element("pick");
    pick.replaceChildren(...selected.map(item => new Option(item.target, item.id)));
    if (selected.some(item => item.id === keep)) pick.value = keep;
    showSubset();
    inspect();
  }

  function format(td, value, truth) {
    if (value) {
      const number = x => Math.abs(x) < 0.1 ? x.toPrecision(3) : x.toFixed(2);
      td.textContent = number(value[0]);
      const sigma = document.createElement("small");
      sigma.textContent = "± " + number(value[1]);
      td.append(sigma);
    } else {
      td.textContent = "—";
    }
    if (JSON.stringify(value) !== JSON.stringify(truth)) {
      td.className = "wrong";
      const error = document.createElement("small");
      error.textContent = !truth ? "Unsupported" : !value ? "Withheld" : "Mismatch";
      td.append(error);
    }
  }

  function inspect() {
    const item = active();
    const current = item.sides[side];
    const other = item.sides[1 - side];
    const letter = side ? "B" : "A";
    const version = side ? "A" : "B";
    const order = view();
    const movable = group() === "same" || group() === "distant";
    element("move").hidden = !movable;
    set("move", group() === "same" ? "Move to other group" : "Move to same group");
    set("version", "View version " + version);
    set("target", item.target + " · " + letter);
    const status = cohorts[group()][0] + " · " + (order ? "reversed" : "original") + " order";
    set("status", status);
    const slot = item.focus;
    const event = item.event.replaceAll("_", " ");
    set("focus", kinds[slot] + " · " + event);
    const previous = other.truth.split(" ")[slot];
    const now = current.truth.split(" ")[slot];
    const qualified = x => x === "-" ? "no unique record" : "record " + x;
    set("fact", current.fact || "The reference for " + kinds[slot].toLowerCase() + " in version " + letter + " is " + qualified(now) + ".");
    set("edit", "Reference in version " + version + " · " + qualified(previous) + ". " +
      "Switching versions changes one decision and leaves the measurements unchanged.");
    set("ids", "Record IDs · seed " + seed() + " · " + (order ? "reversed" : "original"));

    const notes = [...item.notes];
    if (order) notes.reverse();
    const rendered = [];
    const elements = [];
    for (const [id, kind, a, b] of notes) {
      const li = document.createElement("li");
      if (kind === slot) li.classList.add("candidate");
      if (b) li.classList.add("edited");
      const label = document.createElement("strong");
      label.textContent = id + " · " + kinds[kind] + (b ? " · edited" : "");
      const text = side && b ? b : a;
      li.append(label, document.createTextNode(text));
      elements.push(li);
      rendered.push(id + ". " + text);
    }
    element("observations").replaceChildren(...elements);
    const menu = study.labels.map((label, k) =>
      label + ": " + notes.filter(n => n[1] === k).map(n => n[0]).concat("-").join(" / "));
    set("prompt", study.instruction.replace("{target}", item.target) + "\n\n" + rendered.join("\n") + "\n\n" + menu.join("\n"));
    element("choices").replaceChildren();
    element("quantities").replaceChildren();
    const reference = current.truth.split(" ");
    for (const [label, key] of [["Reference", "truth"], ...methods()]) {
      const picked = decision(current, key, order);
      const tr = row("choices", label, key);
      picked.split(" ").forEach((value, i) => {
        const td = tr.insertCell();
        td.textContent = value;
        if (value !== reference[i]) {
          td.className = "wrong";
          td.textContent += " ×";
        }
      });
      const numbers = row("quantities", label, key);
      current.values[picked].forEach((v, i) => format(numbers.insertCell(), v, current.values[current.truth][i]));
    }
  }

  element("group").onchange = () => { side = 0; showScores(); list(); };
  element("seed").onchange = () => { showScores(); showSubset(); inspect(); };
  element("author").onchange = element("event").onchange = () => { side = 0; list(); };
  element("pick").onchange = () => { side = 0; inspect(); };
  element("next").onclick = () => {
    element("pick").selectedIndex = (element("pick").selectedIndex + 1) % selected.length;
    side = 0;
    inspect();
  };
  element("version").onclick = () => { side = 1 - side; inspect(); };
  element("reversed").onchange = inspect;
  element("move").onclick = () => {
    const key = active().id;
    element("group").value = group() === "same" ? "distant" : "same";
    showScores();
    list(key);
  };
  showScores();
  list();
})();

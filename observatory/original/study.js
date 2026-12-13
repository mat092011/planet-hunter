/* Build the study tables and replay filters from measured counts. */
"use strict";
window.renderStudy = function ({data, names, scenarios, element, get, all, filter}) {
  const study = data.study;
  const survey = study.survey;
  const methods = ["base", "legacy", "tuned"];
  const successes = (block, method) => Math.round(block.scores[method].pair * block.pairs);
  const title = text => text[0].toUpperCase() + text.slice(1);
  const n = value => value.toLocaleString("en");
  const frac = (correct, count) => n(correct) + "/" + n(count);
  const percent = value => (value * 100).toLocaleString("en", {maximumSignificantDigits:3}) + "%";
  const tableRow = (id, label, values, active = false) => {
    const row = element("tr", undefined, active ? "tuned" : "");
    const heading = element("th", label);
    heading.scope = "row";
    row.append(heading);
    values.forEach(value => row.append(element("td", value)));
    get(id).append(row);
  };

  const correct = (pair, method) => pair.rows.every(row => row.answer.join("") === row[method].ids.join(""));
  const filtered = predicate => all.filter(i => predicate(data.pairs[i]));
  const surveyOnly = predicate => filtered(pair => !pair.field && predicate(pair));
  const groups = new Map();
  const group = (name, label, indices) => {
    groups.set(name, indices);
    const option = new Option(label + " · " + indices.length, name);
    option.disabled = !indices.length;
    get("subset").add(option);
  };
  group("all", "All pairs", all);
  group("survey", "Survey", filtered(pair => !pair.field));
  group("field", "Field cases", filtered(pair => pair.field));
  group("gain", "Improved over earlier", surveyOnly(pair => !correct(pair, "legacy") && correct(pair, "tuned")));
  group("replaced", "Corrected replacements", surveyOnly(pair => pair.scenario.startsWith("replace_") &&
    !correct(pair, "legacy") && correct(pair, "tuned")));
  group("lost", "Regressions vs earlier", surveyOnly(pair => correct(pair, "legacy") && !correct(pair, "tuned")));
  group("miss", "LoRA mistakes", surveyOnly(pair => !correct(pair, "tuned")));
  const missing = (row,key) => row.truth.result[key].value === null;
  const estimated = (row,key) => row.tuned.result[key].value !== null;
  const measures = ["mass","radius"];
  const withoutSupport = row => measures.some(k => missing(row,k) && estimated(row,k));
  const withheld = row => measures.some(k => !missing(row,k) && !estimated(row,k));
  group("unsupported", "Unsupported estimates", surveyOnly(pair => pair.rows.some(withoutSupport)));
  group("withheld", "Missed estimates", surveyOnly(pair => pair.rows.some(withheld)));
  group("changed", "Order changes LoRA", surveyOnly(pair =>
    pair.rows.some(row => row.reverse.tuned.join("") !== row.tuned.ids.join(""))));
  for (const key of [...study.direct, ...study.linked]) {
    group(key, scenarios[key], surveyOnly(pair => pair.scenario === key));
  }
  get("subset").onchange = e => filter(groups.get(e.target.value));
  get("browse").hidden = false;

  function linkToExample(label, key, relevant, holder = "example-links") {
    const indices = groups.get(key);
    if (!indices.length) return;
    const pair = data.pairs[indices[0]];
    const row = pair.rows.find(relevant) || pair.rows[0];
    const link = element("a", label);
    link.href = "?" + new URLSearchParams({pair:row.pair,record:row === pair.rows[0] ? "A" : "B"}).toString() + "#replay";
    if (holder === "example-links") {
      if (get(holder).children.length) get(holder).append(" · ");
      get(holder).append(link);
    } else {
      get(holder).append(" ",link,".");
    }
  }
  linkToExample("A corrected replacement", "replaced", row => row.legacy.ids.join("") !== row.answer.join(""));
  linkToExample("A regression", "lost", row => row.tuned.ids.join("") !== row.answer.join(""));
  linkToExample("An order change", "changed", row => row.reverse.tuned.join("") !== row.tuned.ids.join(""));
  for (const name of methods) {
    const values = measures.map(key => survey.science[name][key]);
    tableRow("unsupported-table",names[name],values.map(v=>frac(v.unsupported,v.missing)),name==="tuned");
    tableRow("recovered-table",names[name],values.map(v=>frac(v.recovered,v.available)),name==="tuned");
  }
  const total = field => measures.reduce((sum,key) => sum + survey.science.tuned[key][field],0);
  get("flag-summary").textContent = "LoRA missed " + total("missed_alarms") + " of " + total("inconsistent") +
    " inconsistent claims and raised " + total("false_alarms") + " false alarms.";
  get("miss-summary").textContent = "LoRA withheld " + total("missed") +
    " available estimates. Of the available estimates it returned, " + total("wrong") + " were incorrect.";
  linkToExample("Inspect an unsupported estimate","unsupported",withoutSupport,"flag-summary");
  linkToExample("Inspect an unnecessary abstention","withheld",withheld,"miss-summary");
  const contrast = survey.vs_legacy;
  get("training-repeat").textContent = "The repeat uses training seed 14557 on the same records as seed 8219. " +
    "Replay it on the survey in either single order. " +
    "Against the earlier adapter the selected LoRA gained " + contrast.wins + " pairs and lost " + contrast.losses +
    ". The remaining " + contrast.ties + " were ties.";
  const direct = survey.direct, linked = survey.linked;
  get("linked-summary").textContent =
    "When the decision appeared beside the measurement, the earlier adapter solved " +
    frac(successes(direct,"legacy"),direct.pairs) + " pairs and LoRA solved " +
    frac(successes(direct,"tuned"),direct.pairs) + ". With the ruling in another note, the scores were " +
    frac(successes(linked,"legacy"),linked.pairs) + " and " + frac(successes(linked,"tuned"),linked.pairs) + ".";
  for (const category of ["direct", "linked"]) {
    const column = element("div");
    column.append(element("h4", category === "direct" ? "Decision in the same note" : "Decision in another note"));
    for (const key of study[category]) {
      const row = element("button", undefined, "bars");
      row.type = "button";
      row.append(element("span", scenarios[key]));
      const tracks = element("span", undefined, "tracks");
      tracks.setAttribute("aria-hidden", "true");
      const counts = element("span", undefined, "counts");
      for (const method of ["legacy", "tuned"]) {
        const rate = survey.by_scenario[key][method].pair;
        const line = element("span", undefined, method);
        line.style.width = (100 * rate) + "%";
        tracks.append(line);
        const size = groups.get(key).length;
        counts.append(element("span", frac(Math.round(rate * size), size), method));
      }
      row.setAttribute("aria-label", "Replay " + scenarios[key] + ". Earlier " + counts.firstChild.textContent +
        ", LoRA " + counts.lastChild.textContent);
      row.append(tracks, counts);
      row.onclick = () => {
        get("subset").value = key;
        filter(groups.get(key));
        get("replay").scrollIntoView();
        get("cases").focus({preventScroll:true});
      };
      column.append(row);
    }
    get("breakdown").append(column);
  }

  get("order-copy").textContent = "Reversing the notes also reverses each list of candidates. LoRA changed its " +
    "selection on " + survey.robustness.tuned.changed_rows + " of " + (2 * survey.pairs) +
    " records. A stable pair is correct in both orders.";
  for (const name of methods) {
    const score = survey.robustness[name];
    const combined = Math.round(study.average[name].pair * survey.pairs);
    tableRow("order-table", names[name], [score.correct_pairs, score.reversed_pairs, score.stable_pairs, combined], name === "tuned");
  }
  get("average-copy").textContent = "Counts are out of " + survey.pairs +
    " pairs. Average combines the two orders’ token scores at each choice, using twice the inputs. " +
    "For LoRA that gave " + study.average.tuned.unsupported + " unsupported estimates, compared with " +
    survey.scores.tuned.unsupported + " in one pass. The main result uses a single pass.";
  get("general-copy").textContent = "We removed the output restriction for the first 40 pairs in each draw. " +
    "We also checked unrelated short tasks and science questions. Invalid answers count as errors.";
  const checks = study.general;
  for (const [key,label] of [["free_pairs","Survey pairs"],["synthetic","Short tasks"],["arc","ARC science"]]) {
    tableRow("control-table", label, methods.map(m => frac(checks[m][key].correct,checks[m][key].items)));
  }
  tableRow("control-table", "ARC + echo", methods.map(m => frac(study.echo[m].correct,study.echo[m].items)));
  get("echo-copy").textContent = "The exploratory ARC + echo row also accepts an exact copy of the full option line. " +
    "The main ARC score requires the option label alone, with an optional period.";
  get("control-copy").textContent = "On ARC-Challenge validation LoRA gained " + checks.tuned.arc.wins +
    " and lost " + checks.tuned.arc.losses + " answers relative to the base. " +
    "The base gave " + checks.base.arc.invalid + " invalid replies and LoRA gave " + checks.tuned.arc.invalid +
    ". Both used the same final-answer template and a 32-token cap. The short tasks used 16 tokens.";

  const archive = study.numerical, delta = archive.median_absolute_fractional_difference;
  get("numerical").textContent = "We gave the calculator the published inputs for all " + archive.planets +
    " qualifying planets around " + archive.distinct_hosts + " hosts. The median absolute difference relative to the published value was " +
    percent(delta.radius) + " for radius and " + percent(delta.mass) + " for mass. No model selected these inputs.";
  const maximum = archive.max_absolute_fractional_difference;
  get("largest").textContent = "The largest differences reached " + percent(maximum.radius) + " for radius and " +
    percent(maximum.mass) + " for mass.";
  ["Below 1%", "1% to <5%", "5% to <20%", "20% or more"].forEach((label,i) => {
    tableRow("difference-table", label, [study.bins.mass[i],study.bins.radius[i]]);
  });
  get("archive-copy").textContent = "We hid the system names and added fictional review decisions to those same values. " +
    "In each pair one version holds back a single measurement. The base solved " +
    frac(Math.round(study.catalogue.base.pair * archive.planets),archive.planets) + " pairs, the earlier adapter " +
    frac(Math.round(study.catalogue.legacy.pair * archive.planets),archive.planets) + " and LoRA " +
    frac(Math.round(study.catalogue.tuned.pair * archive.planets),archive.planets) + ". LoRA gave " +
    study.catalogue.tuned.unsupported + " estimates for " + study.catalogue.tuned.unknown + " quantities without support.";
  const dev = study.development;
  get("selection-copy").textContent = "We selected " + title(dev.winner) + " on " + dev.pairs +
    " development pairs by counting pairs solved in both orders. We then locked the adapter before generating the test sets.";
  for (const key of dev.models) {
    const row = dev.results[key];
    tableRow("development-table",title(key),[n(dev.counts[key]),row.correct_pairs,row.stable_pairs],key === dev.winner);
  }
  get("source-table").href = study.code.replace("/tree/", "/blob/") + "/results/sources.json";
  get("archive-detail").href = study.code.replace("/tree/", "/blob/") + "/ARCHIVE.md";
  get("recipe-copy").textContent = "Halo trained rank-16 adapters on the query, key, value and output projections for one epoch. " +
    "The peak learning rate was 0.00004. Each update used 16 records. Retrain on the same inputs with the command below.";
  get("arc-citation").hidden = false;
  get("study-panels").hidden = false;
};

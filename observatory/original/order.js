"use strict";

(() => {
  const byId = id => document.getElementById(id);
  const { groups, logs } = JSON.parse(byId("order-data").textContent);
  const model = () => byId("model").value;
  const group = () => byId("group").value;
  const current = () => groups[group()];
  const one = () => current().scores[model() + "_single"];
  const both = () => current().scores[model() + "_agreement"];
  const fmt = n => Number(n.toFixed(2)).toString();
  const total = (key, first, second, n) => {
    const number = document.createElement("strong");
    number.textContent = second;
    const outOf = document.createElement("span");
    outOf.textContent = " of " + n;
    byId(key).replaceChildren(first + " → ", number, outOf);
  };
  function row(id, name, cells, classes = []) {
    const tr = document.createElement("tr");
    const th = document.createElement("th");
    th.scope = "row";
    th.textContent = name;
    tr.append(th);
    cells.forEach((value, i) => {
      const td = document.createElement("td");
      td.textContent = value;
      if (classes[i]) td.classList.add(classes[i]);
      tr.append(td);
    });
    byId(id).append(tr);
  }

  function totals() {
    const x = one(), y = both();
    const avoided = x.unsupported - y.unsupported;
    const lost = x.recovered - y.recovered;
    total("unsupported", x.unsupported, y.unsupported, x.missing);
    total("recovered", x.recovered, y.recovered, x.available);
    byId("avoid").textContent = "Requiring agreement prevents " + avoided +
      (avoided === 1 ? " unsupported answer." : " unsupported answers.");
    byId("lost").textContent = "The same check withholds " + lost +
      (lost === 1 ? " correct answer." : " correct answers.");
    const interval = current().tradeoff;
    let text = "Original order → agreement. Each log can supply a mass and a radius.";
    if (model() === "tuned" && interval) {
      const [a, b] = interval.bootstrap_95.net;
      text += " At equal cost, the paired 95% interval for errors avoided is " + a + " to " + b +
        ". Negative values mean additional errors.";
    }
    byId("interval").textContent = text;
    byId("denominators").textContent = "Out of " + current().pairs + " pairs, " +
      x.missing + " unsupported and " + x.available + " supported quantities. ";
    let tail = "The two methods return the same number of unsupported estimates.";
    if (avoided > 0) {
      tail = "The two approaches break even at about " + fmt(lost / avoided) +
        " per unsupported estimate. Higher costs favor agreement.";
    } else if (lost > 0) {
      tail += " Agreement loses correct answers at every cost.";
    }
    byId("threshold").textContent = tail;
    costs();
  }

  function costs() {
    const weight = Number(byId("weight").value);
    const charge = result => weight * result.unsupported + result.available - result.recovered;
    byId("factor").textContent = fmt(weight) + "×";
    byId("weight").setAttribute("aria-valuetext", fmt(weight) + " points per unsupported estimate");
    const rows = [
      ["Original", one()], ["Agreement", both()],
      ["Reversed", current().scores[model() + "_reverse"]],
      ["Average", current().scores[model() + "_average"]],
      ["Keyword rule", current().scores.rule], ["Withhold all", current().scores.abstain]
    ];
    byId("scores").replaceChildren();
    rows.forEach(([name, s]) => row("scores", name, [s.correct_pairs, s.unsupported, s.recovered, fmt(charge(s))]));
    const delta = charge(one()) - charge(both());
    byId("change").textContent = delta === 0 ? "Original and agreement have equal cost." :
      "Agreement costs " + fmt(Math.abs(delta)) + (Math.abs(delta) === 1 ? " point " : " points ") +
      (delta > 0 ? "less" : "more") + " than reading once.";
  }

  function matches(record) {
    const p = record.models[model()];
    return record.reference.some((ref, i) => {
      const ordinary = p.values[i], checked = p.checked[i];
      switch (byId("filter").value) {
        case "prevented": return !ref && ordinary && !checked;
        case "lost": return ref && ordinary && !checked && ref[0] === ordinary[0] && ref[1] === ordinary[1];
        case "persists": return !ref && checked;
        default: return true;
      }
    });
  }

  let reversed = false;
  function list(keep) {
    const previous = byId("case").value;
    const select = byId("case");
    select.replaceChildren();
    logs.forEach((r, i) => {
      const eligible = group() === "authored" ? r.group !== "control" : r.group === group();
      if (eligible && matches(r)) select.add(new Option(r.target + " · " + r.side, i));
    });
    select.disabled = !select.length;
    byId("twin").disabled = !select.length;
    byId("inspect").hidden = !select.length;
    if (!select.length) {
      byId("status").textContent = "No matching logs. Choose another effect or model.";
      return;
    }
    if (keep && Array.from(select.options).some(o => o.value === previous)) select.value = previous;
    display();
  }
  const estimate = measurement => measurement === null ? "—" :
    measurement[0].toFixed(2) + " ± " + measurement[1].toFixed(2);

  function display() {
    const select = byId("case");
    const r = logs[Number(select.value)];
    const p = r.models[model()];
    const count = p.one.filter((id, i) => id !== p.reverse[i]).length;
    byId("target").textContent = r.target + " · " + r.side;
    byId("status").textContent = select.length + (select.length === 1 ? " matching log" : " matching logs") +
      " · " + (count ? "The orders differ in " + count + (count === 1 ? " slot." : " slots.") :
      "Both orders agree on all four slots.");
    byId("choices").replaceChildren();
    for (const [label, ids] of [["Original", p.one], ["Reversed", p.reverse], ["Agreement", p.both]]) {
      row("choices", label, ids, ids.map((id, i) => id === r.answer[i] ? "matched" : "disagreed"));
    }
    row("choices", "Reference", r.answer);
    byId("estimates").replaceChildren();
    row("estimates", "Original", p.values.map(estimate));
    row("estimates", "Agreement", p.checked.map(estimate));
    row("estimates", "Reference", r.reference.map(estimate));
    byId("notes").replaceChildren();
    const notes = reversed ? r.notes.slice().reverse() : r.notes;
    for (const [id, text] of notes) {
      const li = document.createElement("li"), key = document.createElement("strong");
      if (r.changed.includes(id)) {
        li.className = "edited";
        li.setAttribute("aria-label", "Edited note " + id + ". " + text);
      }
      key.textContent = id;
      li.append(key, document.createTextNode(text));
      byId("notes").append(li);
    }
    byId("reverse").textContent = reversed ? "Original order" : "Reverse notes";
  }
  byId("reverse").addEventListener("click", () => { reversed = !reversed; display(); });
  byId("twin").addEventListener("click", () => {
    const peer = Number(byId("case").value) ^ 1;
    byId("filter").value = "all";
    list(false);
    byId("case").value = String(peer);
    display();
  });
  byId("case").addEventListener("change", display);
  byId("filter").addEventListener("change", () => list(true));
  for (const key of ["model", "group"]) {
    byId(key).addEventListener("change", () => {
      totals();
      byId("filter").value = "all";
      list(true);
    });
  }
  byId("weight").addEventListener("input", costs);
  byId("reset").addEventListener("click", () => { byId("weight").value = "1"; costs(); });
  byId("ten").addEventListener("click", () => { byId("weight").value = "10"; costs(); });
  totals();
  list(false);
})();

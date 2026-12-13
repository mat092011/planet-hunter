(() => {
"use strict";
window.auditView=(root,D,{int,fix,escape,sub,btns,activate,save,download,table})=>{
  const data=D.audit,rows=data.rows,all=Object.values(data.surveys);
  const study=data.surveys.more,counts=study.counts;
  const featured=new Set(D.cases.map(d=>String(d.id)));
  const total=all.reduce((a,x)=>a+x.ranked,0);
  const usable=all.reduce((a,x)=>a+Object.values(x.counts)[0].all.available,0);
  const approaches=[
    ["forecast","Forecast","mint"],["forecast_base","Base GPT-OSS","muted"],
    ["forecast_trees","Trees","blue"],["snr","Signal strength","amber"],
    ["filter","Filter","soft"],["joint","Combined GPT-OSS","mint"],["joint_trees","Combined trees","blue"]
  ];
  const groups={deep:"Cool stars",bright:"Bright stars",sky:"Transit screen",fast:"Two-minute cadence",more:"Cool extension"};
  const flags={catalog:"Catalog match",shorter:"Extra dips",longer:"Missing cycles",offset:"Displaced",alternating:"Alternating or secondary",smooth:"Smooth variation",duration:"Long duration"};
  const tag=r=>r[1].replace(/[0-9]/g,"");
  const number=r=>Number(r[1].replace(/[a-z]/g,""));
  const label=r=>groups[tag(r)]+" "+number(r);
  const rank=r=>r[8].forecast??r[8].e3s3217;
  const exact=rows.filter(q=>q[4]).length;
  root.innerHTML=`<div class="workspace">
    <article class="panel pad" id="replayPanel">
      <div class="row"><h2>Which ranking finds more repeaters?</h2>${btns("slot",[["20","Top 20"],["100","Top 100"]],"100")}</div>
      <p class="hint">Cool-star extension · ${int(study.ranked)} ranked signals in eight batches. Give each method the same number of reviews per batch.</p>
      <div id="repeatBars" aria-live="polite"></div>
      <div class="row"><span class="key" id="repeatBudget"></span>${btns("strictness",[["fixed","Fixed time"],["supported","Aperture check"]],"fixed")}</div>
      <p class="small" id="repeatExplain"></p>
      <details><summary>All ten methods and coverage</summary><div id="compareAll"></div></details>
    </article>
    <aside class="panel pad" id="auditGuide">
      <div class="eyebrow">What a repeat means</div><h2>Timing is only the first test</h2>
      <p>These observations were kept separate until the model ranks and predicted times were saved. A fixed repeat needs at least three measured events and a signal that survives removing its largest contributor.</p>
      <p>The aperture check also requires the dip in raw aperture flux and a compatible depth. It can still come from a different star.</p>
      <a class="goto" href="#observe/468406500">Inspect a source mix-up →</a>
      <a class="goto" href="#observe/275578357">See a threefold period error →</a>
      <p class="small">The ten surveys under Forecast use a different sample and also count independent period recoveries. Keep those totals separate.</p>
    </aside></div>
    <section class="panel pad" id="auditBook">
      <div class="row"><h2>Inspect the ${int(rows.length)} fixed repeats</h2><button class="csv" id="auditCSV">${download} Export selection</button></div>
      <p class="hint">All 22 batches · ${int(total)} ranked · ${int(usable)} with enough coverage · ${int(exact)} pass the aperture check. The table shows the initial screen. Later follow-up can change the interpretation.</p>
      <div class="queryRow">
        <input id="auditQuery" type="search" placeholder="Search TIC or nickname" aria-label="Search fixed repeats">
        ${sub("family","Survey group","all",[["all","All batches"],...Object.entries(groups)])}
        ${sub("warning","Initial check","all",[["all","All initial checks"],["clear","No listed warnings"],["supported","Aperture check passed"],["featured","Featured cases"],...Object.entries(flags)])}
        ${sub("locationFilter","Source position","all",[["all","All positions"],["consistent","Consistent"],["inconclusive","Inconclusive"],["offset","Offset"],["unavailable","Unavailable"]])}
      </div>
      <div class="page"><span id="found" role="status"></span><div><button id="backSet">Previous</button><button id="nextSet">Next</button></div></div>
      <div id="auditTable"></div>
      <p class="small">Rank is the within-batch Forecast rank, or Filter rank in the transit screen. Depth is the initial box measurement in parts per million. Select a linked TIC to open its later review. The catalog check covers period and alias matches in the initial lists and MIT threshold events.</p>
      <details><summary>How to read the warnings</summary>
      <p class="small">Extra dips fall between the predicted events in both sets of visits. Missing cycles favor a longer clock in two time intervals. A displaced source points away from the target. Unequal alternating dips or a dip halfway through the cycle suggest an eclipse. A smooth brightness curve or a long event can indicate stellar variability or a poor fit to a circular orbit.</p>
      <p class="small">The flags overlap. Some automated measurements are inconclusive. Even a consistent location with no listed warnings leaves possible blends, known objects, eclipses and instrumental effects. No warning count is a planet probability.</p></details>
    </section>`;
  const $=s=>root.querySelector(s);
  let num="100",criterion="fixed",view=rows,start=0;
  function paint(){
    const budget=Number(num)*study.batches;
    $("#repeatBudget").textContent=int(budget)+" reviews";
    $("#repeatBars").innerHTML=approaches.map(([k,label,c])=>{
      const v=counts[k][num][criterion];
      return `<div class="resultLine"><span>${label}</span><div><i style="width:${v/budget*100}%;background:var(--${c})"></i></div><b>${v}</b></div>`;
    }).join("");
    const delta=study.forecast_minus.forecast_trees;
    const gain=counts.forecast[num][criterion]-counts.forecast_trees[num][criterion];
    $("#repeatExplain").textContent=(gain===0?"Forecast tied trees.":"Forecast found "+Math.abs(gain)+(gain>0?" more":" fewer")+" repeats than trees.")+
      (num==="100"&&criterion==="fixed"?" Resampling the eight batches gave a 95% range from "+(-delta.range[0])+" fewer to "+delta.range[1]+" more. The difference is uncertain. Combining both tree rankings gave the highest count, 509.":" These are descriptive counts from the same eight batches.");
    const names=Object.fromEntries(approaches);
    names.filter_trees="Filter trees";names.filter_base="Filter base";names.joint_base="Combined base";
    $("#compareAll").innerHTML=table(["Ranker","Reviewed","Usable","Fixed","Aperture"],Object.keys(counts).map(k=>{
      const s=counts[k][num];return [names[k],budget,s.available,s.fixed,s.supported];
    }))+`<p class="small">Filter learned from simulated transits. The combination multiplies its rank by the Forecast rank, with the smallest product first. Combined base and combined trees apply the same rule to the corresponding controls. Unavailable observations still count against the budget.</p>`;
  }
  for(const key of ["slot","strictness"])root.querySelectorAll("[data-"+key+"]").forEach(b=>b.onclick=()=>{
    if(key==="slot")num=b.dataset.slot;else criterion=b.dataset.strictness;
    activate(key,b.dataset[key]);paint();
  });
  const pageSize=12;
  function display(){
    $("#found").textContent=view.length?int(start+1)+"–"+int(Math.min(start+pageSize,view.length))+" of "+int(view.length):"No matches";
    $("#backSet").disabled=start===0;
    $("#nextSet").disabled=start+pageSize>=view.length;
    $("#auditCSV").disabled=!view.length;
    $("#auditTable").innerHTML=view.length?table(["TIC","Batch","Rank","Days","Depth","Position","Initial warnings"],view.slice(start,start+pageSize).map(r=>{
      const id=escape(r[0]),link=featured.has(r[0])?`<a href="#observe/${id}">${id} ↗</a>`:id;
      const name=window.CASE_NOTES[r[0]]?.nickname;
      return [link+(name?`<small>${escape(name)}</small>`:""),label(r),rank(r),fix(r[2],6),int(r[3]),escape(r[5]),r[7].map(s=>flags[s]).join(" · ")||"None listed"];
    })):'<p class="small">Try another TIC or clear a filter. The table only includes fixed repeats from these batches.</p>';
  }
  function filter(){
    start=0;
    const term=$("#auditQuery").value.toLowerCase().trim().replace(/^tic\s*/,"");
    const family=$("#family").value,flag=$("#warning").value,pos=$("#locationFilter").value;
    view=rows.filter(r=>{
      if(family!=="all"&&tag(r)!==family || pos!=="all"&&r[5]!==pos)return false;
      if(term&&!r[0].includes(term)&&!(window.CASE_NOTES[r[0]]?.nickname||"").toLowerCase().includes(term))return false;
      if(flag==="clear")return r[7].length===0;
      if(flag==="supported")return r[4];
      if(flag==="featured")return featured.has(r[0]);
      return flag==="all"||r[7].includes(flag);
    }).sort((a,b)=>rank(a)-rank(b)||a[0].localeCompare(b[0]));
    display();
  }
  $("#auditQuery").oninput=filter;
  for(const name of ["family","warning","locationFilter"])$("#"+name).onchange=filter;
  $("#backSet").onclick=()=>{start=Math.max(0,start-pageSize);display()};
  $("#nextSet").onclick=()=>{if(start+pageSize<view.length)start+=pageSize;display()};
  $("#auditCSV").onclick=()=>{
    const names=Array.from(new Set(rows.flatMap(r=>Object.keys(r[8])))).sort();
    save("planet-hunter-fixed-repeats.csv",[["tic","batch","period_days","depth_ppm","supported","position","offset_arcsec","initial_warnings",...names.map(n=>"rank_"+n)],
      ...view.map(r=>[...r.slice(0,7),r[7].join(" | "),...names.map(n=>r[8][n])])]);
  };
  paint();filter();
};
})();

(() => {
"use strict";
const average=rows=>rows.reduce((s,x)=>s+x[2],0)/rows.length;
const sum=arr=>arr.reduce((a,b)=>a+b,0);

window.groundChart=(d,{el,btns,activate,fix,download,save})=>{
  const root=el.querySelector("#ground"),q=d.ground,both=!!q.summary.neighbor;
  const title=both?"Two stars, the same nights":"How deep is the dip in each color?";
  const note=both?"Each line connects measurements on the same night. The target and neighbor are separated by about "+(d.id==="400338615"?"10.7":"8.5")+" arcseconds.":"Each point is a nightly mean in one filter. Observations in different colors can come from different nights and different parts of a dip.";
  root.innerHTML=`<div class="row"><h2>${title}</h2>${btns("ztf",[["main","At dip"],["opposite","Halfway"]],"main")}</div>
    <p class="hint">${note}</p><div id="ztfPlot" aria-live="polite"></div>
    <div class="cycleLabel"><div class="key">ZTF · loss of light, %</div><button class="csv" id="ztfSave">${download} Observations</button></div>
    <p id="ztfNote" class="small"></p>
    <details><summary>About these measurements</summary><p class="small">The Zwicky Transient Facility measured these stars independently of TESS. We kept unflagged data within 1.5 arcseconds, normalized each light curve to its median outside both windows, then averaged measurements by observing night. Both views use a window ${fix(q.hours,2)} hours wide. Errors on the mean describe scatter between nights. A single night has no error estimate. Positive values indicate dimming.</p></details>`;
  const box=root.querySelector("#ztfPlot");
  const groups=both?[["target","all","Target","mint"],["neighbor","all","Neighbor","amber"]]:
     [["target","g","g · blue","blue"],["target","r","r · red","rose"],["target","i","i · far red","amber"]];
  function show(phase){
    activate("ztf",phase);
    const cols=groups.map(([k,b,label,color])=>{
      const byNight=new Map(),stats=q.summary[k][phase][b];
      for(const [t,,band,loss] of q.observations[k][phase]){
        if(b!=="all"&&b!==band)continue;
        const night=Math.floor(t);
        if(!byNight.has(night))byNight.set(night,[]);
        byNight.get(night).push(loss/10);
      }
      const series=Array.from(byNight,([night,a])=>[night,sum(a)/a.length]);
      return {label,color,stats,series};
    }).filter(e=>e.stats.n>0);
    const legend=root.querySelector("#ztfNote");
    if(!cols.length){box.innerHTML="<p>No usable measurements in these windows.</p>";legend.textContent="A missing observation gives no information about the depth.";return}
    const vals=cols.flatMap(c=>c.series.map(a=>a[1]));
    const low=Math.min(0,...vals),high=Math.max(0,...vals),span=Math.max(0.01,high-low);
    const xpos=x=>6+88*(x-low)/span, link=[];
    let marks="";
    cols.forEach((g,j)=>{
      const base=31+66*j;
      const response=g.series.map(([day,v],l)=>{
        const x=xpos(v),y=base+16*Math.sin(l*8.199);
        if(both&&j===0)link[day]=[x,y];
        if(both&&j===1&&link[day])marks+=`<line x1="${link[day][0]}%" y1="${link[day][1]}" x2="${x}%" y2="${y}" stroke="#7894b0" stroke-opacity=".23"/>`;
        return `<circle cx="${x}%" cy="${y}" r="3" fill="var(--${g.color})" opacity=".8"><title>${g.label}, BTJD ${day}, ${fix(v,2)}%</title></circle>`;
      });
      const center=g.stats.mean/10;
      marks+=response.join("")+`<line x1="${xpos(center)}%" x2="${xpos(center)}%" y1="${base-25}" y2="${base+25}" stroke="white" stroke-width="2.5"/>`;
    });
    const h=66*cols.length;
    box.innerHTML=`<div class="zAxis"><span>${fix(low,1)}%</span><span>${fix(high,1)}%</span></div>
       <svg width="100%" height="${h}" role="img" aria-label="Nightly light loss with mean positions marked in white. Numerical results below."><line x1="${xpos(0)}%" x2="${xpos(0)}%" y1="0" y2="${h}" stroke="#91a2bc" stroke-dasharray="4 4"/>${marks}</svg>
       ${cols.map(({label,color,stats:s})=>`<div class="zRow"><b style="color:var(--${color})">${label}</b><span>${s.n} ${s.n>1?"nights":"night"}</span><b>${fix(s.mean/10,2)}${s.sem==null?"":" ± "+fix(s.sem/10,2)}%</b></div>`).join("")}`;
    const diff=q.summary.difference?.[phase]?.all;
    legend.textContent="The dashed line is zero. White marks show means. "+(diff?
      "The neighbor dimmed more on "+diff.positive+" of "+diff.n+" matched nights. Mean difference "+fix(diff.mean/10,2)+" ± "+fix(diff.sem/10,2)+" percentage points.":
      "Different depths can flag an eclipsing star. Sparse observations need particular care.");
  }
  root.querySelectorAll("[data-ztf]").forEach(b=>b.onclick=()=>show(b.dataset.ztf));
  root.querySelector("#ztfSave").onclick=()=>save(d.id+"-ZTF.csv",[["source","phase","btjd","offset_hours","filter","loss_ppt","measurement_error_ppt"],...Object.entries(q.observations).flatMap(([k,a])=>Object.entries(a).flatMap(([s,rows])=>rows.map(r=>[k,s,...r])))]);
  show("main");
};

window.splitCycles=(d,{el,btns,activate,int,fix,download,save})=>{
  const events=d.lossEvents;
  const panel=el.querySelector("#split");
  let value=d.alias?"3":"2";
  panel.innerHTML=`<div class="row"><h2>Does every cycle dim?</h2>${btns("divide",["2","3","4","5","6"].map(k=>[k,k+"×"]),value)}</div>
    <p class="hint">Group predicted events by their place in a repeating sequence. If the true period is three times longer, one group should dim much more than the other two.</p>
    <div class="stripes" aria-live="polite"></div>
    <div class="cycleLabel"><span class="key">Mean light loss · electrons/s</span><button class="csv" id="cycleCsv" type="button">${download} Events</button></div>
    <p id="cycleRead"></p>
    <details><summary>How the groups work</summary><p class="small">We used full-frame images and a refined timing of ${fix(d.lossClock.period,7)} days, with cycle 0 at BTJD ${fix(d.lossClock.epoch,5)}. The first group contains cycle 0 and its multiples. Other groups move one cycle at a time. These follow-up measurements overlap the original search. The top chart keeps its original timing.</p></details>`;
  function show(k){
    value=k;
    activate("divide",k);
    const n=Number(k),buckets=Array.from({length:n},()=>[]);
    for(const row of events)buckets[((row[1]%n)+n)%n].push(row);
    const vals=buckets.map(g=>g.length?average(g):0);
    const max=Math.max(1,...vals.map(Math.abs));
    panel.querySelector(".stripes").innerHTML=vals.map((v,i)=>`<div class="barline"><span>Group ${i+1}</span><div class="gauge"><i style="width:${100*Math.abs(v)/max}%;background:var(--${v>=0?"mint":"rose"})"></i></div><b>${fix(v,2)}</b><span>${int(buckets[i].length)} events</span></div>`).join("");
    const period=fix(n*d.lossClock.period,4);
    panel.querySelector("#cycleRead").textContent=d.id==="395691612"?(n===3?
      "Group 3 contains 125 dips in 125 windows. Its average loss is 24.55 electrons per second. Combining the other groups gives −0.13. The deeper group repeats every 1.7719 days.":
      n===6?"Groups 3 and 6 have different depths. At twice the 1.77-day interval, alternating eclipses could explain this pattern.":"Try 3× to isolate 125 deep events, then 6× to compare alternating depths.") : d.alias?(n===3?
      "Group 2 contains 29 of 29 positive dips. Its mean loss is about 12.75 electrons per second. Combining the other two groups gives just 0.09. Refitting the deeper group puts the period near 26.0553 days.":
      "This split tests "+period+" days. Try 3× to isolate the 29 deep eclipses. Groups can have different numbers of observations.") :
      "This split tests "+period+" days. "+vals.filter(x=>x>0).length+" of "+k+" groups show a net loss of light. Similar depths are still possible for a pair of eclipsing stars.";
  }
  panel.querySelectorAll("[data-divide]").forEach(b=>b.onclick=()=>show(b.dataset.divide));
  panel.querySelector("#cycleCsv").onclick=()=>save(d.id+"-cycles.csv",[["sector","cycle","loss_electrons_per_second","formal_error","group","multiple"],...events.map(r=>[...r,((r[1]%Number(value))+Number(value))%Number(value)+1,value])]);
  show(value);
};

window.surveyBudget=({el,D,btns,activate,int,menus,table,download,save})=>{
  const place=el.querySelector("#budget");
  const colors=["mint","blue","amber","muted"];
  const cohorts=Object.values(D.forecast);
  const u=D.uncertainty;
  let kind="either";
  const ci=(name,mode)=>u[mode].forecast_minus[name].top100.map(n=>n>0?"+"+int(n):int(n)).join(" to ");
  place.innerHTML=`<div class="row"><h2>Ten surveys, one review budget</h2>${btns("definition",[["either","All repeats"],["fixed","Fixed only"]],kind)}</div>
    <p class="hint">The same four methods ranked ${int(u.n_unique)} stars. Change the number of profiles reviewed in each survey. “Fixed only” requires a dip at the original timing.</p>
    <div class="budgetRange"><label for="picks">Reviews per survey</label><input id="picks" type="range" min="5" max="200" value="100" step="5"><output for="picks"></output></div>
    <div class="stripes" aria-live="polite"></div>
    <div class="cycleLabel"><span class="key" id="budgetText"></span><button type="button" class="csv" id="surveyCsv">${download} Results</button></div>
    <details><summary>How certain is the difference?</summary>
       <p>For the first survey of 2,928 targets we repeated the comparison in 3,000 paired resamples of targets and 3,000 resamples of sky regions. At 100 reviews, the difference between Forecast and trees includes zero. We saw a clear advantage over the untuned model.</p>
       ${table(["All repeats · first 100","Difference","95% by star","95% by sky"],[["Forecast − base","+41",ci("base","star"),ci("base","region")],["Forecast − trees","+5",ci("trees","star"),ci("trees","region")]])}
       <p class="small">These intervals refer to the first field test at the original review budget. Each resample used the same targets for all methods. Neighboring stars can share light.</p>
    </details>`;
  const range=place.querySelector("#picks");
  let csv;
  function draw(){
    const n=Number(range.value);
    const test=label=>label==="fixed"||(kind==="either"&&label==="independent");
    const counts=menus.map(([,rank])=>cohorts.map(c=>c.rows.filter(r=>r[rank]<=n&&test(r[1])).length));
    const total=n*cohorts.length;
    const sizes=counts.map(sum);
    place.querySelector("output").textContent=n;
    place.querySelector("#budgetText").textContent="Repeat signals in "+int(total)+" reviews · "+(kind==="either"?"either timing test":"original timing only");
    place.querySelector(".stripes").innerHTML=menus.map(([name],i)=>`<div class="barline"><span>${name}</span><div class="gauge"><i style="width:${100*sizes[i]/total}%;background:var(--${colors[i]})"></i></div><b>${int(sizes[i])}</b><span>${(100*sizes[i]/total).toFixed(1)}%</span></div>`).join("");
    csv=[["cohort","definition","budget_per_method",...menus.map(([name])=>name)],...Object.keys(D.forecast).map((tag,j)=>[tag,kind,n,...counts.map(c=>c[j])]),["total",kind,total,...sizes]];
  }
  place.querySelectorAll("[data-definition]").forEach(b=>b.onclick=()=>{kind=b.dataset.definition;activate("definition",kind);draw()});
  range.oninput=draw;
  place.querySelector("#surveyCsv").onclick=()=>save("survey-comparison.csv",csv);
  draw();
};
})();

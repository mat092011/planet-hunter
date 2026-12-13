(() => {
"use strict";
const D = window.OBSERVATIONS, N = window.CASE_NOTES;
const $ = s=>document.querySelector(s);
const $all = s=>Array.from(document.querySelectorAll(s));
const el = $("#work");
const int = n=>n==null?"—":Math.round(n).toLocaleString("en-US").replace("-", "−");
const fix = (n,k=3)=>Number.isFinite(n)?Number(n).toFixed(k):"—";
const escape = s=>String(s??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const arrow = '<svg aria-hidden="true" width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M4 12 12 4M4 4h8v8"/></svg>';
const download = '<svg aria-hidden="true" width="17" height="17" fill="none" viewBox="0 0 18 18" stroke="currentColor" stroke-width="1.5"><path d="M9 2v10m-4-4 4 4 4-4M2 12v4h14v-4"/></svg>';
const icon = '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 18 18" stroke="currentColor" fill="none" stroke-width="1.45"><path d="M1 6h4l2 7h4l2-7h4M9 1v3m0 11v2"/></svg>';
const menus = [['Forecast',2],['Trees',4],['Signal strength',5],['Base',3]];
const waveNames = {external:"First field test",mission1:"Second field test",mission2:"New images",mission3:"Warm stars I",mission4:"Warm stars II",mission5:"Warm stars III",mission6:"Warm stars IV",mission7:"Warm stars V",mission8:"Warm stars VI",mission9:"Warm stars VII"};
const all=[...D.cases,...D.archive];
const models=["base","tuned","structured"], names={base:"Base GPT-OSS",tuned:"Evidence reader",structured:"Explicit rules",signal:"Signal strength",phrase:"Phrase matching",e3s3217:"Scout",e3s5437:"Scout · seed 2",trees:"Trees",snr:"Signal strength",size:"Smaller size"};
const ref=(word,url)=>`<a class="out" target="_blank" rel="noreferrer noopener" href="${escape(url)}">${escape(word)} ${arrow}</a>`;
const tag=(s,c)=>`<span class="badge ${c}">${escape(s)}</span>`;
const val=(k,v,u="",small="")=>`<div><div class="key">${k}</div><div class="number">${v}<small>${u}</small></div>${small?`<div class="sub">${small}</div>`:""}</div>`;
const sub=(type,label,value,opts)=>`<label class="picker"><span class="sr">${label}</span><select id="${type}" aria-label="${label}">${opts.map(([k,t])=>`<option value="${k}" ${String(value)===String(k)?"selected":""}>${escape(t)}</option>`).join("")}</select></label>`;
const btns=(key,choices,active)=>`<div class="seg" role="group" aria-label="${key}">${choices.map(([k,label])=>`<button data-${key}="${k}" aria-pressed="${k===active}">${label}</button>`).join("")}</div>`;
function save(name,lines){
  const href=URL.createObjectURL(new Blob([lines.map(line=>line.map(v=>'"'+String(v??"").replaceAll('"','""')+'"').join(",")).join("\r\n")],{type:"text/csv;charset=utf-8"}));
  const a=document.createElement("a");a.href=href;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(href),1200);
}
function downloadButton(text){return `<button type="button" class="csv" id="csv">${download} ${text}</button>`}
function headline(eyebrow,title,intro,actions=""){
  return `<div class="headline"><div><div class="eyebrow">${eyebrow}</div><h1>${title}</h1><p class="lead">${intro}</p></div>${actions}</div>`;
}
function activate(id,value){
  $all("[data-"+id+"]").forEach(b=>b.setAttribute("aria-pressed",b.dataset[id]===value));
}
function identifiers(d){
  const kepler=d.source==="Kepler";
  return d.sectors.map(arr=>arr.map(n=>(kepler?"Q":"S")+n).join(", "));
}
function generic(d){
  const hit=d.label==="confirmed";
  const issue=d.issues.length>0;
  const rank=D.kepler.ranking.tuned.order.indexOf(d.id)+1;
  return {type:hit?"Confirmed host":"False positive",color:hit?"mint":"rose",
    intro:`${d.koi} belongs to the blinded 80-star Kepler comparison. The measured period ${Math.abs(d.period/d.reference-1)<.01?"agrees with":"differs from"} the catalog period of ${fix(d.reference,6)} days ${Math.abs(d.period/d.reference-1)<.01?"to within 1%":"by more than 1%"}.`,
    question:"Review outcome",reasoning:rank?`The evidence reader ranked the system ${rank} of the ${D.kepler.ranking.tuned.eligible} eligible entries. The reference label was joined after ranking.`:"This star was left out of the evidence reader’s follow-up queue. All 80 systems remain in the comparison.",
    evidenceTitle:"Independent checks",evidence:[
      ["01","Photometry",issue?"Flags included "+d.issues.join(", ")+".":"No rule-based warning was raised during the initial checks."],
      ["02","Reference record",hit?"NASA lists the host in the confirmed sample. Period agreement is checked separately.":"The historical comparison labels this signal a false positive. Check for additional eclipses and source confusion."],
    ],links:[["NASA archive","https://exoplanetarchive.ipac.caltech.edu/"]]};
}
let redraw=null,active="observe",last=D.cases[0].id,rankSet="forecast",testSet="forecast",testWave="external";
function logs(d){
  if(!d.before)return `<div class="panel pad"><h2>Reader unavailable</h2><p>No usable initial positive depth. This system stays in the denominator.</p></div>`;
  return `<section class="panel pad"><div class="row"><h2>Evidence reader</h2>${btns("stage",[["before","Initial"],["after","Review"]],"after")}</div>
    <p class="hint">The model selects records for the host, period, depth and velocity amplitude, in that order. A dash means withhold.</p>
    <div id="records"></div></section>`;
}
function displayLog(d,k){
  const a=d[k];
  $("#records").innerHTML=`<ol class="log">${a.notes.map(n=>`<li><strong class="stamp">${n.id}</strong>${escape(n.text)}</li>`).join("")}</ol>
    <div class="scroll"><table><thead><tr><th>Method</th><th>Record IDs</th><th>Radius (R⊕)</th></tr></thead><tbody>${models.map(m=>{
      const o=a.outputs[m],hit=o.ids.join()===a.expected.join();
      return `<tr><td>${names[m]}</td><td class="mono ${hit?"mint":"rose"}">${o.ids.join("  ")}</td><td>${o.radius==null?"Withheld":fix(o.radius,2)}</td></tr>`;
    }).join("")}</tbody></table></div><p class="small">Expected IDs <b class="mono">${a.expected.join("  ")}</b>. Reconstructed notes include explicit screening decisions. No velocity amplitude was provided.</p>`;
}
function pairView(d){
  return `<section class="panel pad">
    <div class="row"><h2>One dip, two possible hosts</h2>${btns("host",[["A","Star A"],["B","Star B"]],"A")}</div>
    <p class="hint">Select a host to compare two possible planet sizes. The light shares are estimates based on Gaia magnitudes. Both fits assume a circular orbit.</p>
    <div id="hostFit" aria-live="polite"></div>
  </section>
  <section class="panel pad">
    <div class="row"><h2>Nine measured dips</h2><span class="key">4 seasons</span></div>
    <p class="hint">Light lost through a 2.1-pixel aperture. The times come from a fit across all four seasons.</p>
    <div class="events">${d.checks.map(e=>`<div class="barrow" title="Sector ${e.sector} · cycle ${e.cycle}"><span>${fix(e.mid,3)}</span><div class="track"><i style="left:20%;width:${Math.min(80,Math.abs(e.depth/11))}%"></i></div><b>${int(e.depth)} ppm</b></div>`).join("")}</div>
    <p class="small">Midpoints in BTJD. None of the 289 usable time shifts was as deep. The shifts overlap and the period was selected after searching many stars.</p>
    <button class="csv" id="eventsCsv">${download} Export events</button>
  </section>`;
}
function selectHost(d,id){
  const h=d.hosts[id];
  activate("host",id);
  $("#hostFit").innerHTML=`<div class="hostFit">
    <div><div class="key">If a planet crosses ${id}</div><div class="number">${fix(h.radius_earth,2)}<small> Earth radii</small></div>
    <div class="sub">Tested range · ${fix(h.range[0],2)}–${fix(h.range[1],2)}</div></div>
    <dl><div><dt>Assumed light share</dt><dd>${int(100*h.light_share)}%</dd></div>
    <div><dt>Stellar radius</dt><dd>${fix(h.radius_solar,2)} R☉</dd></div>
    <div><dt>Stellar mass</dt><dd>${fix(h.mass_solar,2)} M☉</dd></div>
    <div><dt>Transit duration</dt><dd>${fix(h.duration_h,2)} h</dd></div></dl></div>
    <p class="small">Both hypotheses fit similarly. The range spans 27 choices of stellar properties and light share. It describes sensitivity to those choices.</p>`;
}
function nextWindows(d){
  return `<section class="panel pad">
      <div class="row"><h2>Next test</h2>${tag("Planned","amber")}</div>
      <p class="hint">TESS sector 113 · Camera 1, CCD 3</p>
      <dl>${Object.values(d.future).map((v,i)=>`<div><dt>${["19 Jan","29 Jan","8 Feb"][i]} 2027</dt><dd>${fix(v,5)}</dd></div>`).join("")}</dl>
      <p class="small">Predicted centers in BTJD. The test needs two covered events and a comparable depth at the saved period. Coverage may change.</p>
    </section>`;
}
function checkEvents(d){
  if(d.hosts)return pairView(d);
  if(!d.checks)return "";
  return `<section class="panel pad"><div class="row"><h2>Six predicted windows</h2><span class="key">Sector 109</span></div>
    <p class="hint">Positive loss means the star looked fainter. One window brightened and one other prediction lacked usable data.</p>
    <div class="events">${d.checks.map((e,i)=>`<div class="barrow"><span>${fix(e.mid,3)}</span><div class="track"><i style="left:${20+Math.min(0,e.depth/9)}%;width:${Math.abs(e.depth/9)}%" class="${e.depth<0?"negative":""}"></i></div><b>${int(e.depth)} ppm</b></div>`).join("")}</div>
    <div class="small">Midpoints in BTJD. None of the 126 shifted phases was stronger. These phases overlap, so that count cannot measure a false-alarm probability.</div></section>`;
}
function observe(id){
  const d=all.find(c=>c.id===id) || D.cases[0], k=d.source==="Kepler";
  last=d.id;
  const note=N[d.id]||generic(d);
  const a=identifiers(d),featured=D.cases.some(x=>x.id===d.id);
  let mode=d.hosts?"both":"search",difference=false;
  const labelsFor=d.hosts?["QLP","Images"]:["Search","Check"];
  const menu=D.cases.map(x=>[x.id,N[x.id].nickname?N[x.id].nickname+" · "+x.name:x.name+" · "+N[x.id].type]);
  if(d.showcase){
    redraw=window.candidate(d,{menu,el,activate,tag,ref,escape,int,fix,sub,btns,val,save,icon,download,downloadButton,arrow,$,$all,cases:D.cases,notes:N,logs,displayLog});
    return;
  }
  if(!featured)menu.unshift([d.id,d.name+" · Archive"]);
  const n=d.check.n, pos=d.check.positive;
  const help=d.hosts?"Different reductions of the same four visits":d.id==="148273987"?"Seven-sector trapezoid fit":d.id==="82452140"?"Known events masked":k?"Quarter 5 measurement":"Initial screen";
  const unit=Math.abs(d.check.depth_ppm)>9999?" ppm":" ppm";
  const snr=pos==null?`${int(n)} events`:`${int(pos)} of ${int(n)} dimmed`;
  const cases=D.cases.filter(x=>x.id!==d.id);
  el.innerHTML=`<section class="headline">
     <div><div class="eyebrow">${d.source} <span> / </span> ${k?"ARCHIVAL COMPARISON":"TRANSIT SEARCH"}</div>
     <div class="title"><h1>${escape(d.name)}</h1>${tag(note.type,note.color)}</div><p class="lead">${escape(note.intro)}</p></div>
     <div class="pickzone"><span class="key">Explore a target</span>${sub("target","Explore a target",d.id,menu)}</div>
   </section>
   <div class="workspace">
    <div class="pane">
      <section class="panel plotPanel">
        <div class="row padtop"><h2>${icon} Light curve</h2>${btns("mode",[["search",labelsFor[0]],["held",labelsFor[1]],["both","Overlay"],...(d.light?[["time","Time"]]:[])],mode)}</div>
        <div class="legend"><span>Relative brightness · ppm</span><div id="chartKey"></div></div>
        <div class="plot" id="chart"></div>
        <div class="chartfooter"><div id="readout"></div>${downloadButton("Data")}</div>
        <div class="metrics">
          ${val("Period",fix(d.period,5)," d",fix(d.period*24,2)+" hours")}
          ${val(labelsFor[0]+" depth",int(d.first.depth_ppm),unit,d.first.err_ppm?"± "+int(d.first.err_ppm)+" ppm":help)}
          ${val((d.hosts?"Image":labelsFor[1])+" depth",int(d.check.depth_ppm),unit,"± "+int(d.check.err_ppm)+" ppm")}
          ${val(d.hosts?"Events":"Check events",int(pos)+" / "+int(n),"","Positive light loss")}
        </div>
      </section>
      ${checkEvents(d)}
      ${d.ground?'<section class="panel pad" id="ground"></section>':""}
      ${d.lossEvents?'<section class="panel pad" id="split"></section>':""}
      ${k||d.before?logs(d):""}
      <section class="panel pad"><div class="row"><h2>${note.evidenceTitle}</h2><span class="key">${d.source}</span></div>
        <ol class="timeline">${note.evidence.map(([i,t,desc])=>`<li><span>${i}</span><div><h3>${escape(t)}</h3><p>${escape(desc)}</p></div></li>`).join("")}</ol>
        <div class="links">${note.links.map(([l,url])=>ref(l,url)).join("")}</div>
      </section>
    </div>
    <aside class="pane">
     <section class="panel pad decision">
      <div class="eyebrow"><span class="light"></span> Evidence review</div>
      <h2>${escape(note.question)}</h2><p>${escape(note.reasoning)}</p>
      <a href="${k?"#rank/kepler":d.id==="82452140"?"#rank/companions":"#tests/forecast"}" class="goto">${k?"See all 80 systems":d.id==="82452140"?"See all 701 signals":"Explore model tests"} <span>→</span></a>
     </section>
     ${d.pixels?`<section class="panel pad"><div class="row"><h2>Detector view</h2><span class="key">S${d.pixels.sector}</span></div>
       <div class="detector"><canvas id="det" width="308" height="308" aria-label="TESS pixel map with the target marked in gold"></canvas>
       <div class="detinfo"><button data-map="field" aria-pressed="true">Mean image</button><button data-map="diff" aria-pressed="false">Difference</button>
       <div class="small" id="detnote"></div></div></div>
       <p class="small">${escape(note.photometry||"Aperture photometry can include more than one source.")}</p>
     </section>`:""}
     <section class="panel pad">
       <h2>Observation details</h2>
       <dl>${[["Time standard",k?"BKJD":"BTJD"],["Epoch",fix(d.epoch,5)],["Window",fix(d.duration*24,2)+" hours"],[labelsFor[0]+" samples",int(d.cadences[0])],[labelsFor[1]+" samples",int(d.cadences[1])]].map(([l,v])=>`<div><dt>${l}</dt><dd>${v}</dd></div>`).join("")}</dl>
       <details><summary>${k?"Quarters":"Sectors"} and measurement</summary><p class="small">${labelsFor[0]} · ${a[0]}<br>${labelsFor[1]} · ${a[1]}</p>
       <p class="small">${help}. ${k?"The chart shows unweighted means.":"The chart shows inverse-variance weighted means."} Depth comes from the event analysis. ${d.hosts?"The images are measured at the fitted QLP timing.":"The check keeps the initial timing."} ${snr}.</p></details>
     </section>
      ${d.hosts?nextWindows(d):""}
    </aside>
   </div>
   <section class="more"><div class="row"><h2>More targets</h2><a href="#rank/kepler">Open archive →</a></div>
     <div class="casegrid">${cases.map(x=>`<a class="panel case" href="#observe/${x.id}">${tag(N[x.id].type,N[x.id].color)}<h3>${escape(N[x.id].nickname||x.name)}</h3><p>${escape(N[x.id].nickname?x.name+" · ":"")}${escape(N[x.id].short)}</p></a>`).join("")}</div></section>`;
  $("#target").onchange=e=>location.hash="observe/"+e.target.value;
  function show(){
    const time=mode==="time";
    const labels=[["search",labelsFor[0]],["held",labelsFor[1]]].filter(([m])=>mode===m||mode==="both");
    $("#chartKey").innerHTML=labels.map(([m,l])=>`<span class="dot ${m}">${l}</span>`).join("")+'<span class="dot band">'+(d.hosts?"Fitted window":"Predicted window")+'</span>';
    $("#readout").textContent=time?int(d.light.length)+" normalized samples · "+d.lightTitle:mode==="both"?(d.hosts?"Same exposures · two reductions":"Search and check folded on the same clock"):mode==="search"?int(d.cadences[0])+" measurements folded by period":int(n)+" usable windows · fixed timing";
    PLOTS.render($("#chart"),d,mode);
  }
  $all("[data-mode]").forEach(b=>b.onclick=()=>{mode=b.dataset.mode;activate("mode",mode);show()});
  redraw=show;show();
  if(d.hosts){
    selectHost(d,"A");
    $all("[data-host]").forEach(b=>b.onclick=()=>selectHost(d,b.dataset.host));
    $("#eventsCsv").onclick=()=>save(d.id+"-events.csv",[["sector","cycle","mid_btjd","depth_ppm","noise_floor_ppm"],...d.checks.map(e=>[e.sector,e.cycle,e.mid,e.depth,e.floor])]);
  }
  $("#csv").onclick=()=>{
    if(mode==="time")save(d.id+"-samples.csv",[[d.lightUnit,"relative_flux_ppm"],...d.light]);
    else save(d.id+"-fold.csv",[(d.hosts?["hours_from_center","qlp_ppm","n_qlp","image_ppm","n_image"]:["hours_from_prediction","search_ppm","n_search","check_ppm","n_check"]),...d.search.map((v,i)=>[fix(d.duration*24*d.extent*(2*(i+.5)/d.search.length-1),6),...v,...d.held[i]])]);
  };
  if(d.pixels){
    function detector(){
      PLOTS.detector($("#det"),d.pixels,difference);
      $("#detnote").textContent=difference?"Loss in teal. Brightening in coral. The ring marks the target.":"11 × 11 pixels. The ring marks the predicted target position.";
    }
    $all("[data-map]").forEach(b=>b.onclick=()=>{difference=b.dataset.map==="diff";activate("map",b.dataset.map);detector()});detector();
  }
  if(d.ground)window.groundChart(d,{el,btns,activate,int,fix,download,save});
  if(d.lossEvents)window.splitCycles(d,{el,btns,activate,int,fix,download,save});
  if(d.before){
    $all("[data-stage]").forEach(b=>b.onclick=()=>{activate("stage",b.dataset.stage);displayLog(d,b.dataset.stage)});displayLog(d,"after");
  }
}

const choices=[["forecast","Field signals"],["kepler","Kepler"],["companions","Companions"]];
function ranking(k){
  if(choices.some(c=>c[0]===k))rankSet=k;
  const arch=rankSet==="kepler",comp=rankSet==="companions",field=!arch&&!comp;
  const opts=arch?[["tuned","Evidence reader"],["base","Base GPT-OSS"],["structured","Rules"],["signal","Signal strength"]]:
    [["model",comp?"Scout":"Forecast"],["orig","Base GPT-OSS"],["trees","Trees"],["snr","Signal strength"]];
  let method=opts[0][0],page=0,search="",filter="all",data,matched;
  let order=["model","orig","trees","snr"];
  const description=arch?"Eighty stars, split evenly between confirmed systems and false positives. Only eligible signals get a rank. Open a target to inspect both quarters and the model’s choices.":comp?"After masking known periods, 701 signals around 447 hosts reached Scout. Multiple signals can come from the same star. A fixed repeat needs at least three new measured events.":"These orders were frozen before the checks. A repeat can be a stellar eclipse, an instrumental effect or a planet. Choose a ranking and compare the measurements.";
  el.innerHTML=headline("Inspection queue","Rankings",description)+
    `<div class="tabrow">${btns("queue",choices,rankSet)}${field?sub("survey","Survey",testWave,Object.keys(D.forecast).map(w=>[w,waveNames[w]])):""}</div><div class="panel">
       <div class="summarystrip" id="rankstats"></div>
       <div class="tools">${sub("sort","Ranking method",method,opts)}
         ${sub("filter","Filter outcomes","all",arch?[["all","All systems"],["confirmed","Confirmed host"],["false_positive","False positive"],["unranked","No rank"]]:
           [["all","All outcomes"],["fixed","Fixed repeats"],["repeat",comp?"Follow-up leads":"Any repeats"],["miss","No repeat"]])}
         <label class="find"><span class="sr">Search by identifier</span><input type="search" id="search" autocomplete="off" placeholder="${arch?"Kepler or KOI":"Find a TIC"}"></label>
         ${downloadButton("Export")}
       </div>
       <div class="scroll"><table id="queue"></table></div>
       <div class="page"><span id="counts"></span><div><button id="prev">← Previous</button><button id="next">Next →</button></div></div>
     </div><p class="hint">${arch?"A confirmed label refers to the reference host. Click its name to check period agreement. Systems without a rank follow the eligible records.":comp?"The exploratory screen accepts two measured events with signal-to-noise at least 3 and a similar depth. Only the fixed check counts in the main score.":"Fixed means a repeat on the original clock. Independent means a separate search found a matching clock. An adjusted fit alone does not count."}</p>`;
  $all("[data-queue]").forEach(b=>b.onclick=()=>location.hash="rank/"+b.dataset.queue);
  if(field)$("#survey").onchange=e=>{testWave=e.target.value;ranking("forecast")};
  const pageSize=15;
  function paint(){
    let title,second,cols;
    if(arch){
      const summary=D.kepler.ranking[method];
      data=D.archive.map(a=>({id:a.id,name:a.name,period:a.period,depth:a.first.depth_ppm,ref:a.koi,label:a.label,
        rank:summary.order.indexOf(a.id)+1})).sort((a,b)=>(a.rank||999)-(b.rank||999));
      title="confirmed hosts";second=summary.eligible;
      cols=["Rank","Target","Period (d)","Depth (ppm)","KOI","Reference"];
    }else{
      const key=order.indexOf(method);
      data=comp?D.companions.map(r=>({id:r[0],name:"TIC "+r[0],period:r[2],depth:r[3],label:r[4]?"fixed":r[5]?"possible":r[6]?"absent":"unavailable",rank:r[7+key],hit:r[4]||r[5],index:r[1]})):
        D.forecast[testWave].rows.map(r=>({id:r[0],name:"TIC "+r[0],rank:r[2+key],label:r[1],hit:["fixed","independent"].includes(r[1]),ranks:r.slice(2)}));
      data.sort((a,b)=>a.rank-b.rank);
      title=comp?"fixed repeats":"repeats"; second=data.filter(x=>comp?x.label==="fixed":x.hit).length;
      cols=comp?["Rank","Target","Period (d)","Depth (ppm)","Peak","Outcome"]:["Rank","Target","Forecast","Base","Trees","Strength","Outcome"];
    }
    const n=arch?10:100, count=data.slice(0,n).filter(a=>arch?a.label==="confirmed"&&a.rank:comp?a.label==="fixed":a.hit).length;
    $("#rankstats").innerHTML=`<span><b>${int(data.length)}</b> ${arch?"systems":"signals"}</span><span><b>${int(second)}</b> ${arch?"eligible":title+" in total"}</span><span><b class="mint">${count} of ${n}</b> ${title+" at the top"}</span>`;
    matched=data.filter(x=>(filter==="all"||x.label===filter||filter==="repeat"&&x.hit||filter==="miss"&&!x.hit||filter==="unranked"&&!x.rank)&&
      (x.name+" "+(x.ref||"")).toLowerCase().includes(search.trim().toLowerCase()));
    const lo=pageSize*page,hi=Math.min(lo+pageSize,matched.length);
    const render=a=>{
      const c=arch?a.label==="confirmed"?"mint":"rose":a.label==="fixed"?"mint":a.hit?"blue":"neutral";
      const feature=arch||comp&&a.rank&&a.id===82452140&&a.index===0;
      const title=feature?`<a href="#observe/${a.id}">${escape(a.name)} ↗</a>`:escape(a.name);
      const cells=field?a.ranks.map((v,i)=>`<td class="${order[i]===method?"mint":""}">${int(v)}</td>`).join(""):`<td>${fix(a.period,6)}</td><td>${int(a.depth)}</td><td>${arch?a.ref:a.index+1}</td>`;
      return `<tr><td class="mono">${a.rank||"—"}</td><td>${title}</td>${cells}<td>${tag(a.label.replace("_"," "),c)}</td></tr>`;
    };
    $("#queue").innerHTML=`<thead><tr>${cols.map(c=>"<th>"+c+"</th>").join("")}</tr></thead><tbody>${matched.slice(lo,hi).map(render).join("")||`<tr><td colspan="${cols.length}">No results. Try a different target or filter.</td></tr>`}</tbody>`;
    $("#counts").textContent=matched.length?`${int(lo+1)}–${int(hi)} of ${int(matched.length)}`:"No results";
    $("#prev").disabled=page===0;$("#next").disabled=hi>=matched.length;
    $("#csv").onclick=()=>save(rankSet+"-"+method+".csv",[cols,...matched.map(a=>[a.rank||null,a.name,...(field?a.ranks:[a.period,a.depth,arch?a.ref:a.index+1]),a.label])]);
  }
  $("#prev").onclick=()=>{page--;paint()};
  $("#next").onclick=()=>{page++;paint()};
  $("#sort").onchange=e=>{method=e.target.value;page=0;paint()};
  $("#search").oninput=e=>{search=e.target.value;page=0;paint()};
  $("#filter").onchange=e=>{filter=e.target.value;page=0;paint()};
  paint();
}
function table(headers,rows){
  return `<div class="scroll"><table><thead><tr>${headers.map(x=>`<th>${x}</th>`).join("")}</tr></thead><tbody>${rows.map(a=>`<tr>${a.map(v=>`<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
function tests(k){
  const sections=[["forecast","Forecast"],...(D.audit?[["audit","Repeat audit"]]:[]),["scout","Scout"],...(D.filter?[["filter","Filter"]]:[]),["reader","Evidence reader"],["detector","Detection"]];
  if(sections.some(x=>x[0]===k))testSet=k;
  const forecast=testSet==="forecast";
  el.innerHTML=headline("Evaluation","Model tests","The detector finds periodic dips. The GPT-OSS models rank signals by shape or repeatability and check which measurements survive review. Each task has its own test.")+
    `<div class="tabrow">${btns("test",sections,testSet)}${forecast?sub("wave","Survey",testWave,Object.keys(D.forecast).map(w=>[w,waveNames[w]])):""}</div><section id="testbody"></section>`;
  $all("[data-test]").forEach(b=>b.onclick=()=>location.hash="tests/"+b.dataset.test);
  const out=$("#testbody");
  if(forecast){
    $("#wave").onchange=e=>{testWave=e.target.value;tests("forecast")};
    const v=D.forecast[testWave],s=v.summary,keys=["e3s3217","trees","snr","base"];
    const rows=keys.map((k,i)=>{
      const m=s.methods[k];
      return [menus[i][0],m.top20.recovered,m.top100.recovered,m.top100.fixed,fix(m.ap),fix(m.auroc)];
    });
    const forest=s.methods.trees.top100,model=s.methods.e3s3217.top100;
    out.innerHTML=`<div class="workspace"><div class="panel pad">
      <h2>Cumulative repeats in the first 100 picks</h2><p class="hint">The horizontal axis is the number of signals reviewed.</p>
      <div class="plot" id="acc"></div>
      <div class="legend spread">${menus.map(([m],i)=>`<span class="dot m${i}">${m}</span>`).join("")}</div></div>
      <aside class="panel pad decision"><div class="eyebrow">Forecast · GPT-OSS</div><div class="figure">${model.recovered}<small> / 100</small></div>
        <p>${model.fixed} kept the original clock. A separate period search recovered the other ${model.recovered-model.fixed}. The tree model found ${forest.recovered} repeats, ${forest.fixed} on their original clock.</p>
        <a class="goto" href="#rank/forecast">Explore ${int(s.n)} rankings <span>→</span></a>
      </aside></div>
      <div class="panel pad"><h2>Outcomes on ${int(s.n)} signals</h2><p class="hint">${s.recoveries} repeated overall. ${s.counts.fixed} kept the original timing and ${s.counts.independent} were independently recovered. These classes include stellar variations and eclipses.</p>${table(["Method","Top 20","Top 100","Fixed in 100","Avg. precision","AUROC"],rows)}
      <p class="small">Counts show how many signals repeated. Both untuned and trained GPT-OSS read the same 40 measurements. We trained on 684 examples using three epochs. Rankings were saved before measuring the check visits. Scores vary across cohorts and these comparisons are descriptive.</p></div>`;
    if(D.uncertainty){out.insertAdjacentHTML("beforeend",'<div class="panel pad" id="budget"></div>');window.surveyBudget({el,D,btns,activate,int,menus,table,download,save})}
    redraw=()=>PLOTS.accumulation($("#acc"),v.rows,menus);redraw();
  }else if(testSet==="audit"){
    auditView(out,D,{int,fix,escape,sub,btns,activate,save,download,table});
  }else if(testSet==="scout"){
    const s=D.scout.results;
    out.innerHTML=`<div class="panel pad">
       <h2>Can Scout prioritize catalogued planets?</h2>
       <p>Of 1,900 selected stars, 1,323 produced a period within 1% of the reference. The test contains 255 of these, with 124 planets. Scout saw only an anonymous 40-number profile. A separate seed checks how sensitive the result is to training randomness.</p>
       ${table(["Method","AUROC","Avg. precision","Planets in 10"],["e3s3217","e3s5437","base","trees","snr","size"].map(k=>[names[k],fix(s[k].auroc),fix(s[k].ap),s[k].top10_planets]))}
       <p class="hint">The tree classifier ranked these known examples more reliably overall. Selecting only matching periods makes this easier than a field search.</p>
       </div><div class="panel pad"><h2>Can it find an additional signal?</h2><p>We hid known companions on 77 control systems. The search found 63 in the first five peaks. A separate search removed known signals in 1,501 systems and retained 701 peaks. Of these, 15 met the strict repeat test. Scout’s first pick was a previously catalogued 14.678-day signal. Three signal-strength picks and one Scout pick repeated among the first 20.</p>
       <div class="links"><a href="#observe/82452140">See the rediscovery →</a><a href="#rank/companions">Review 701 signals →</a></div></div>`;
  }else if(testSet==="filter"){
    const f=D.filter,a=f.archive.all,s=f.injected,keys=["e3s3217","trees","snr","base"];
    const human=k=>k==="e3s3217"?"Filter":names[k];
    out.innerHTML=`<div class="panel pad"><h2>Can a model trained on simulated dips recognize real ones?</h2>
      <p>Filter learned from 4,861 anonymous profiles. We added transit and binary signals to real TESS measurements. Then we applied the frozen model to real catalogued systems without tuning on them.</p>
      ${table(["Method","Injected AUROC","Real AUROC","Real avg. precision","Real planets in 100"],keys.map(k=>[human(k),fix(s.metrics[k].auroc),fix(a.methods[k].auroc),fix(a.methods[k].ap),a.methods[k].top100]))}
      <p class="hint">The archive test is conditional on recovering the right period. Of 1,900 selected stars, 1,271 passed the input criteria and ${int(a.n)} matched a catalogued period. Those matches include ${a.planets} known or confirmed planet hosts. The tree model leads on this comparison. Catalog classes can be easier to separate than unknown signals.</p>
    </div><div class="panel pad"><h2>What did the detector find?</h2>
      <p>We used a separate group of 2,000 stars. A detector can select a periodic fluctuation even in a light curve without an artificial signal. The ranking models only see the selected profiles.</p>
      ${table(["Test","Stars","Profiles","Injected period recovered"],[["planet","Added planet"],["blend","Added binary"],["quiet","No injection"]].map(([k,l])=>{const r=s.controls[k];return [l,int(r.input),int(r.eligible),k==="quiet"?"—":int(r.matched)]}))}
      <p class="small">Filter placed ${s.metrics.e3s3217[100].planet_match} recovered planets in its first 100 simulated profiles. The base model placed ${s.metrics.base[100].planet_match} there. This comparison uses the artificial test mix.</p>
    </div><div class="panel pad"><h2>Repeats in the field</h2><p>The catalog test concerns known planets. These separate batches measure an easier fact to verify in the field, whether a dip recurs at the saved times. That includes stellar eclipses.</p>
      ${table(["Batch","Ranked","Fixed repeats","Filter in 100","Trees in 100","Strength in 100","Base in 100"],Object.entries(f.surveys).map(([k,r])=>{const t=Math.max(...Object.keys(r.e3s3217).map(Number));return [k,int(t),r.e3s3217[t].fixed,...keys.map(n=>r[n][100].fixed)]}))}
      <p class="hint">A shape score alone often misses the strongest repeaters. Forecast trains directly on recurrence. The two signals can disagree.</p></div>`;
  }else if(testSet==="reader"){
    const r=D.kepler.ranking,e=D.kepler.evidence;
    out.innerHTML=`<div class="panel pad"><h2>Kepler follow-up queue</h2><p>Q5 recovered 35 of 40 positive periods within 1%. It found double the period once and missed four. Q12 supplied the check. The model saw observation notes, including explicit rules for withdrawal. It selected the facts to use in a physics calculation.</p>
     ${table(["Method","Eligible","Confirmed in 10","Confirmed retained","Avg. precision"],["tuned","base","structured","signal","phrase"].map(k=>[names[k],r[k].eligible,r[k].top10,r[k].positives,fix(r[k].average_precision)]))}
     <p class="hint">The rules and the reader both placed nine confirmed systems in the first ten. The rules kept more confirmed stars overall. The two named demonstrations were excluded.</p><a class="goto" href="#rank/kepler">Review every target →</a></div>
     <div class="panel pad"><h2>Which records survived?</h2>
     <p>79 systems had two usable note sets. In 52 the later evidence required withholding a radius. The explicit test rules supplied those decisions when building the notes, so the perfect rule score is expected.</p>
     ${table(["Method","Correct pairs / 79","Unsupported radii / 52","Missed radii / 27"],["tuned","base","structured","phrase"].map(k=>[names[k],e[k].correct_pairs,e[k].unsupported_radii,e[k].missed_radii]))}
     <p class="hint">In the original synthetic experiment the tuned reader handled 306 of 360 pairs correctly. The base model handled 2. On the difficult 20-pair challenge the selected model solved 7.</p></div>`;
    if(D.fieldReader){
      const f=D.fieldReader,n=f.stars,withheld=f.tuned.withhold_cases;
      out.innerHTML+=`<div class="panel pad"><h2>TESS follow-up on ${n} repeating signals</h2>
      <p>We ran the same reader on every fixed repeat from four faint-star batches. The first notes authorize a provisional estimate. The updated notes explicitly withdraw it after a shape warning, significant odd–even difference or possible secondary eclipse. This exercises the reader on actual measurements and rules written for this test.</p>
      ${table(["Method","Correct pairs / "+n,"Unsupported radii / "+withheld,"Missed radii / "+(n-withheld),"Order changes"],["tuned","base","structured","phrase"].map(k=>[names[k],f[k].correct_pairs,f[k].unsupported_radii,f[k].missed_radii,f[k].changed_order??"—"]))}
      <p class="hint">A correct pair requires every field to agree at both stages. Order changes count reviews whose selected records changed when we reversed the notes. The explicit rules supply the reference. This tests instruction following and abstention. It cannot resolve the host or validate a planet.</p>
      <a class="goto" href="#observe/294671640">Inspect the open candidate →</a></div>`;
    }
  }else{
    const c=D.sensitivity;
    let group=[["known","Known systems"],["injected","Faint · 1–2 R⊕"],["injectedlarge","Same faint · 2–4 R⊕"],["injectedbright","Brighter · 1–2 R⊕"]];
    out.innerHTML=`<div class="panel pad"><h2>Can the search recover a known clock?</h2><p>The deeper search tests many periods across observing seasons on small stars. Each row shows how many times the measured period matched the reference. The phase check also requires the dip to occur inside the expected event near the middle of the observations.</p>
    ${table(["Control sample","Stars","First / 1%","First six / 1%","First six / 0.1%","Plus phase"],group.map(([k,label])=>{const s=c[k].search_all;return [label,s.total,s.first,s.six,s.strict,s.phase]}))}
    <p class="hint">Unmodified data matched four of the faint and six of the brighter injection clocks within 1%. None matched within 0.1%. The faint samples share targets and clocks. We added the larger injections and the brighter sample after seeing the initial result.</p></div>
    <div class="panel pad"><h2>Size and brightness matter</h2><p>Of 48 planted signals at each radius, these matched period and phase. A nondetection at this sensitivity says little about the absence of small planets.</p>
    ${table(["Star sample","1 R⊕","1.5 R⊕","2 R⊕","3 R⊕","4 R⊕"],group.slice(1).map(([k,label])=>[label,...[1,1.5,2,3,4].map(v=>c[k]["search_"+v.toFixed(1)]?.phase??"—")]))}
    <p class="small">The injections use already reduced QLP flux, a trapezoid, random phase and log-uniform periods from 0.6 to 10 days. They omit possible losses in the earlier image processing and dilution. The brighter sample is a different population.</p></div>`;
    if(Object.keys(D.deep).length){
      out.innerHTML+=`<div class="panel pad"><h2>Deeper search on small stars</h2><p>One clock per star, fixed before examining separate observations. Supported repeats also need compatible depth and a signal in raw aperture flux. The deep and bright batches average Forecast and Scout ranks. The more batches multiply Forecast and Filter ranks. Lower values rank first.</p><a class="goto" href="#tests/audit">Review all fixed repeats →</a>${table(["Batch","Ranked","Joint top 100","All fixed","Supported"],Object.entries(D.deep).map(([k,r])=>{const t=Object.keys(r.joint).map(Number).sort((a,b)=>b-a)[0];return [k,int(t),r.joint[100]?.fixed??"—",r.joint[t].fixed,r.joint[t].supported]}))}</div>`;
    }
  }
}

function methods(){
  const notes=[
   ["01","Measure the light","TESS and Kepler record brightness as a time series. A box least-squares search tests possible recurrence periods and lengths of dips. It estimates when the light is missing. In the deeper search we also look for periodic brightenings."],
   ["02","Rank without identities","Scout learned to distinguish known planets from catalogued false positives. Forecast learned whether a dip would repeat in other observations. Both receive 40 numerical features and are separate adapters on GPT-OSS-20B. Neither sees a target name. Filter learned from simulated transits and blended stars in real light curves. It uses 52 measurements, including how the signal changes with aperture size. Scores determine the order of review."],
   ["03","Make a prediction","For the prospective tests, record a period, epoch and duration before measuring the reserved visits. A fixed repeat needs at least three events, a combined signal-to-noise ratio of 4 and a ratio of 2.5 after dropping the strongest event. Report independent period recoveries and later refits separately."],
   ["04","Review competing explanations","Compare raw and corrected flux, aperture size, odd and even events, secondary dips, brightness modulation, position of missing light, other stars and earlier reports. Multiple apertures on one exposure share the same noise."],
   ["05","Keep or withdraw a claim","The original post-trained reader selects record IDs after a correction. For a small, dark object crossing a uniform star, the radius ratio is approximately the square root of the fractional depth. This requires an identified host and negligible dilution. A mass requires additional evidence, such as a radial velocity amplitude."],
   ["06","Seek independent evidence","A recurring dip alone cannot establish a planet. An unresolved eclipsing binary can fit similar measurements. An unlisted period can already be in another survey. Each highlighted open lead needs additional observations or independent validation."]
  ];
  el.innerHTML=headline("From signal to evidence","Methods","Explore recorded results from Planet Hunter. The viewer runs offline. It performs no training, catalog queries or live predictions.")+
    `<div class="workspace"><div class="pane">
      <section class="panel pad"><h2>Search protocol</h2><ol class="timeline">${notes.map(([i,h,p])=>`<li><span>${i}</span><div><h3>${h}</h3><p>${p}</p></div></li>`).join("")}</ol></section>
      <section class="panel pad"><h2>Scope and limits</h2><p>The Kepler comparison uses selected short, deep events. The TESS searches use different lists and data products. Targets, observations and multiple peaks can overlap across analyses. No count in this viewer estimates the occurrence rate of planets.</p>
        <p>Errors on individual fits omit the number of trial periods, the effects of manual selection, errors in the host identity and unknown dilution. Quoted signal-to-noise ratios are local diagnostics. A previously unseen visit is an additional check of timing. A repeat is still open to stellar and instrumental explanations.</p>
        <p>Kepler and TESS time stamps are barycentric dynamical dates. Add 2,454,833 to BKJD and 2,457,000 to BTJD. The close-up of TIC 294671640 combines infrared Ks images from the VISTA survey of the Magellanic Clouds. North is up and east is left. The TESS image maps come from observed detector pixels. Difference maps show light outside the predicted dip minus light inside. Each map has its own contrast scale.</p></section>
    </div><aside class="pane"><section class="panel pad"><h2>Reading the plots</h2>
      <div class="gloss"><b>Folded light curve</b><p>Stack repeated orbits around the expected event center. Search and check use the same period. Shading marks the expected window.</p>
      <b>Parts per million</b><p>A drop of 1,000 ppm means a loss of 0.1% of the total measured light. Negative reported loss means brightening.</p>
      <b>Average precision</b><p>Precision at each positive result, summed over all recovered positives and divided by the total number of positives. Missed positives contribute zero.</p>
      <b>AUROC</b><p>How often a randomly selected positive outranks a negative, giving ties half credit.</p></div>
    </section><section class="panel pad"><h2>Data and tools</h2>
      <p class="small">NASA Kepler and TESS observations from MAST. Additional photometry comes from the MIT Quick-Look Pipeline. Stellar context includes Gaia and TIC. Public candidate lists and the literature inform the priority checks.</p>
      <div class="sources">${[
        ["MAST archive","https://archive.stsci.edu/"],["MIT Quick-Look Pipeline","https://tess.mit.edu/qlp/"],
        ["NASA Exoplanet Archive","https://exoplanetarchive.ipac.caltech.edu/"],["ExoFOP","https://exofop.ipac.caltech.edu/tess/"],["ESA Gaia archive","https://gea.esac.esa.int/archive/"],["Astropy box least squares","https://docs.astropy.org/en/stable/timeseries/bls.html"],
        ["GPT-OSS-20B","https://huggingface.co/openai/gpt-oss-20b"],["White Circle Halo","https://github.com/whitecircle/halo/tree/competition"]
       ].map(([l,u])=>ref(l,u)).join("")}</div></section>
      <section class="panel pad"><h2>Experiment record</h2><p class="small">Four GPT-OSS-20B tasks trained with Halo and evaluated on NVIDIA H200 GPUs on Modal. These are the evidence reader and three independent signal rankers. The original Planet Hunter evidence experiment is preserved separately.</p>
       ${D.original?'<a class="goto" href="original/index.html">Open original study →</a>':""}
      </section></aside>
    </div>`;
}
function route(){
  const [key,id,section]=location.hash.slice(1).split("/");
  active=["rank","tests","methods","observe"].includes(key)?key:"observe";
  $all("nav a").forEach(a=>{if(a.hash==="#"+active)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")});
  redraw=null;
  if(active==="rank")ranking(id);
  else if(active==="tests")tests(id);
  else if(active==="methods")methods();
  else observe(id||last);
  document.title=el.querySelector("h1").textContent+" · Planet Hunter";
  $("#announce").textContent=document.title;
  window.scrollTo({top:0,behavior:"instant"});
  if(active==="observe"&&section==="gaia"&&$("#gaiaStudy")){
    $("#gaiaStudy").focus({preventScroll:true});
    $("#gaiaStudy").scrollIntoView({block:"start"});
  }
}
let pending;
addEventListener("resize",()=>{clearTimeout(pending);pending=setTimeout(()=>redraw?.(),70)});
addEventListener("hashchange",route);
route();
})();

// Local exploration of the two physical examples. Values are measured or conditional as labeled.
window.candidate = function(d,ui){
  "use strict";
  const {menu,el,activate,tag,ref,escape,int,fix,sub,btns,val,save,icon,download,downloadButton,$,$all,cases,notes}=ui;
  const r=d.ranks, e=d.checks, other=cases.filter(x=>x.id!==d.id);
  const links=[
    ["MIT signal list","https://tev.mit.edu/api/delivered-signals/?tic_id=294671640&page_size=80"],
    ["ExoFOP","https://exofop.ipac.caltech.edu/tess/target.php?id=294671640"],
    ["NASA archive","https://exoplanetarchive.ipac.caltech.edu/"],
    ["MAST","https://mast.stsci.edu/portal/Mashup/Clients/Mast/Portal.html?searchQuery=TIC%20294671640"],
    ["VISTA images","https://archive.eso.org/scienceportal/home?pos=70.63383,-69.80227&r=0.005"]
  ];
  const stamp=t=>new Date(t).toLocaleString("en-GB",{month:"short",day:"numeric",year:"numeric",timeZone:"UTC"});
  const trail=[
    ["Find a repeating dip","The search looked for repeated losses of light in TESS measurements. In this part of the survey, 9,000 stars yielded "+int(d.nrank)+" profiles for ranking. Two tuned GPT-OSS models moved this one into the first 100."],
    ["Predict another observation","We saved the "+fix(d.first.period,6)+"-day prediction before opening additional images. Of 92 measurable events in the new set, 61 dimmed. A simple aperture gave 2,189 ± 598 parts per million in the crowded field."],
    ["Check the detector","A second measurement modeled how a star spreads light over neighboring pixels. It found 3,028 ± 158 ppm in the original 22 visits and 3,013 ± 195 ppm in 21 additional visits. These depths refer to the target’s light. The first aperture included other stars."],
    ["Try to break the result","We changed the pixel weights and compared unrelated times. None of 273 time shifts matched the loss. Those tests overlap and follow a large search, so they cannot give the chance of a false alarm."],
    ["Predict a missing season","We fitted three observing seasons and predicted the fourth, repeating the check for every season. Each season’s mean dip came within five minutes of prediction. A stellar eclipse could also keep time this well."],
    ["Check for a previous report","No matching period surfaced in the catalogs we checked, including the 2,550,252 records in the MIT delivered-signal snapshot. Two signals on this target have other periods. Coverage of faint stars varies and a previous report could still exist."]
  ];
  el.innerHTML=`<section class="headline">
    <div><div class="eyebrow">TESS <span> / </span> ${d.name} <span> / </span> Project nickname</div>
    <div class="title namedCandidate"><h1>${escape(notes[d.id].nickname)}</h1>${tag(notes[d.id].type,"amber")}</div>
    <p class="lead">Every four days, the light near this red dwarf fades by about 0.3%. A planet could cause it. Can the observations distinguish a planet from two eclipsing stars?</p></div>
    <div class="pickzone"><span class="key">Explore a target</span>${sub("target","Explore a target",d.id,menu)}</div>
  </section>
  <div class="workspace showcase">
    <div class="pane">
      <section class="panel plotPanel">
        <div class="row padtop"><h2>${icon} Transit profile</h2>${btns("mode",[["all","All visits"],["split","Split visits"],["parity","Odd / even"],["back","Half orbit"]],"all")}</div>
        <div class="legend"><span>Brightness change · ppm</span><div id="chartKey"></div></div>
        <div class="plot" id="chart"></div>
        <div class="chartfooter"><div id="readout" aria-live="polite"></div>${downloadButton("Data")}</div>
        <div class="metrics">
          ${val("Period",fix(d.period,6)," d","Fitted across visits")}
          ${val("Duration",fix(24*d.duration,2)," h","Circular transit fit")}
          ${val("Dimming events",e.all.positive+" / "+e.all.n,"","Original timing")}
          ${val("TESS sectors",e.all.positive_visits+" / "+e.all.visits,"","Average loss positive")}
        </div>
      </section>
      <section class="panel pad models">
        <div class="row"><h2>Which explanation fits?</h2>${btns("fit",[["both","Both"],["planet","Planet"],["pair","Binary"]],"both")}</div>
        <div class="twoFits" id="examples" aria-live="polite"></div>
        <p class="small">The curves include the telescope’s exposure time. The main plot uses six-minute bins and the half-orbit view uses twelve-minute bins. Bars show how much each estimate changes when a sector is left out.</p>
        <details><summary>How close are the two fits?</summary>
        <p class="small">Both examples use the same fitted period. The dark object improves the weighted residual score by 766.1 and the binary by 764.4. The gap is smaller than the roughly six units of scatter in the shifted-time test. Both examples were selected after seeing the observations. These scores cannot give a planet probability.</p></details>
      </section>
      ${d.gaia?'<section class="panel pad gaia" id="gaiaStudy" tabindex="-1" aria-label="Gaia companion search"></section>':""}
      ${d.before?ui.logs(d):""}
      <section class="panel pad">
        <div class="row"><h2>Every measured event</h2><button class="csv" id="eventSave">${download} Events</button></div>
        <p class="hint">A separate measurement used the original timing and learned pixel weights outside the predicted dips. Select a sector to inspect its individual events.</p>
        <div id="sectorGrid"></div>
        <div id="sectorInfo" aria-live="polite"></div>
        <p class="small">Loss in electrons per second. Green bars show dimming. Coral bars show brightening. Times are BTJD. The two reductions use many of the same images and different acceptance criteria.</p>
      </section>
      <section class="panel pad">
        <div class="row"><h2>How the signal survived review</h2><span class="key">TESS</span></div>
        <ol class="timeline">${trail.map(([t,b],i)=>`<li><span>0${i+1}</span><div><h3>${t}</h3><p>${b}</p></div></li>`).join("")}</ol>
        <div class="links">${links.map(([l,url])=>ref(l,url)).join("")}</div>
      </section>
    </div>
    <aside class="pane">
      <section class="panel pad decision">
        <div class="eyebrow"><span class="light"></span> Evidence review</div>
        <h2>What could explain the dip?</h2>
        <p>If a planet crosses this star, it would be roughly <strong>2.7 times Earth’s radius.</strong> A faint binary in the same line of sight can reproduce the dip. The planet’s mass would remain unknown.</p>
        <a href="#tests/forecast" class="goto">Explore model tests <span>→</span></a>
        ${d.gaia?'<a href="#observe/294671640/gaia" class="goto">Test a hidden star <span>↓</span></a>':""}
      </section>
      <section class="panel pad">
        <div class="row"><h2>Which star dims?</h2><span class="key">VISTA · Ks</span></div>
        <div class="skyFrame">
          <canvas width="564" height="564" id="vista" aria-label="Infrared image with the red dwarf at center and a much fainter neighbor to the southwest"></canvas>
          <div class="skyScale">2″</div><div class="skyNorth">↑ N</div>
        </div>
        <div class="skyLabels">${btns("ident",[["A","A · Target"],["B","B · Neighbor"],["C","Hidden star?"]],"A")}</div>
        <div id="where" class="small" aria-live="polite"></div>
        <details><summary>What could the image miss?</summary>
          <p class="small">We added artificial stars to infrared images at 48 angles for each separation. Choose a brightness and move the ring. The counts measure sensitivity on these images.</p>
          <div class="row contrastRow"><label for="contrast" class="key">Relative light</label>${sub("contrast","Relative brightness in Ks",3,d.sky.bands.map((v,i)=>[i,+(100*v).toFixed(2)+"%"]))}</div>
          <input type="range" min="0" max="${d.sky.grid.length-1}" value="6" step="1" id="range" aria-label="Artificial source separation">
          <div id="injection" aria-live="polite"></div>
          <p class="small">The tests use overlapping sky positions. A 2.4% infrared source need not supply 2.4% of the optical light. The tests cannot exclude a closer blend.</p>
        </details>
      </section>
      <section class="panel pad">
        <div class="row"><h2>How the model helped</h2><span class="key">GPT-OSS</span></div>
        <p class="hint">Two trained models combined to rank this signal <strong>${int(r.joint)} of ${int(d.nrank)}</strong>. Lower ranks are better.</p>
        <table class="mini"><thead><tr><th>Method</th><th>Scout</th><th>Forecast</th></tr></thead>
        <tbody>${[["Base GPT-OSS",r.scout_base,r.forecast_base],["Post-trained",r.scout,r.forecast],["ExtraTrees",r.scout_trees,r.forecast_trees]].map(([l,a,b])=>`<tr><td>${l}</td><td>${int(a)}</td><td>${int(b)}</td></tr>`).join("")}</tbody></table>
        <p class="small">Scout looks for a planet-like shape. Forecast predicts whether a dip will repeat. We averaged their ranks, then ranked that average. Signal strength alone placed this target ${int(r.snr)}th.</p>
        <p class="small">The detector found the dip. The models prioritized it. The physical checks used the actual images.</p>
      </section>
      <section class="panel pad">
        <div class="row"><h2>Next predicted dips</h2><button class="csv" id="timingSave">${download} Times</button></div>
        <p class="hint">A resolved observation in two colors could tell the explanations apart. Aim for coverage before and after the 1.8-hour event.</p>
        <dl>${d.windows.slice(0,3).map(v=>`<div><dt>${stamp(v.utc)}</dt><dd>${v.utc.slice(11,16)} UTC</dd></div>`).join("")}</dl>
        <p class="small">Approximate midpoints at Earth’s center. Timing varies by about five minutes across the central 95% of the resampled fits. Visibility depends on location.</p>
        <details><summary>Coordinates and timing model</summary>
          <p class="small">The nickname is local to this project. The star’s catalog identifier is TIC 294671640. Planet status and discovery priority remain open.</p>
          <dl><div><dt>Right ascension</dt><dd>70.633831°</dd></div><div><dt>Declination</dt><dd>−69.802273°</dd></div>
          <div><dt>Epoch</dt><dd>${fix(d.epoch,6)} BTJD</dd></div>
          <div><dt>Period</dt><dd>${fix(d.period,9)} d</dd></div></dl>
          <p class="small">BTJD is BJD in TDB minus 2,457,000. The 384 resamples account for visits and stellar properties. They assume a fixed period and neglect timing changes.</p>
        </details>
      </section>
    </aside>
  </div>
  <section class="panel pad" id="planner"></section>
  <section class="more"><div class="row"><h2>More targets</h2><a href="#rank/kepler">Open archive →</a></div>
    <div class="casegrid">${other.map(x=>`<a class="panel case" href="#observe/${x.id}">${tag(notes[x.id].type,notes[x.id].color)}<h3>${escape(x.name)}</h3><p>${escape(notes[x.id].short)}</p></a>`).join("")}</div></section>`;
  $("#target").onchange=ev=>location.hash="observe/"+ev.target.value;
  let mode="all", fit="both", star="A";
  const labels={all:"TESS",early:"First 22 visits",extra:"Other 21 visits",odd:"Odd cycles",even:"Even cycles",back:"TESS"};
  const palette=["#82ead2","#f5c381","#bba4fe","#c6d6ee"];
  function draw(){
    const plot=$("#chart"), wide=plot.clientWidth, compact=wide<520, height=compact?260:300;
    if(wide<1)return;
    const cols=mode==="split"?["early","extra"]:mode==="parity"?["odd","even"]:[mode];
    const secondary=mode==="back", single=cols.length===1;
    const domain=secondary?[-1300,1300]:single?[-1850,4800]:[-2600,5350];
    const top=14,bottom=height-46,right=wide-12,left=compact?55:64;
    const x=t=>left+(right-left)*(t+1.6)/3.2;
    const y=v=>top+(bottom-top)*(v-domain[0])/(domain[1]-domain[0]);
    const grid=secondary?[-1000,-500,0,500,1000]:single?[-1000,0,1000,2000,3000,4000]:[-2000,0,2000,4000];
    let html=`<svg viewBox="0 0 ${wide} ${height}" role="img" aria-label="Brightness change in parts per million against hours from ${secondary?'half orbit':'the midpoint of the dip'}" tabindex="0">`;
    for(const n of grid)html+=`<path d="M${left} ${y(n)}H${right}" class="gridline ${n===0?'zero':''}"/><text x="${left-8}" y="${y(n)+4}" text-anchor="end">${int(n===0?0:-n)}</text>`;
    for(const n of (compact?[-1.5,-.75,0,.75,1.5]:[-1.5,-1,-.5,0,.5,1,1.5]))html+=`<text x="${x(n)}" y="${bottom+17}" text-anchor="middle">${String(n).replace("-","−")}</text>`;
    html+=`<text x="${(left+right)/2}" y="${height-4}" text-anchor="middle">Hours from ${secondary?"half orbit":"midpoint"}</text>`;
    let legend="";
    cols.forEach((key,i)=>{
      const color=single?palette[3]:palette[i*2];
      legend+=`<span class="legendmark" style="--ink:${color}">${labels[key]}</span>`;
      for(const [t,u,err] of d.series[key]){
        html+=`<path d="M${x(t)} ${y(u-err)}V${y(u+err)}" stroke="${color}" opacity=".57" stroke-width="1.25"/><circle cx="${x(t)}" cy="${y(u)}" r="${compact?2.45:3.4}" fill="${color}" stroke="#111925" stroke-width=".75"/>`;
      }
    });
    if(single){
      for(const [i,name] of [[0,"Planet"],[1,"Binary"]]){
        if(fit!=="both"&&((fit==="planet")!==(i===0)))continue;
        const line=d.templates.map((a,j)=>(j?"L":"M")+x(a[0]).toFixed(1)+" "+y(secondary?(i?a[3]:0):a[i+1]).toFixed(1)).join("");
        html+=`<path d="${line}" stroke="${palette[i]}" stroke-width="${i?2.35:2.85}" fill="none" stroke-linecap="round" ${i?'stroke-dasharray="7 7"':''}/>`;
        legend+=`<span class="legendmark line ${i?'dashes':''}" style="--ink:${palette[i]}">${name}</span>`;
      }
    }
    plot.innerHTML=html+'<path id="cross" stroke="#96a8c6" stroke-dasharray="3 4" visibility="hidden"/></svg><div class="tip" hidden></div>';
    $("#chartKey").innerHTML=legend;
    $("#readout").textContent=({all:int(d.exposures)+" images checked · 6-minute bins",split:"Same fitted period across both sets of visits",parity:"A large difference could point to a stellar eclipse.",back:"Binary prediction "+int(d.secondary[2])+" ppm · measured "+int(d.secondary[0])+" ± "+int(d.secondary[1])+" ppm"})[mode];
    const svg=plot.querySelector("svg"),tip=plot.querySelector(".tip"),cross=$("#cross");
    let idx=Math.floor(d.series[cols[0]].length/2);
    function hover(t){
      const offset=x(t);
      let text=(t>0?"+":"")+fix(t,2)+" h";
      for(const key of cols){
        const [,v,w,m,k]=d.series[key].reduce((a,b)=>Math.abs(a[0]-t)<Math.abs(b[0]-t)?a:b);
        text+="\n"+labels[key]+"   "+int(-v)+" ± "+int(w);
        if(single)text+=" ppm\n"+int(k)+" exposures · "+m+" sectors";
      }
      tip.textContent=text;tip.hidden=false;
      tip.style.left=Math.max(0,Math.min(wide-tip.offsetWidth,offset>wide*.55?offset-tip.offsetWidth-12:offset+12))+"px";
      cross.setAttribute("d","M"+offset+" "+top+"V"+bottom);cross.setAttribute("visibility","visible");
    }
    svg.onpointermove=ev=>{
      const t=3.2*(ev.clientX-svg.getBoundingClientRect().left-left)/(right-left)-1.6;
      idx=d.series[cols[0]].reduce((a,b,i,v)=>Math.abs(v[a][0]-t)<Math.abs(b[0]-t)?a:i,0);
      hover(d.series[cols[0]][idx][0]);
    };
    svg.onpointerleave=svg.onblur=()=>{cross.setAttribute("visibility","hidden");tip.hidden=true};
    svg.onkeydown=ev=>{
      if(!["ArrowLeft","ArrowRight"].includes(ev.key))return;
      ev.preventDefault();idx=Math.min(d.series[cols[0]].length-1,Math.max(0,idx+(ev.key==="ArrowLeft"?-1:1)));
      hover(d.series[cols[0]][idx][0]);
    };
  }
  function choice(){
    const a=`<div><div class="key mint">Planet hypothesis</div><h3>One dark object</h3><p>A circular orbit fits a planet with a radius 2.66 times Earth’s. The independent pixel extraction gives ${fix(d.radius,2)} Earth radii.</p></div>`;
    const b=`<div><div class="key amber">Binary hypothesis</div><h3>Two unresolved stars</h3><p>A pair contributing 7.1% of the light can mimic the dip. The other eclipse would be only 190 ppm deep. We have no direct detection of this pair.</p></div>`;
    const extra=fit==="planet"?`<p>Across 384 resampled fits, the middle 95% of the radius estimates span ${fix(d.radiusRange[0],2)}–${fix(d.radiusRange[4],2)} Earth radii. Using a different estimate of the star’s size raises the fitted radius to roughly 3.1. Hidden light could change both values.</p>`:`<p>This example has two stars of 0.55 and 0.085 solar masses. The predicted second eclipse fits the uncertainty in the observed 134 ± 110 ppm. A measurement in two colors could reveal a stronger blue dip.</p>`;
    $("#examples").innerHTML=fit==="both"?a+b:(fit==="planet"?a:b)+extra;
  }
  $all("[data-mode]").forEach(b=>b.onclick=()=>{mode=b.dataset.mode;activate("mode",mode);draw()});
  $all("[data-fit]").forEach(b=>b.onclick=()=>{
    fit=b.dataset.fit;activate("fit",fit);
    if(mode==="split"||mode==="parity"){mode="all";activate("mode",mode)}
    choice();draw();
  });
  const skies={A:"The bright center marks TIC 294671640. The pattern of lost light across TESS pixels favors this position over the cataloged neighbor. The image combines "+d.sky.visits+" infrared visits, all outside transit.",
    B:"TIC 677962174 lies 5.47 arcseconds away. A deep eclipse there could supply the lost light, but the TESS pixel pattern fits worse. Together these stars span about a quarter of one TESS pixel.",
    C:"A star hidden in the central glare could still eclipse. The ring marks the separation used for the artificial-star test below. No unseen source is plotted as a detection."};
  function showField(){
    const grid=d.sky.grid[Number($("#range").value)], idx=Number($("#contrast").value);
    const canvas=$("#vista"), ctx=canvas.getContext("2d");
    const scale=canvas.width/141;
    const tile=document.createElement("canvas");tile.width=141;tile.height=141;
    const paint=tile.getContext("2d"),im=paint.createImageData(141,141);
    d.sky.image.flat().forEach((v,i)=>{
      const lum=v/255;
      const t=Math.max(0,lum-.105)/.895;
      const color=[10+245*t**1.05,17+237*t**.8,29+220*t**.64,255];
      im.data.set(color,4*i);
    });
    paint.putImageData(im,0,0);ctx.drawImage(tile,0,0,canvas.width,canvas.height);
    function ring(x,y,r,label,color,active){
      x=(70.5-10*x)*scale;y=(70.5-10*y)*scale;
      ctx.beginPath();ctx.arc(x,y,r*scale,0,2*Math.PI);
      ctx.strokeStyle=color;ctx.lineWidth=active?3:2;
      ctx.setLineDash(active?[]:[7,7]);ctx.stroke();ctx.setLineDash([]);
      ctx.font="bold 23px monospace";ctx.fillStyle=color;
      ctx.fillText(label,x+r*scale+8,y-8);
    }
    ring(0,0,10,"A",palette[0],star==="A");
    ring(d.sky.B.east,d.sky.B.north,6.3,"B",palette[1],star==="B");
    if(star==="C")ring(0,0,grid[0]*10,"",palette[2],true);
    $("#where").textContent=skies[star];
    $("#range").setAttribute("aria-valuetext",grid[0]+" arcseconds");
    $("#injection").innerHTML=`<div class="key">Recovery at ${fix(grid[0],2)}″</div><dl><div><dt>Raw contrast test</dt><dd>${grid[1][idx]} / 48</dd></div><div><dt>Reference stars subtracted</dt><dd>${grid[2][idx]} / 48</dd></div></dl>`;
  }
  function selectStar(id){
    star=id;activate("ident",star);
    $("#vista").closest("section").querySelector("details").open=id==="C";
    showField();
  }
  $all("[data-ident]").forEach(b=>b.onclick=()=>selectStar(b.dataset.ident));
  $("#range").oninput=$("#contrast").onchange=()=>selectStar("C");
  function inspect(s){
    const events=d.events.filter(a=>a[0]===s);
    activate("sector",String(s));
    const pos=events.filter(a=>a[2]>0).length;
    const mean=events.reduce((a,b)=>a+b[2],0)/events.length;
    $("#sectorInfo").innerHTML=`<div class="row"><h3>Sector ${s} · ${pos} of ${events.length} dimmed</h3><span class="key">Mean loss ${fix(mean,2)} e⁻/s</span></div>
      <div class="events">${events.map(([,cycle,v])=>`<div class="barrow"><span>${fix(d.first.epoch+cycle*d.first.period,3)}</span><div class="track"><i style="left:${47+Math.min(0,v*8.6)}%;width:${Math.abs(v)*8.6}%" class="${v<0?"negative":""}"></i></div><b>${fix(v,2)}</b></div>`).join("")}</div>`;
  }
  const sectors=Array.from(new Set(d.events.map(a=>a[0]))).sort((a,b)=>a-b);
  $("#sectorGrid").innerHTML=sectors.map(s=>`<button data-sector="${s}" aria-label="Sector ${s}" title="Sector ${s}">${s}</button>`).join("");
  $all("[data-sector]").forEach(b=>b.onclick=()=>inspect(Number(b.dataset.sector)));
  $("#eventSave").onclick=()=>save(d.id+"-events.csv",[["sector","cycle","lost_electrons_per_s","error_electrons_per_s","predicted_btjd"],...d.events.map(a=>[...a,d.first.epoch+a[1]*d.first.period])]);
  $("#timingSave").onclick=()=>save(d.id+"-predictions.csv",[["cycle","mid_btjd","mid_utc","lower_offset_min","upper_offset_min"],...d.windows.map(a=>[a.cycle,a.btjd,a.utc,...a.range])]);
  $("#csv").onclick=()=>save(d.id+"-profiles.csv",[["series","relative_hours","loss_ppm","sector_jackknife_ppm","sectors","exposures"],
     ...Object.entries(d.series).flatMap(([k,arr])=>arr.map(a=>[k,...a])),
     ...d.templates.flatMap(([t,p,b,s])=>[["planet",t,p,"","",""],["binary",t,b,"","",""],["binary_half",t,s,"","",""]])]);
  if(d.before){
    ui.displayLog(d,"after");
    $all("[data-stage]").forEach(b=>b.onclick=()=>{activate("stage",b.dataset.stage);ui.displayLog(d,b.dataset.stage)});
    $("#records").closest("section").insertAdjacentHTML("beforeend",'<p class="small">The initial radius comes from a simple depth conversion. The review flags how poorly the first light curve resolves ingress. The separate physical fits above illustrate possible explanations.</p><a class="goto" href="#tests/reader">See all 257 reviews <span>→</span></a>');
  }
  draw();choice();showField();inspect(sectors[0]);
  if(d.gaia)window.gaiaView(d.gaia,ui);
  if(d.planning)window.observationPlan(d,ui);
  return draw;
};

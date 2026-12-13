// Response to a second light profile, projected through the real Gaia scan directions.
window.gaiaView=function(g,ui){
  "use strict";
  const {$,$all,btns,activate,save,ref,download}=ui;
  const panel=$("#gaiaStudy"), limit=g.comparison.at(-1), deg=Math.PI/180;
  const arcs=v=>(v/1000).toFixed(3)+"″", num=v=>v.toFixed(1);
  const position=(r,a)=>[-r*Math.sin(a*deg),-r*Math.cos(a*deg)];
  const cells=g.radii.flatMap((r,i)=>g.angles.map((a,j)=>({r,a,i,j})));
  const shortLink="https://github.com/mat092011/halo/blob/planet-hunter/competition/planet/search/GAIA.md";
  const doc="https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/sec_dm_astrometry/ssec_dm_epoch_image.html";
  const colors=[[0,[14,25,48]],[8,[35,70,113]],[20,[48,142,163]],[34.5,[119,226,194]],[70,[245,195,114]],[180,[255,127,99]],[420,[255,233,200]]];
  function color(v){
    if(v==null)return "#060c14";
    if(v<=0)return "rgb("+colors[0][1].join(",")+")";
    const k=colors.findIndex(([a])=>v<=a);
    if(k<0)return "#fff9ec";
    const [a,c]=colors[k-1], [b,d]=colors[k];
    return "rgb("+c.map((x,j)=>Math.round(x+(d[j]-x)*(v-a)/(b-a))).join(",")+")";
  }
  function sector(cell){
    const lower=(cell.r-12.5)*.298,upper=(cell.r+12.5)*.298;
    const A=position(lower,cell.a-5), B=position(upper,cell.a-5);
    const C=position(upper,cell.a+5), D=position(lower,cell.a+5);
    return `M${A} L${B} A${upper},${upper} 0 0 0 ${C} L${D} A${lower},${lower} 0 0 1 ${A}Z`;
  }
  const axes=[100,200,300,400].map(v=>`<circle r="${v*.298}" fill="none" stroke="#aad0f1" stroke-dasharray="2 4" opacity=".34"/>`).join("");
  panel.innerHTML=`<div class="row gaiaTop"><h2>Could a second star hide here?</h2>
      ${btns("scanview",[["star","Target"],["add","Add a star"],["pair","Known pairs"]],"star")}</div>
    <p class="hint">Gaia scanned the field from different angles. A second star should leave extra light in a consistent sky position. Brighter cells show a stronger response to a second star. Compare the target with a simulation and two known pairs.</p>
    <div class="gaiaBody">
      <div class="gaiaLeft">
        <svg id="scanChart" viewBox="0 0 336 332" tabindex="0" role="img" aria-label="Scores at 540 sky positions. Use the arrow keys to inspect angle and distance.">
          <g transform="translate(168,162)">
            <g id="scanCells">${cells.map((c,i)=>`<path d="${sector(c)}" data-index="${i}" stroke="#0a1220" stroke-width=".58"/>`).join("")}</g>
            <g pointer-events="none">${axes}
              <circle r="3" fill="#e1fff6"/>
              <path d="M-9 0H-5M9 0H5M0 -9V-5M0 9V5" stroke="#e1fff6"/>
              <path d="M-144 0H-139M144 0H139M0 -144V-139M0 144V139" stroke="#b3cde4"/>
              <text y="-147">N</text><text x="-153" y="4">E</text><text x="153" y="4">W</text>
              <text y="158">0.45″ outer ring</text><g id="scanMarkers"></g>
              <path id="scanHover" fill="none" stroke="#fff" stroke-width="1.3" opacity="0"/>
            </g>
          </g>
        </svg>
        <div class="scanLegend"><span>≤0</span><i></i><span>34.5</span><i></i><span>420+</span></div>
        <div id="scanRead" aria-live="polite"></div>
      </div>
      <div class="gaiaRight">
        <div id="scanTools" hidden>
          <div class="row"><label for="scanFlux" class="key">Added light</label>
            <select id="scanFlux"><option value="0.02">2%</option><option value="0.05">5%</option><option value="0.1" selected>10%</option></select>
          </div>
          <div class="row"><label class="key" for="scanRadius">Separation</label><output id="scanSep" for="scanRadius"></output></div>
          <input type="range" min="0" step="1" max="${g.radii.length-1}" value="8" id="scanRadius">
        </div>
        <div id="pairTools" hidden>${btns("scanpair",[["0","Located"],["1","Missed position"]],"0")}</div>
        <div id="scanInfo" aria-live="polite"></div>
        <button id="saveMap" class="csv">${download} Response map</button>
      </div>
    </div>
    <details><summary>How reliable is this check?</summary>
      <p class="small">The map shows a fit score for a companion at each position. The central white dot is the primary. A diamond marks the highest score. A dashed circle marks an added or cataloged star. Dark cells on a known pair can indicate too little coverage. The scale is nonlinear. The scores have no probability interpretation.</p>
      <p class="small">We used 24 nearby stars to estimate a typical image profile and 64 others to set a comparison level. Six real pairs exceeded that level. We found the correct position within 0.060″ in four of them. One target in the comparison is part of a crowded group.</p>
      <p class="small">The slider uses a fixed profile and sampling. In a separate test, the added stars had a different color, apparent motion, noise and centering. At 10% extra light, all 96 trials stood out. Only 78 landed within 0.060″ of the true position. Trials reuse data. The test does not simulate which observations Gaia would have recorded in a different sky.</p>
      <p class="small">One Gaia position measurement fell inside a predicted dip. Its offset was small compared with the scatter between scans. The image test uses all usable scan directions, regardless of orbital phase. Data from ESA/Gaia/DPAC. The response maps and added stars are our analysis.</p>
      <div class="links">${ref("Gaia image data",doc)}${ref("Method and limitations",shortLink)}</div>
    </details>`;
  const paths=$all("#scanCells path"), svg=$("#scanChart");
  let mode="star",pairID=0,values=g.scores,focus=0,peak=0,truth=null;
  function show(k,highlight){
    focus=k;
    const {r,a}=cells[k], v=values[k];
    $("#scanHover").setAttribute("d",sector(cells[k]));
    $("#scanHover").setAttribute("opacity",highlight?"1":"0");
    $("#scanRead").textContent=arcs(r)+"  ·  "+a+"°  ·  "+(v==null?"Too few scans":"Score "+num(v));
  }
  function draw(){
    const add=mode==="add",pair=mode==="pair",ctrl=g.controls[pairID];
    const j=Number($("#scanRadius").value), ratio=$("#scanFlux").value;
    $("#scanTools").hidden=!add;
    $("#pairTools").hidden=!pair;
    $("#scanSep").textContent=arcs(g.radii[j]);
    $("#scanRadius").setAttribute("aria-valuetext",arcs(g.radii[j])+" separation");
    values=add?g.injections[ratio][j]:pair?ctrl.scores:g.scores;
    peak=values.reduce((best,v,i)=>v!=null&&(values[best]==null||v>values[best])?i:best,0);
    const best=cells[peak], max=values[peak];
    paths.forEach((p,i)=>p.setAttribute("fill",color(values[i])));
    const [dx,dy]=position(best.r,best.a);
    truth=add?position(g.radii[j],g.bearing):pair?ctrl.truth.map(x=>-x):null;
    const distance=truth?Math.hypot(dx-truth[0],dy-truth[1]):0;
    const recovered=truth&&distance<=60&&max>limit;
    $("#scanMarkers").innerHTML=`<g transform="translate(${dx*.298} ${dy*.298})"><path d="M0 -6L6 0L0 6L-6 0Z" fill="#081725" stroke="#fff" stroke-width="2"/></g>`+
      (truth?`<circle cx="${truth[0]*.298}" cy="${truth[1]*.298}" r="11" fill="none" stroke="#fff" stroke-width="2" stroke-dasharray="4 3"/>`:"");
    const high=g.comparison.filter(v=>v>=max).length;
    const hits=g.stress[ratio];
    let content;
    if(add){
      content=`<p>${g.recoveries[ratio][j]} of ${g.angles.length} directions recovered at this distance. The map shows one added star at ${g.bearing}°, with ${Math.round(100*ratio)}% of the primary’s light.</p>
         <p>With a different color, motion and noise, we located ${hits.recovered} of ${hits.tested} across all tested distances.</p>`;
    }else if(pair){
      content=`<p>The peak is ${arcs(distance)} from the known companion. We used ${ctrl.scans} scans. A strong response can point to the wrong position.</p>
        <p class="gaiaID">Gaia DR4 primary<br>${ctrl.source}</p>`;
    }else{
      content=`<p>${high} of ${g.comparison.length} comparison stars scored at least this high. We used ${g.windows} detector windows from ${g.scans} of ${g.total} Gaia visits.</p>
        <p>The example eclipsing pair would add about 10% in Gaia’s band. Try adding that much light. A fainter star or one closer than 0.10″ could escape this check.</p>`;
    }
    const heading=mode==="star"?"No distinct companion":recovered?"Companion located":max>limit?"Strong signal, wrong position":"Below comparison level";
    $("#scanInfo").innerHTML=`<div class="key">${pair?"Real pair":add?"Simulation":"Gaia DR4 · Target"}</div><h3>${heading}</h3>
      <dl><div><dt>Peak score</dt><dd>${num(max)}</dd></div><div><dt>Highest control</dt><dd>${num(limit)}</dd></div></dl>${content}`;
    show(peak,false);
  }
  $all("[data-scanview]").forEach(b=>b.onclick=()=>{mode=b.dataset.scanview;activate("scanview",mode);draw()});
  $all("[data-scanpair]").forEach(b=>b.onclick=()=>{pairID=Number(b.dataset.scanpair);activate("scanpair",b.dataset.scanpair);draw()});
  $("#scanRadius").oninput=$("#scanFlux").onchange=draw;
  svg.onpointermove=svg.onclick=e=>{if(e.target.dataset.index!=null)show(Number(e.target.dataset.index),true)};
  svg.onblur=svg.onpointerleave=()=>show(peak,false);
  svg.onkeydown=e=>{
    const v=["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].indexOf(e.key);
    if(v<0)return;
    e.preventDefault();
    let {i,j}=cells[focus];
    if(v<2)j=(j+(v===0?1:-1)+g.angles.length)%g.angles.length;
    else i=Math.max(0,Math.min(i+(v===2?1:-1),g.radii.length-1));
    show(i*g.angles.length+j,true);
  };
  $("#saveMap").onclick=()=>{
    const source=mode==="pair"?g.controls[pairID].source:"4655020799648691328";
    save("gaia-"+mode+"-"+source+".csv",[
      ["scenario","gaia_dr4_id","separation_mas","bearing_deg_east_of_north","score","control_max","known_east_mas","known_north_mas","added_flux_ratio"],
      ...cells.map((c,k)=>[mode,source,c.r,c.a,values[k]??"",limit,truth?-truth[0]:"",truth?-truth[1]:"",mode==="add"?$("#scanFlux").value:""])
    ]);
  };
  draw();
};

// The bundled ITRS rays let a reader try any site without a network or location request.
window.observationPlan=function(d,ui){
  "use strict";
  const {sub,save,ref,$,download}=ui;
  const {windows,planning}=d, {events,rings,minutes}=planning, rad=Math.PI/180;
  const sites=[["Rapa Nui, Chile",-27.1,-109.35],["Tahiti, French Polynesia",-17.55,-149.56],
    ["Punta Arenas, Chile",-53.16,-70.91],["Cerro Tololo, Chile",-30.1674,-70.8047],
    ["Mount John, New Zealand",-43.9867,170.465],["Siding Spring, Australia",-31.2731,149.071]];
  function date(v){
    return new Date(v.utc).toLocaleString("en-GB",{month:"short",day:"numeric",year:"numeric",timeZone:"UTC"});
  }
  function iso(v,m){return new Date(Date.parse(v.utc)+60000*m).toISOString().slice(0,19)+"Z"}
  function time(v,m=0){return iso(v,m).slice(11,16)}
  $("#planner").innerHTML=`
    <div class="row"><h2>Where could we see the next dip?</h2><button class="csv" id="planSave">${download} Visibility</button></div>
    <p class="hint">At this period, each dip starts about ten minutes earlier on the clock than the last. Explore where a telescope could follow the predicted dip with time to measure the star before and after.</p>
    <div class="planGrid">
      <div>
        <div class="row mapTitle"><label class="key" for="when">Predicted midpoint</label>
        ${sub("when","Predicted midpoint UTC",0,windows.map((w,j)=>[j,date(w)+" · "+time(w)+" UTC"]))}</div>
        <canvas id="earth" width="1080" height="540" aria-label="Pacific-centered world map of visibility over the full observing window. Use the site selector or enter coordinates for an accessible numerical result."></canvas>
        <div class="mapLegend"><span>Full window</span><span>Dark, target low</span><span>Sun above −18°</span></div>
        <p class="small">Select a point on the map or enter coordinates. Small islands may be missing at this scale. The ring marks the selected location.</p>
      </div>
      <div class="siteData">
        <label class="key" for="place">Location</label>
        ${sub("place","Example observing locations",0,[...sites.map(([name],j)=>[j,name]),["custom","Custom coordinates"]])}
        <div class="coords"><label>Latitude<input aria-label="Latitude north in degrees" min="-90" max="90" type="number" step="any" id="latitude" required></label>
        <label>Longitude<input aria-label="Longitude east in degrees" min="-180" max="180" type="number" step="any" id="longitude" required></label></div>
        <p class="small">Use negative degrees for south and west.</p>
        <div id="viewSite" aria-live="polite"></div>
        <button id="firstFit" class="goto"></button>
      </div>
    </div>
    <details><summary>How to read this map</summary>
      <p class="small">A green area has the Sun at least 18° below the horizon and the target at least 30° above it throughout the sampled window. We check every 15 minutes from 105 minutes before to 105 minutes after the predicted center. For the fitted 108-minute event that leaves about 51 minutes on each side. Moon angle and illumination are approximate at the midpoint. They do not enter the color test.</p>
      <p class="small">Predictions assume a steady orbit. The interval shown is the middle 95% of 384 resampled fits. Times are approximate at Earth’s center in UTC. Locations are geometric examples. No telescope availability, sky quality, terrain or weather is implied. Confirm with a current local ephemeris before observing.</p>
      <div class="links">${ref("Natural Earth land","https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/")}${ref("Site coordinates","https://lco.global/education/activities/preparing-an-observation-request-on-lco/")}${ref("Mount John","https://www.canterbury.ac.nz/research/infrastructure/field-stations/mt-john-observatory/research-at-the-observatory")}${ref("Astropy ITRS","https://docs.astropy.org/en/stable/api/astropy.coordinates.ITRS.html")}</div>
    </details>`;
  const map=$("#earth"),ctx=map.getContext("2d"),lat=$("#latitude"),lon=$("#longitude"),when=$("#when");
  const place=$("#place"), fit=$("#firstFit"),status=$("#viewSite"), csv=$("#planSave");
  const bg=document.createElement("canvas");
  bg.width=map.width;bg.height=map.height;
  let previous=-1,rows=[];
  function angles(ray,x,y,z){
    let h=1,s=-1;
    for(const a of ray){
      h=Math.min(h,a[0]*x+a[1]*y+a[2]*z);
      s=Math.max(s,a[3]*x+a[4]*y+a[5]*z);
    }
    return [h,s,h>=0.5 && s<=-Math.sin(18*rad)];
  }
  function backdrop(i){
    if(previous===i)return;
    const c=bg.getContext("2d"), w=bg.width,h=bg.height;
    const grid=document.createElement("canvas");grid.width=540;grid.height=270;
    const g=grid.getContext("2d"), pixels=g.createImageData(540,270), rays=events[i].rays;
    const col=Array.from({length:540},(_,x)=>[Math.cos((x+.5)*rad/1.5),Math.sin((x+.5)*rad/1.5)]);
    for(let y=0;y<270;y++){
      const angle=(90-(y+.5)/1.5)*rad, cr=Math.cos(angle),z=Math.sin(angle);
      for(let x=0;x<540;x++){
        const [,s,yes]=angles(rays,cr*col[x][0],cr*col[x][1],z);
        const index=4*(y*540+x);
        pixels.data.set(yes?[29,126,112,255]:s<=-Math.sin(18*rad)?[34,54,86,255]:[18,27,42,255],index);
      }
    }
    g.putImageData(pixels,0,0);c.drawImage(grid,0,0,w,h);
    c.lineWidth=1;c.strokeStyle="#b9d1f022";c.beginPath();
    for(let x=0;x<=w;x+=90){c.moveTo(x,0);c.lineTo(x,h)}
    for(let y=0;y<=h;y+=90){c.moveTo(0,y);c.lineTo(w,y)}
    c.stroke();c.lineWidth=1.35;c.fillStyle="#d6e8ff20";c.strokeStyle="#c7ddff99";
    for(const offset of [0,360])for(const a of rings){
      c.beginPath();for(let j=0;j<a.length;j+=2)c.lineTo((a[j]+offset)*3,(90-a[j+1])*3);
      c.closePath();c.fill();c.stroke();
    }
    previous=i;
  }
  const altitude=sin=>Math.asin(Math.max(-1,Math.min(1,sin)))/rad;
  const num=a=>a.toFixed(1)+"°";
  const line=(k,v)=>`<div><dt>${k}</dt><dd>${v}</dd></div>`;
  function show(){
    const i=+when.value,w=windows[i],e=events[i];
    backdrop(i);ctx.drawImage(bg,0,0);
    if(!lat.validity.valid||!lon.validity.valid){
      status.textContent="Enter a latitude from −90 to 90 and a longitude from −180 to 180.";
      fit.hidden=csv.disabled=true;return;
    }
    csv.disabled=false;
    const a=+lat.value,b=+lon.value,cr=Math.cos(a*rad);
    const x=cr*Math.cos(b*rad),y=cr*Math.sin(b*rad),z=Math.sin(a*rad);
    const cx=((b+360)%360)*3,cy=(90-a)*3;
    for(const dx of [-1080,0,1080]){
      ctx.beginPath();ctx.arc(cx+dx,cy,14,0,2*Math.PI);
      ctx.lineWidth=10;ctx.strokeStyle="#0b101b";ctx.stroke();
      ctx.lineWidth=5;ctx.strokeStyle="#ffe19f";ctx.stroke();
      ctx.beginPath();ctx.arc(cx+dx,cy,5,0,2*Math.PI);ctx.fillStyle="#ffe19f";ctx.fill();
    }
    rows=events.map((evt,j)=>{
      const [h,s,ok]=angles(evt.rays,x,y,z),q=windows[j];
      return [a,b,q.cycle,q.utc,iso(q,-minutes),iso(q,minutes),altitude(h).toFixed(2),altitude(s).toFixed(2),evt.moonAngle,evt.illumination,...q.range,Number(ok)];
    });
    const good=rows.filter(q=>q.at(-1)),r=rows[i],ok=r.at(-1);
    const msg=ok?"Full window visible":(+r[7]>-18?"Too bright for the full window":"Star too low for the full window");
    status.innerHTML=`<h3 class="${ok?"mint":"amber"}">${msg}</h3>
      <dl>${line("Coverage · UTC",(r[4].slice(0,10)===r[5].slice(0,10)?"":"−1d ")+time(w,-minutes)+"–"+time(w,minutes))}${line("Lowest star altitude",num(+r[6]))}${line("Highest Sun altitude",num(+r[7]))}
      ${line("Moon distance",num(e.moonAngle))}${line("Moon illuminated",e.illumination+"%")}
      ${line("Timing range",w.range[0].toFixed(1)+" / +"+w.range[1].toFixed(1)+" min")}</dl>
      <p class="small">${good.length} of ${windows.length} windows meet both limits here.</p>`;
    const next=rows.findIndex((q,j)=>j>i&&q.at(-1)),k=next<0?rows.findIndex(q=>q.at(-1)):next;
    fit.hidden=k<0||k===i;
    if(!fit.hidden){fit.innerText=(next>=0?"Next":"First")+" match · "+date(windows[k])+" →";fit.onclick=()=>{when.value=String(k);show()}}
  }
  function set(a,b){lat.value=a;lon.value=b;show()}
  map.onclick=ev=>{
    const rect=map.getBoundingClientRect();
    const a=90-180*(ev.clientY-rect.top)/rect.height, b=360*(ev.clientX-rect.left)/rect.width;
    place.value="custom";set(a.toFixed(2),(b>180?b-360:b).toFixed(2));
  };
  place.onchange=()=>{if(place.value!=="custom")set(...sites[+place.value].slice(1))};
  lat.oninput=lon.oninput=()=>{place.value="custom";show()};
  when.onchange=show;
  csv.onclick=()=>save(d.id+"-visibility.csv",[["latitude","longitude","cycle","mid_utc","start_utc","end_utc","min_alt_deg","max_sun_deg","moon_distance_deg","moon_lit_pct","lo_minutes","hi_minutes","full_window"],...rows]);
  set(...sites[0].slice(1));
};

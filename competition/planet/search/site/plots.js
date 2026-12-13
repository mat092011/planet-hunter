// Charts are computed directly from bundled observations and sealed rankings.
window.PLOTS = (() => {
  const num = x => Math.round(x).toLocaleString("en-US").replace("-", "−");
  const path = a => a.map(([x,y],i) => (i ? "L" : "M")+x.toFixed(2)+" "+y.toFixed(2)).join("");
  const cr = (x,y,r,cls) => '<circle class="'+cls+'" cx="'+x.toFixed(2)+'" cy="'+y.toFixed(2)+'" r="'+r+'"/>';
  function tick(span) {
    const raw = Math.max(.001, span/5), scale = 10 ** Math.floor(Math.log10(raw));
    return [1,2,2.5,4,5,8,10].find(v=>v*scale>=raw)*scale;
  }
  function timeTicks(low,high,n=5) {
    const dt=(high-low)/n;
    return Array.from({length:n+1},(_,i)=>+(low+i*dt).toFixed(3));
  }
  function cursor(host,columns,top,bottom) {
    const s=host.querySelector("svg"),line=host.querySelector(".pointer"),tip=host.querySelector(".tip");
    if (!columns.length) return;
    let i=0;
    function inspect(idx) {
      i=Math.max(0,Math.min(idx,columns.length-1));
      const [x,label]=columns[i];
      line.setAttribute("d","M"+x+" "+top+"V"+bottom);
      line.style.opacity="1";
      tip.hidden=false;
      tip.textContent=label;
      const left=x/s.viewBox.baseVal.width*host.clientWidth;
      tip.style.left=Math.max(0,Math.min(host.clientWidth-tip.offsetWidth,left+(x/s.viewBox.baseVal.width>.6?-tip.offsetWidth-9:9)))+"px";
    }
    function hide(){tip.hidden=true;line.style.opacity="0"}
    s.onpointermove=s.onclick=e=>{
      const r=s.getBoundingClientRect();
      const p=(e.clientX-r.left)/r.width*s.viewBox.baseVal.width;
      const j=columns.reduce((m,col,k)=>Math.abs(col[0]-p)<Math.abs(columns[m][0]-p)?k:m,0);
      inspect(j);
    };
    s.onpointerleave=s.onblur=hide;
    s.onkeydown=e=>{
      if(e.key==="ArrowLeft"||e.key==="ArrowRight"){
        e.preventDefault();inspect(i+(e.key==="ArrowLeft"?-1:1));
      }else if(e.key==="Escape")hide();
    };
  }
  function render(host,d,mode) {
    const width=Math.max(258,Math.floor(host.clientWidth)), height=width<500?255:292;
    const left=width<500?44:62, right=width-20, top=17, bottom=height-45;
    const raw=mode==="time";
    const bound=d.extent*d.duration*24;
    let t0=raw?d.light[0][0]:-bound;
    let t1=raw?d.light[d.light.length-1][0]:bound;
    const x=t=>left+(right-left)*(t-t0)/(t1-t0);
    const series=mode==="both"?["search","held"]:raw?["time"]:[mode];
    const vals=series.flatMap(k=>(raw?d.light.map(p=>p[1]):d[k].map(p=>p[0]))).filter(Number.isFinite);
    vals.push(0);
    let low=Math.min(...vals),high=Math.max(...vals);
    const step=tick(high-low);
    low=Math.floor((low-.10*step)/step)*step;
    high=Math.ceil((high+.10*step)/step)*step;
    const y=v=>bottom-(v-low)/(high-low)*(bottom-top);
    const bands=raw?[]:[[-.5*d.duration*24,.5*d.duration*24]];
    if(raw){
      let start=d.epoch+d.period*Math.ceil((t0-d.epoch)/d.period);
      for(let t=start;t<t1;t+=d.period)bands.push([Math.max(t0,t-d.duration/2),Math.min(t1,t+d.duration/2)]);
    }
    const label=raw?d.lightTitle+" · "+d.lightUnit:(d.hosts?"Hours from fitted center":"Hours from predicted center");
    let parts=['<title>Relative brightness in parts per million. '+label+'. Use arrow keys for values.</title>'];
    for(let i=low;i<=high+.001;i+=step){
      parts.push('<path class="gridline '+(Math.abs(i)<.001?"zero":"")+'" d="M'+left+' '+y(i)+'H'+right+'"/>');
      parts.push('<text x="'+(left-10)+'" y="'+(y(i)+4)+'" text-anchor="end">'+num(i)+'</text>');
    }
    const ticks=raw?timeTicks(t0,t1,width<500?3:5):timeTicks(-bound,bound,width<560?4:6);
    for(const t of ticks) {
      const shown=raw?Math.round(t):Number(t.toFixed(bound<2?2:1));
      parts.push('<text x="'+x(t)+'" y="'+(bottom+19)+'" text-anchor="middle">'+(shown>0&&!raw?"+":"")+shown+'</text>');
    }
    parts.push('<text x="'+((left+right)/2)+'" y="'+(height-2)+'" text-anchor="middle">'+label+'</text>');
    for(const [a,b] of bands){
      parts.push('<rect class="expected" x="'+x(a)+'" width="'+(x(b)-x(a))+'" y="'+top+'" height="'+(bottom-top)+'"/>');
      if(!raw)parts.push('<path class="bracket" d="M'+x(a)+' '+top+'V'+bottom+' M'+x(b)+' '+top+'V'+bottom+'"/>');
    }
    let columns=[];
    if(raw){
      // Use all samples. One path keeps rendering fast for long visits.
      const segments=[];
      for(const [t,f] of d.light){
        const px=x(t),py=y(f);
        segments.push("M"+px.toFixed(1)+" "+py.toFixed(1)+"h.1");
        columns.push([px,t.toFixed(4)+" "+d.lightUnit+"\n"+num(f)+" ppm"]);
      }
      parts.push('<path class="speck" d="'+segments.join("")+'"/>');
    } else {
      const n=d.search.length, radius=n>70?2.1:width<440?2.6:3.6;
      for(let i=0;i<n;i++){
        const t=t0+(t1-t0)*(i+.5)/n;
        let label=t.toFixed(2)+" h";
        for(const k of series){
          const [f,c]=d[k][i];
          label+="\n"+(d.hosts?(k==="search"?"QLP     ":"Images  "):(k==="search"?"Search  ":"Check   "))+(f==null?"Gap":num(f)+" ppm · "+num(c)+" samples");
        }
        columns.push([x(t),label]);
      }
      for(const k of series){
        let run=[],marks=[];
        const line=()=>{if(run.length>1)parts.push('<path class="trace '+k+'" d="'+path(run)+'"/>');run=[]};
        d[k].forEach(([f,c],i)=>{
          if(f==null||!c){line();return}
          const px=columns[i][0],py=y(f);
          run.push([px,py]);marks.push(cr(px,py,radius,"point "+k));
        });
        line();parts.push(marks.join(""));
      }
    }
    host.innerHTML='<svg tabindex="0" role="img" aria-label="Brightness profile for '+d.name+'" viewBox="0 0 '+width+' '+height+'">'+parts.join("")+'<path class="pointer"/></svg><div class="tip" hidden></div>';
    cursor(host,columns,top,bottom);
  }
  function detector(canvas,map,difference){
    const c=canvas.getContext("2d");
    const a=map[difference?"diff":"field"], vals=a.flat(),hi=Math.max(...vals),lo=Math.min(...vals);
    const w=canvas.width/a[0].length,h=canvas.height/a.length;
    a.forEach((row,j)=>row.forEach((f,i)=>{
      const scale=difference?Math.abs(f)/Math.max(Math.abs(hi),Math.abs(lo)):(f-lo)/(hi-lo);
      const v=difference?Math.pow(scale,.78):Math.asinh(28*scale)/Math.asinh(28);
      const rgb=difference&&f<0?[244,138,121]:difference?[78,228,201]:[198,219,255];
      const k=difference?1:v;
      c.fillStyle="rgb("+rgb.map((col,i)=>Math.round([17,26,43][i]*(1-v)+v*col+(v>.8?24*k:0))).join(",")+")";
      c.fillRect(i*w,(a.length-j-1)*h,w-.9,h-.9);
    }));
    const x=(map.center[0]+.5)*w,y=(a.length-map.center[1]-.5)*h;
    c.lineWidth=2.2;
    c.strokeStyle="#ffe19f";
    c.shadowColor="#111";
    c.shadowBlur=3;
    c.beginPath();c.arc(x,y,1.10*w,0,Math.PI*2);c.stroke();
    c.shadowBlur=0;
  }
  function accumulation(host,rows,labels){
    const n=Math.min(100,rows.length);
    const series=labels.map(([,j])=>{
      let c=0;
      return [0,...rows.slice().sort((a,b)=>a[j]-b[j]).slice(0,n).map(r=>c+=Number(["fixed","independent"].includes(r[1])))];
    });
    const high=Math.ceil(Math.max(1,...series.flat())/5)*5;
    const w=Math.max(250,Math.floor(host.clientWidth)),h=230,l=34,t=14,b=h-31,r=w-17;
    const x=i=>l+(r-l)*i/n,y=v=>b-(b-t)*v/high;
    let svg='';
    for(let i=0;i<=5;i++){
      const v=high*i/5;
      svg+='<path class="gridline" d="M'+l+' '+y(v)+'H'+r+'"/><text x="'+(l-9)+'" y="'+(y(v)+4)+'" text-anchor="end">'+v+'</text>';
      svg+='<text x="'+x(i*n/5)+'" y="'+(b+21)+'" text-anchor="middle">'+i*n/5+'</text>';
    }
    const cols=["#7ce4cc","#c7a6ff","#eaba76","#94a4bb"];
    for(let j=series.length-1;j>=0;j--){
      svg+='<path stroke="'+cols[j]+'" stroke-width="'+(j===0?2.8:1.9)+'" fill="none" d="'+path(series[j].map((v,i)=>[x(i),y(v)]))+'"/>';
    }
    host.innerHTML='<svg tabindex="0" role="img" aria-label="Cumulative repeated signals by inspection order" viewBox="0 0 '+w+' '+h+'">'+svg+'<path class="pointer"/></svg><div class="tip" hidden></div>';
    const tips=series[0].map((_,i)=>[x(i),"First "+i+" picks\n"+labels.map(([s],j)=>s+"  "+series[j][i]).join("\n")]);
    cursor(host,tips,t,b);
  }
  return {render, detector, accumulation};
})();

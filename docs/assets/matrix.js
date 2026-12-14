/* A deterministic visual score. All signals originate in the browser. */
(() => {
  const families = [
    {name:"Inventory",color:"#b38aff",pattern:[0,.14,.28],speed:4.2,tools:[
      ["subfinder","Comparing hostname sources."],["cloudlist","Reading a cloud ownership record."],
      ["chaos","Looking up a historical hostname."],["uncover","Comparing two index records."],
      ["alterx","Sorting domain name candidates."]]},
    {name:"Network",color:"#6de2ed",pattern:[0,.5],speed:3.2,tools:[
      ["dnsx","Reading a DNS answer."],["shuffledns","Comparing the wildcard control."],
      ["naabu","Reading a port observation."],["asnmap","Matching an address to its ASN."],
      ["mapcidr","Checking subnet membership."],["cdncheck","Reading the edge classification."]]},
    {name:"Web services",color:"#9daaff",pattern:[0,.08],speed:2.7,tools:[
      ["httpx","Reading an HTTP response."],["tlsx","Checking the negotiated TLS version."],
      ["katana","Following a recorded link."],["proxify","Pairing a request with its response."],
      ["simplehttpserver","Serving a document from the fixture."]]},
    {name:"Findings",color:"#eb97e3",pattern:[0,.22],speed:5.1,tools:[
      ["nuclei","Reviewing a template match."],["interactsh","Correlating a callback identifier."],
      ["cvemap","Checking an advisory version range."]]},
    {name:"Operations",color:"#c4a8ff",pattern:[0],speed:3.5,tools:[
      ["notify","Checking a destination receipt."],["pdtm","Comparing installed and pinned versions."],
      ["aix","Reading the model provenance."]]}
  ];
  const svg=document.querySelector("#board");
  const section=document.querySelector("#matrix");
  const stage=section.querySelector(".atlas-stage");
  const steps=document.querySelector("#stations");
  const reduced=matchMedia("(prefers-reduced-motion:reduce)");
  const narrow=matchMedia("(max-width:780px)");
  const stories=[
    "Names surface from separate records. Five specialists trace each one back to its source.",
    "The paths widen into networks. Six specialists read the addresses, boundaries and DNS records behind each name.",
    "Traffic reaches the service district. Five specialists separate requests from responses and read the evidence on the wire.",
    "Three reviewers examine a match, a callback and a version range. Each claim carries the record that supports it.",
    "At the relay, three specialists check the delivery receipt, installed tool version and model identity. Follow the recorded run below."
  ];
  // Coordinates in a single continuous landscape. Successive districts follow the river bends.
  const stops=[[375,200],[575,600],[345,1020],[570,1420],[360,1810]];
  const lots=[
    [[-160,-26],[-48,-86],[112,-42],[65,66],[-89,91]],
    [[-155,-50],[-12,-82],[133,-31],[146,75],[2,90],[-136,59]],
    [[-146,-45],[-25,-85],[118,-27],[86,69],[-75,91]],
    [[-125,-33],[58,-55],[25,68]],
    [[-106,-34],[72,-52],[42,68]]
  ];
  const ns="http://www.w3.org/2000/svg";
  function make(g,type,attrs={},text){
    const n=document.createElementNS(ns,type);
    for(const [key,value] of Object.entries(attrs))n.setAttribute(key,value);
    if(text!==undefined)n.textContent=text;
    g.append(n);return n;
  }
  const path=(g,d,attrs)=>make(g,"path",{d,...attrs});
  const group=(g,attrs)=>make(g,"g",attrs);
  const defs=make(svg,"defs");
  families.forEach((family,index)=>{
    const pool=make(defs,"radialGradient",{id:"district-light-"+index});
    make(pool,"stop",{offset:0,"stop-color":family.color,"stop-opacity":.72});
    make(pool,"stop",{offset:1,"stop-color":family.color,"stop-opacity":0});
  });
  const terrain=group(svg,{});
  const sky=group(svg,{"aria-hidden":"true","pointer-events":"none"});
  const water=group(svg,{}), structures=group(svg,{});

  // A distant flock rides one slow thermal above the terrain.
  const flock=group(sky,{fill:"none",stroke:"#c6b2d8","stroke-linecap":"round"});
  make(flock,"animateMotion",{
    path:"M0 0 C65 -25 145 -15 143 4 S42 36 -37 24 S-77 23 0 0Z",
    dur:"48s",repeatCount:"indefinite"
  });
  const formation=[[0,0,1],[-14,-4,.86],[-23,-11,.68],[-17,8,.88],[-36,12,.72],[-51,10,.58]];
  formation.forEach(([x,y,size],i)=>{
    const bird=group(flock,{transform:`translate(${x} ${y}) scale(${size})`,opacity:.58-i*.045});
    const glide="M-6 -2 Q-2 -2 0 1 Q2 -2 6 -3";
    const downstroke="M-6 1 Q-2 -1 0 1 Q3 0 6 1";
    const wings=path(bird,glide,{"stroke-width":1.4});
    make(wings,"animate",{attributeName:"d",values:[glide,downstroke,glide,glide].join(";"),
      keyTimes:"0;.15;.32;1",dur:(2.2+i*.17)+"s",begin:(-i*.39)+"s",repeatCount:"indefinite"});
  });
  function contour(cx,cy,rx,ry,seed,k){
    const points=[];
    for(let a=0;a<64;a++){
      const t=a*Math.PI/32;
      const wave=1+.104*Math.sin(3*t+seed)+.064*Math.cos(5*t-seed)+.044*Math.sin(t*2+k*.07);
      points.push([cx+rx*wave*Math.cos(t),cy+ry*wave*Math.sin(t)]);
    }
    return points.map(([x,y],i)=>(i?"L":"M")+x.toFixed(1)+" "+y.toFixed(1)).join("")+"Z";
  }
  function land(cx,cy,rx,ry,seed,depth,far=false){
    for(let i=0;i<depth;i++){
      const k=1-i/(depth*(far?1.08:2.6));
      path(terrain,contour(cx+i*.44,cy-i*(far?3:1.8),rx*k,ry*k,seed,i),
        {fill:i===0?(far?"#151121":"#241c35"):"none",stroke:far?"#30283d":i%5===0?"#554661":"#3c304c","stroke-width":i%5===0?1.1:.7});
    }
  }
  function isoBlock(g,x,y,w,d,h,roof="#b6aac9"){
    const top=y-h;
    path(g,`M${x} ${top}l${w} ${w*.48} ${d} -${d*.48} -${w} -${w*.48}Z`,{fill:roof,stroke:"#171121","stroke-width":.6});
    path(g,`M${x} ${top}l${w} ${w*.48}v${h}l-${w} -${w*.48}Z`,{fill:"#7d6f93"});
    path(g,`M${x+w} ${top+w*.48}l${d} -${d*.48}v${h}l-${d} ${d*.48}Z`,{fill:"#483e60"});
  }
  function architecture(g,f,i){
    isoBlock(g,-35,1,34,38,4,"#81758e");
    if(f===0){ // terraced archive towers
      const floors=3+i%3;
      for(let j=0;j<floors;j++){
        isoBlock(g,-24,-j*10,23,28,7,j===floors-1?"#d2c5e4":"#a393b9");
        for(let q=0;q<4;q++)path(g,`M${-21+q*5} ${-j*10-4+q*2.4}v3`,{stroke:"#382b4c","stroke-width":2});
      }
      isoBlock(g,-9,-floors*10+4,8,11,6,"#dacbed");
    }else if(f===1){ // aerials and a low switching hall
      isoBlock(g,-24,1,26,25,14);
      for(let j=0;j<3;j++){
        const x=-9+j*7,y=-11+j*2,h=28+((i+j)%3)*13;
        path(g,`M${x-4} ${y}l4 -${h} 4 ${h}m-7 -8 5 -9 -4 -5`,{stroke:"#c2b9da",fill:"none"});
        make(g,"circle",{cx:x,cy:y-h,r:2,fill:"#9be8ef"});
      }
    }else if(f===2){ // arcaded service halls with stepped roofs
      isoBlock(g,-28,2,30,31,26+i*2,"#bdb8dc");
      for(let j=0;j<4;j++)path(g,`M${-26+j*7} ${-4+j*3.36}v-9q2 -6 4 2v9z`,{fill:"#322a48"});
      isoBlock(g,-16,-25-i*2,16,16,5);
    }else if(f===3){ // paired piers carry the review gate
      isoBlock(g,-22,0,9,16,36);isoBlock(g,4,12,9,16,36);
      isoBlock(g,-23,-34,36,17,9,"#d0bcd4");
    }else{ // cylindrical signal relays
      for(let j=0;j<2;j++){
        const x=-11+23*j,y=2+j*7,h=24+((j+i)%3)*12;
        path(g,`M${x-12} ${y-h}v${h}a12 6 0 0 0 24 0v-${h}`,{fill:"#857293"});
        make(g,"ellipse",{cx:x,cy:y-h,rx:12,ry:6,fill:"#d8c7e6"});
        for(let n=7;n<h;n+=7)path(g,`M${x-12} ${y-n}a12 6 0 0 0 24 0`,{fill:"none",stroke:"#514461"});
      }
    }
  }
  function pulse(g,d,color,duration,phase,r){
    const dot=make(g,"circle",{r,fill:color});
    make(dot,"animateMotion",{path:d,dur:duration+"s",begin:-phase*duration+"s",repeatCount:"indefinite"});
  }
  const river=[[-170,-140],...stops,[690,2160]];
  function riverPath(offset){
    const pts=river.map(([x,y])=>[x+offset,y]);
    return pts.reduce((d,[x,y],i)=>i?d+` C ${pts[i-1][0]+160} ${pts[i-1][1]+160} ${x-155} ${y-128} ${x} ${y}`:`M${x} ${y}`,"");
  }
  for(let j=0;j<9;j++){
    const d=riverPath((j-4)*3.1);
    path(water,d,{fill:"none",stroke:j%4===0?"#8874a0":"#493954","stroke-width":j%4===0?.82:.48});
    if(j%3===0)for(let k=0;k<4;k++)pulse(water,d,"#ccb2ff",26+j*.3,k*.25+j*.017,1.5);
  }
  let active=-1, playing=!reduced.matches, inView=true;
  function inspect(name){
    const tool=families.flatMap(f=>f.tools).find(t=>t[0]===name);
    document.querySelector("#node-name").textContent=name;
    document.querySelector("#node-handle").textContent=meshRun.team[name].handle;
    document.querySelector("#node-event").textContent=tool[1];
    svg.querySelectorAll("[data-tool]").forEach(n=>n.setAttribute("aria-pressed",String(n.dataset.tool===name)));
  }
  stops.forEach(([cx,cy],f)=>{
    land(cx+340,cy-160,230,133,f+1,26,true);
    land(cx-315,cy+146,150,94,f+4,23,true);
    land(cx,cy+13,252,143,f+2,21);
    const district=group(structures,{"data-district":f,style:"--lane:"+families[f].color});
    const walkways=group(district,{});
    const buildings=[];
    lots[f].forEach(([dx,dy],i)=>{
      const x=cx+dx,y=cy+dy;
      const d=`M${x} ${y} C${x-70} ${y+62} ${cx+64} ${cy-24} ${cx} ${cy}`;
      path(walkways,d,{fill:"none",stroke:"#171121",opacity:.65,"stroke-width":1.8});
      path(walkways,d,{fill:"none",stroke:families[f].color,opacity:.63,"stroke-width":.72});
      families[f].pattern.forEach(offset=>pulse(walkways,d,families[f].color,families[f].speed,i*.21+offset,1.65));
      buildings.push({x,y,i});
    });
    buildings.sort((a,b)=>a.y-b.y).forEach(({x,y,i})=>{
      const name=families[f].tools[i][0];
      const n=group(district,{transform:`translate(${x} ${y})`,class:"atlas-node",role:"button",tabindex:-1,"data-tool":name,"aria-label":name+" — "+families[f].name});
      make(n,"title",{},name+" · "+meshRun.team[name].handle);
      make(n,"rect",{x:-45,y:-60,width:94,height:103,fill:"transparent"});
      make(n,"ellipse",{class:"halo",cy:5,rx:44,ry:18});
      const spill=make(n,"ellipse",{cy:6,rx:52,ry:23,fill:"url(#district-light-"+f+")"});
      architecture(n,f,i);
      const sill=path(n,"M-34 -2l33 16 37 -18",{fill:"none",stroke:families[f].color,"stroke-width":2});
      // The first packet in each burst leaves the building at this phase.
      for(const surface of [spill,sill]){
        make(surface,"animate",{attributeName:"opacity",values:"1;.48;0;0;1",
          keyTimes:"0;.08;.23;.90;1",dur:families[f].speed+"s",
          begin:-i*.21*families[f].speed+"s",repeatCount:"indefinite"});
      }
      make(n,"text",{x:0,y:35,"text-anchor":"middle"},name);
      n.onclick=()=>inspect(name);
      n.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();inspect(name);}};
    });
    const button=document.createElement("button");button.textContent=families[f].name;
    button.onclick=()=>window.scrollTo({top:scrollY+section.getBoundingClientRect().top+(section.offsetHeight-stage.offsetHeight)*f/4,behavior:reduced.matches?"instant":"smooth"});
    steps.append(button);
  });
  let queued=false;
  function camera(){
    queued=false;
    const travel=Math.max(0,Math.min(4,-section.getBoundingClientRect().top/Math.max(1,section.offsetHeight-stage.offsetHeight)*4));
    const scene=Math.round(travel),i=Math.min(3,Math.floor(travel));
    let t=travel-i;t=t*t*(3-2*t);
    if(reduced.matches)t=scene-i;
    const x=stops[i][0]+(stops[i+1][0]-stops[i][0])*t;
    const y=stops[i][1]+(stops[i+1][1]-stops[i][1])*t;
    const width=narrow.matches?560:790, height=narrow.matches?365:520;
    svg.setAttribute("viewBox",`${x-width/2} ${y-height/2-14} ${width} ${height}`);
    sky.setAttribute("transform",`translate(${x+30} ${y-163+travel*5})`);
    if(scene===active)return;
    active=scene;
    document.querySelector("#chapter-count").textContent="0"+(scene+1)+" / 05";
    document.querySelector("#chapter-title").textContent=families[scene].name+".";
    document.querySelector("#chapter-story").textContent=stories[scene];
    Array.from(steps.children).forEach((b,j)=>b.setAttribute("aria-current",j===scene?"step":"false"));
    svg.querySelectorAll("[data-district]").forEach((d,j)=>{
      d.querySelectorAll("[data-tool]").forEach(n=>n.setAttribute("tabindex",j===scene?"0":"-1"));
    });
    inspect(families[scene].tools[0][0]);
  }
  function queue(){if(!queued){queued=true;requestAnimationFrame(camera);}}
  function motion(){
    if(playing&&inView&&!document.hidden)svg.unpauseAnimations();else svg.pauseAnimations();
    const btn=document.querySelector("#motion");btn.textContent=playing?"Pause signals":"Play signals";btn.setAttribute("aria-pressed",String(playing));
  }
  document.querySelector("#motion").onclick=()=>{playing=!playing;motion();};
  window.addEventListener("scroll",queue,{passive:true});window.addEventListener("resize",queue);
  document.addEventListener("visibilitychange",motion);
  reduced.addEventListener("change",()=>{playing=!reduced.matches;motion();queue();});
  new IntersectionObserver(([entry])=>{inView=entry.isIntersecting;motion();}).observe(stage);
  camera();motion();
})();

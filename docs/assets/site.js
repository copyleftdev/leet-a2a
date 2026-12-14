const observations = meshRun.observations;
const names = ["Storefront", "Translation", "Favicon"];
const outcomes = [
  "The HTML page carries the title “OWASP Juice Shop”.",
  "The translation file returned JSON with no recorded page title.",
  "The favicon returned an icon with no recorded page title."
];
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const narrow = matchMedia("(max-width:650px)");
const flow = document.querySelector("#flow");
const routes = document.querySelector("#routes");
const outputs = document.querySelector("#outputs");
const source = document.querySelector("#sourceMark");
const play = document.querySelector("#play");
let selected = 0, timer;

function shape(parent, type, attrs, text) {
  const el=document.createElementNS("http://www.w3.org/2000/svg",type);
  for(const [key,value] of Object.entries(attrs)) el.setAttribute(key,value);
  if(text!==undefined) el.textContent=text;
  parent.append(el);
  return el;
}
for(let i=0;i<10;i++){
  const x=-86+i*9.3, y=-30+i*4.65;
  shape(document.querySelector("#awning"),"path",{
    d:`M ${x} ${y} l 9.3 4.65 -10 10 -9.3 -4.65 Z m -10 10 9.3 4.65 v4 l-9.3 -4.65z`,
    fill:i%2?"#4c4d48":"#d4d5cf",stroke:"#a3a49e","stroke-width":.5
  });
}

function renderFlow(){
  const small=narrow.matches;
  const width=small?440:1100, height=small?244:320;
  const cx=small?83:451, cy=small?120:157, scale=small?.55:.96;
  flow.setAttribute("viewBox",`0 0 ${width} ${height}`);
  document.querySelector("#building").setAttribute("transform",`translate(${cx} ${cy}) scale(${scale})`);
  routes.replaceChildren();source.replaceChildren();outputs.replaceChildren();
  const sx=small?14:115, sy=small?146:157, ox=small?268:791;
  if(!small){
    shape(source,"use",{href:"#packet",transform:`translate(${sx} ${sy})`});
    shape(source,"text",{x:sx,y:sy+56,fill:"#eee","text-anchor":"middle","font-size":16},"H0PSC0TCH");
    shape(source,"text",{x:sx,y:sy+77,fill:"#a0a19d","text-anchor":"middle","font-size":12},"httpx collector");
    for(let i=0;i<3;i++){
      const y=sy+(i-1)*9;
      shape(routes,"path",{d:`M ${sx+24} ${y} H 245 L 293 ${y+24} H ${cx-42}`,fill:"none",stroke:i===selected?"#ddd":"#393a38","stroke-width":1.3});
    }
  }else{
    shape(source,"text",{x:cx,y:cy+88,fill:"#bcbdb8","text-anchor":"middle","font-size":13},"httpx / Juice Shop");
  }
  for(let i=0;i<observations.length;i++){
    const active=i===selected, y=small?46+i*72:53+i*99;
    const stemX=cx+(small?74:160), bendX=stemX+Math.abs(y-cy)*1.42;
    const d=`M ${cx+15} ${cy} H ${stemX} L ${bendX} ${y} H ${ox}`;
    shape(routes,"path",{d,fill:"none",stroke:active?"#ebebe6":"#454643","stroke-width":active?1.8:1.1});
    if(active&&!reduced.matches){
      const dot=shape(routes,"circle",{r:3,fill:"#fff"});
      shape(dot,"animateMotion",{dur:"2.6s",path:d,repeatCount:"indefinite"});
    }
    const plate=shape(outputs,"g",{transform:`translate(${ox} ${y}) scale(${small?.63:.85})`,opacity:active?1:.48});
    shape(plate,"use",{href:"#packet"});
    shape(plate,"path",{d:i===0?"M-11 -1 2 -7 12 -2 -1 5Z M-8 -2 2 3":i===1?"M-9 -4 -13 -2 -6 2 -9 4 M6 -4 9 -5 15 -2 10 1":"M-9 0 0 -5 10 0 0 5Z",stroke:"#181918",fill:"none","stroke-width":1.4});
    const tx=ox+(small?25:42);
    shape(outputs,"text",{x:tx,y:y+1,fill:active?"#fff":"#aaa","font-size":small?16:20},names[i]);
    shape(outputs,"text",{x:tx,y:y+21,fill:"#a0a09b","font-size":small?11:13},observations[i].record.media_type);
  }
}
const buttons=[...document.querySelectorAll("[data-case]")];
function selectCase(index){
  selected=index;
  const obs=observations[index];
  for(const [id,value] of Object.entries({path:"GET "+obs.record.path,status:obs.record.status,
    media:obs.record.media_type,answer:obs.reference==="yes"?"Yes":"No",outcome:outcomes[index]})){
    document.getElementById(id).textContent=value;
  }
  buttons.forEach((b,i)=>b.setAttribute("aria-pressed",String(i===index)));
  renderFlow();
}
function stop(){
  clearInterval(timer);timer=undefined;play.textContent="▷ Play replay";play.setAttribute("aria-pressed","false");
  flow.pauseAnimations();
}
buttons.forEach((b,i)=>b.onclick=()=>{stop();selectCase(i);});
play.onclick=()=>{
  if(timer){stop();return;}
  selectCase(0);flow.unpauseAnimations();play.textContent="Ⅱ Pause replay";play.setAttribute("aria-pressed","true");
  timer=setInterval(()=>{if(selected===2){stop();return;}selectCase(selected+1);},2600);
};
narrow.addEventListener("change",renderFlow);
reduced.addEventListener("change",()=>{stop();renderFlow();});
selectCase(0);
flow.pauseAnimations();
const member=document.querySelector("#member");
member.replaceChildren();
for(const [role,profile] of Object.entries(meshRun.team)){
  const option=new Option(profile.handle+" / "+role,role);member.add(option);
}
member.value="httpx";
member.onchange=()=>document.querySelector("#voice").textContent="“"+meshRun.team[member.value].voice+"”";
const copy=document.querySelector("#copy");
copy.onclick=async()=>{
  try{await navigator.clipboard.writeText("bash gym genesis");copy.textContent="Copied";}
  catch{const selection=getSelection(),range=document.createRange();range.selectNodeContents(document.querySelector(".cmd code"));selection.removeAllRanges();selection.addRange(range);copy.textContent="Selected";}
};

const tapeSelector = document.querySelector("#reel-tool");
function showSpecialistTape() {
  for (const panel of document.querySelectorAll("[data-reel-tool]")) {
    panel.hidden = panel.dataset.reelTool !== tapeSelector.value;
  }
}
tapeSelector.addEventListener("change", showSpecialistTape);
showSpecialistTape();

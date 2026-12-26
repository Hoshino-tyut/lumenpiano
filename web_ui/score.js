'use strict';
const sheet=$('#sheet'), sheetSvg=$('#sheet svg');
const sheetModes={off:'关闭',number:'简谱',staff:'五线谱'};
for(const b of all('[data-sheet]')) b.onclick=()=>call('set_score_mode',b.dataset.sheet);
function cycleSheet() {
  if(!state) return;
  const modes=Object.keys(sheetModes);
  call('set_score_mode',modes[(modes.indexOf(state.score_mode)+1)%modes.length]);
}
$('#sheet-cycle').onclick=cycleSheet;
if($('#pill-sheet')) $('#pill-sheet').onclick=cycleSheet;

let hideTimer;
function revealTransport() {
  document.body.classList.remove('quiet');
  clearTimeout(hideTimer);
  if(document.body.classList.contains('immersive')) {
    hideTimer=setTimeout(()=>{
      if(!panel.open && !tour.open && !menuAnchor) document.body.classList.add('quiet');
    },3000);
  }
}
for(const event of ['pointermove','pointerdown','focusin']) {
  window.addEventListener(event,revealTransport);
}
panel.addEventListener('close',revealTransport);
tour.addEventListener('close',revealTransport);

function svgPart(parent,tag,attrs,label='') {
  const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [name,value] of Object.entries(attrs)) el.setAttribute(name,value);
  if(label) el.textContent=label;
  parent.append(el);
  return el;
}
function numbered(group,n,y) {
  svgPart(group,'text',{x:0,y:y+7,'font-size':21,'font-weight':600},n.degree);
  if(n.accidental) svgPart(group,'text',{x:-12,y:y+2,'font-size':16},n.accidental);
  for(let i=0;i<Math.abs(n.octave);i++) {
    svgPart(group,'circle',{cx:0,cy:y+Math.sign(n.octave)*(-12-i*4),r:1.65});
  }
}
function staffNote(group,n,y,lineY,x,accidentalColumn,unit) {
  for(const step of n.ledger) {
    svgPart(group,'path',{d:`M${x-9} ${lineY(step)}h18`,stroke:'currentColor','stroke-width':1.2});
  }
  svgPart(group,'ellipse',{cx:x,cy:y,rx:6,ry:Math.min(4,unit),transform:`rotate(-22 ${x} ${y})`});
  if(n.accidental) svgPart(group,'text',{x:-13-10*accidentalColumn,y:y+5,'font-size':17},n.accidental);
}

let sheetKey='', lastSheet;
function renderSheet(s) {
  const mode=s.score_mode, groups=s.score_groups;
  const key=JSON.stringify([mode,s.song_id,s.score_pos,s.hand_mode,s.loop_a,s.loop_b,groups,autoPlaying]);
  if(sheetKey===key) return;
  sheetKey=key;
  for(const b of all('[data-sheet]')) b.setAttribute('aria-pressed',b.dataset.sheet===mode);
  const pillSheet=$('#pill-sheet');
  if(pillSheet) {
    pillSheet.textContent=mode==='off'?'乐谱':sheetModes[mode];
    pillSheet.classList.toggle('hot',mode!=='off');
  }
  sheet.hidden=!groups?.length || s.score_pos===s.total;
  const prev=lastSheet;
  lastSheet=sheet.hidden?null:s;
  if(sheet.hidden) return;
  $('#sheet-cycle').textContent=sheetModes[mode];
  const staff=mode==='staff';
  const notes=groups.flat();
  const positions=notes.map(n=>n.position);
  const high=Math.max(15,...positions), low=Math.min(-3,...positions);
  const unit=Math.min(4.6,68/(high-low));
  const lineY=p=>44+((high+low)/2-p)*unit;
  const width=sheetSvg.clientWidth*88/sheetSvg.clientHeight;
  const stride=(width-64)/12, cursor=52+stride*2.5;
  sheetSvg.setAttribute('viewBox',`0 0 ${width} 88`);
  sheetSvg.replaceChildren();
  if(staff) {
    for(let p=2;p<=10;p+=2) {
      svgPart(sheetSvg,'path',{d:`M2 ${lineY(p)}H${width}`,stroke:'#c2dcff55'});
    }
    svgPart(sheetSvg,'text',{x:24,y:lineY(7.4),'font-size':unit*14,fill:'#c4dcf5',
      'font-family':'Segoe UI Symbol','dominant-baseline':'central'},'𝄞');
  } else {
    svgPart(sheetSvg,'text',{x:24,y:49,'font-size':14,fill:'#afc4de'},'1=C');
  }
  const row=svgPart(sheetSvg,'g',{});
  groups.forEach((chord,i)=>{
    if(!chord.length) return;
    const column=svgPart(row,'g',{transform:`translate(${cursor+(i-2)*stride} 0)`,
      class:i===2?'playing':i<2?'past':'next'});
    if(i===2) svgPart(column,'rect',{x:-23,y:3,width:46,height:82,rx:13,
      fill:'#68ccff19',stroke:'#95e1ff55'});
    const heights=chord.map(n=>23+Math.abs(n.octave)*4);
    const total=heights.reduce((a,b)=>a+b,0), scale=Math.min(1,80/total);
    let bottom=44+total*scale/2, x=0;
    const accidentals=[];
    chord.forEach((n,j)=>{
      const hand=LEFT.has(n.key)?'left':'right';
      const backing=!autoPlaying && s.hand_mode!=='both' && s.hand_mode!==hand;
      const note=svgPart(column,'g',{class:hand+(backing?' backing':''),fill:'currentColor'});
      if(staff) {
        const y=lineY(n.position);
        x=j && n.position-chord[j-1].position<=1 && !x ? 11 : 0;
        let lane=accidentals.findIndex(last=>last-y>=17);
        if(lane<0) lane=accidentals.length;
        if(n.accidental) accidentals[lane]=y;
        staffNote(note,n,y,lineY,x,lane,unit);
      } else {
        const h=heights[j]*scale;
        const y=bottom-h/2+2*n.octave*scale;
        note.setAttribute('transform',`translate(0 ${y}) scale(${scale})`);
        numbered(note,n,0);
        bottom-=h;
      }
    });
  });
  const advance=prev && prev.song_id===s.song_id && prev.score_mode===mode &&
    prev.hand_mode===s.hand_mode && (s.score_pos===prev.score_pos+1 ||
      (prev.score_pos===s.loop_b && s.score_pos===s.loop_a && s.loop_a!==s.loop_b));
  if(advance && !reduce.matches) {
    row.animate([{transform:`translateX(${stride}px)`},{transform:'translateX(0)'}],
      {duration:Math.min(170,450*(s.delays[0]||.4)/s.speed),easing:'ease-out'});
  }
}
new ResizeObserver(()=>{
  if(state && !sheet.hidden) { sheetKey=''; lastSheet=null; renderSheet(state); }
}).observe(sheetSvg);

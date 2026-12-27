'use strict';
const $ = s => document.querySelector(s);
const all = s => document.querySelectorAll(s);
const paths = {
  compass:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M16.5 7.5l-3 6-6 3 3-6z',
  backing:'M4 4v5m0 4v7m8-16v10m0 4v2m8-16v2m0 4v10M1 9h6v4H1zM9 14h6v4H9zM17 6h6v4h-6z',
  library:'M4 4v16M9 4v16M14 5l5 15',
  play:'M6 4l14 8-14 8z',
  stop:'M6 6h12v12H6z',
  speed:'M3 18a10 10 0 1 1 18 0M12 14l5-6M11 15h2',
  piano:'M3 5h18v14H3zM8 5v14m8-14v14M7 5h2v8H7zm8 0h2v8h-2z',
  stats:'M5 20v-7m7 7V4m7 16V9',
  settings:'M3 6h4m4 0h10M3 12h11m4 0h3M3 18h5m4 0h9M7 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0M14 12a2 2 0 1 0 4 0 2 2 0 1 0-4 0M8 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  full:'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',
  reset:'M4 10a8 8 0 1 1 1 7M4 4v6h6',
  close:'M6 6l12 12M6 18L18 6',
  import:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
  dawn:'M2 17h20M6 17a6 6 0 0 1 12 0M12 4v3M3 8l2 2M21 8l-2 2',
  star:'M12 2l3 7 7 3-7 3-3 7-3-7-7-3 7-3z',
  tempo:'M3 9h8a3 3 0 1 0-3-3M3 13h15a3 3 0 1 0-3-3M7 17h5a2 2 0 1 1-2 2',
  week:'M4 6h16v15H4zM8 3v6m8-6v6M4 11h16m-11 3h5l-3 5',
  clean:'M12 2l8 4v6q0 6-8 10-8-4-8-10V6zM8 12l3 3 5-6',
  search:'M4 11a7 7 0 1 0 14 0 7 7 0 1 0-14 0M16 16l4.5 4.5'
};
function icon(name) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
}
function add(parent,tag,label='',cls='') {
  const el=document.createElement(tag);
  el.className=cls;
  el.textContent=label;
  parent.append(el);
  return el;
}
for(const b of all('[data-icon]')) {
  b.insertAdjacentHTML('afterbegin',icon(b.dataset.icon));
  if(b.title) b.setAttribute('aria-label',b.title);
}
const tour=$('#tour-dialog');
const videoPreview=$('#video-preview');
const panel=$('dialog.glass'), keycaps={}, centers={}, sources=new Map();

let state, api, queue=Promise.resolve(), messageTimer, beatTimer, beatIndex=0;
let autoPlaying=false, autoTimer=null, autoHeld=[];
let drumStyle='', drumTimer, drumIndex=0, arpIndex=0, polling=false;
const handNames={both:'双手',left:'只练左手',right:'只练右手'};
const handPills={both:'双手',left:'左手',right:'右手'};
const arpModes=[null,'up','down','updown'];
const LEFT=new Set("QWERTASDFGZXCVB12345,./;'");
const SPEEDS=[.5,.75,1,1.25,1.5,2];
const BLACK_CODE={
  Digit1:'1',Digit2:'2',Digit3:'3',Digit4:'4',Digit5:'5',
  Digit6:'6',Digit7:'7',Digit8:'8',Digit9:'9',Digit0:'0',
  Minus:'-',Equal:'=',Comma:',',Period:'.',Slash:'/',Semicolon:';',Quote:"'",BracketLeft:'[',
};
// Mirrors piano.Piano.PROGRAMS; the bridge only exposes a one-step cycle.
const PROGRAMS=['钢琴','电钢琴','八音盒','管风琴','弦乐','吉他'];
const WORDS={perfect:'完美',good:'很好',miss:'错过'};
let lastKey=null;
let targetTime=null;
let travel=0, lastTime=0;
function notify(message) {
  const box=$('#notice');
  (panel.open?panel:document.body).append(box);
  box.textContent=message;
  box.hidden=false;
  clearTimeout(messageTimer);
  messageTimer=setTimeout(()=>box.hidden=true,3500);
}
async function suggestSoundFont(backend) {
  if(!['WinMM','Null','静音'].includes(backend)) return;
  if(!await api.claim_soundfont_tip()) return;
  const intro=backend==='WinMM'?'想试试更真实的琴声？':'当前没有声音。';
  notify(intro+'把 .sf2 文件放进 soundfonts/ 后重启，或在「设置 → 音频与硬件」加载音色。');
}
// Keep physical down/up order across pywebview's per-call worker threads.
function call(method,...args) {
  queue=queue.then(async()=>{
    const result=await api[method](...args);
    if(result?.error) notify(result.error);
    else if(result && !result.closed) render(result);
    return result;
  }).catch(err=>notify(err.message));
  return queue;
}
// One label at a time, anchored over the judged key, never over the finish card.
function judgeKey() {
  const s=state||{};
  if(s.wrong) return s.wrong;
  if(lastKey&&(s.held||[]).includes(lastKey)) return lastKey;
  return [...(s.current||'')][0]||'';
}
function judgement(word) {
  if(!$('#finish').hidden) return;
  for(const old of all('.judgement')) old.remove();
  const el=add(document.body,'div',WORDS[word]||word,'judgement '+word);
  el.style.top=(line-12)+'px';
  const x=centers[judgeKey()];
  if(Number.isFinite(x)) el.style.left=x+'px';
  setTimeout(()=>el.remove(),760);
}
function startDrums() {
  clearInterval(drumTimer);
  drumIndex=0;
  if(!drumStyle) return;
  const hit=()=>!tour.open && !videoPreview.open && api.trigger_drum_step(drumStyle,drumIndex++).catch(err=>notify(err.message));
  hit();
  drumTimer=setInterval(hit,30000/state.bpm/state.speed);
}
for(const button of all('[data-style]')) {
  button.setAttribute('aria-pressed',false);
  button.onclick=()=>{
    drumStyle=drumStyle===button.dataset.style?'':button.dataset.style;
    for(const b of all('[data-style]')) b.setAttribute('aria-pressed',b.dataset.style===drumStyle);
    startDrums();
  };
}
for(const name of ['C','G','Am','F','Dm','Em']) {
  add($('#pads'),'button',name).onclick=()=>call('play_chord',name,arpModes[arpIndex]);
}
$('#arp').onclick=()=>{
  arpIndex=(arpIndex+1)%arpModes.length;
  $('#arp span').textContent=['齐奏','上行','下行','往返'][arpIndex];
};
// MidiInputListener reads the port in the background. Allow at most one
// pending poll so an idle WebView never builds a backlog of input calls.
setInterval(async()=>{
  const paused=tour.open || panel.open || videoPreview.open || document.hidden || autoPlaying;
  if(polling || !(state?.midi_in || (!paused && state?.ticking))) return;
  polling=true;
  await call('tick',paused);
  polling=false;
},16);
const takes={
  idle:['record','循环录音'],recording:['finish','结束并循环'],
  playing:['pause','暂停循环'],paused:['resume','恢复循环']
};
const looper=$('#looper');
let loopStamp,loopTimer;
function showTime() {
  const {mode,length,position}=state.looper;
  const elapsed=position+(performance.now()-loopStamp)/1000;
  const t=mode==='playing'?elapsed%length:mode==='recording'?elapsed:position;
  const pad=n=>String(Math.floor(n)).padStart(2,'0');
  looper.querySelector('time').textContent=pad(t/60)+':'+pad(t%60)+'.'+Math.floor(t*10)%10;
  looper.style.setProperty('--phase',length?t/length:0);
}
function renderLooper(loop) {
  looper.hidden=!loop;
  loopStamp=performance.now();
  const mode=loop?.mode||'';
  if(looper.dataset.mode!==mode) {
    clearInterval(loopTimer);
    looper.dataset.mode=mode;
    if(!loop) return;
    $('#take span').textContent=takes[mode][1];
    $('#erase').hidden=mode==='idle';
    if(mode==='recording'||mode==='playing') loopTimer=setInterval(showTime,50);
  }
  if(loop) showTime();
}
$('#take').onclick=()=>call('looper',takes[state.looper.mode][0]);
$('#erase').onclick=()=>call('looper','clear');

function render(data) {
  const old=state;
  state={...old,...data};
  const s=state;
  targetTime=s.due_in==null?null:performance.now()+s.due_in*1000;
  if(!old) {
    makeKeys();
    $('#record-video').disabled=false;
    suggestSoundFont(s.audio_backend);
  }
  if(!old || s.song_id!==old.song_id || s.pos<old.pos) travel=0;
  else if(s.pos>old.pos) travel=1;
  $('h1').textContent=s.title;
  $('h1').title=s.title;
  $('.progress').hidden=!s.total;
  $('progress').max=s.total||1;
  $('progress').value=s.pos;
  $('#count').textContent=s.pos+' / '+s.total;
  $('.score').hidden=!s.total;
  $('#accuracy').textContent=s.hits+s.misses?Math.round(100*s.hits/(s.hits+s.misses))+'%':'—';
  $('#combo').textContent=s.combo;
  $('#finish').hidden=!s.total||s.pos!==s.total||autoPlaying;
  $('#hand').textContent=handNames[s.hand_mode];
  $('#backend').textContent='当前音源 · '+[s.audio_backend,s.soundfont].filter(Boolean).join(' / ');
  const loop=s.loop_a===null?'':('A '+(s.loop_a+1)+(s.loop_b===null?'':' – B '+(s.loop_b+1)));
  $('#loop').textContent=!s.total?'请先选择曲目':loop||'按当前步设点，设 B 后从 A 开始循环';
  $('#pill-mode').textContent=s.rhythm_mode?'闯关':'等待';
  $('#pill-mode').classList.toggle('hot',s.rhythm_mode);
  $('#pill-hand').textContent=handPills[s.hand_mode];
  $('#pill-hand').classList.toggle('hot',s.hand_mode!=='both');
  $('#pill-loop').hidden=s.loop_b===null;
  if(s.loop_b!==null) $('#pill-loop').textContent='A–B '+(s.loop_a+1)+'–'+(s.loop_b+1);
  const grade=s.rhythm_grade, last=old?.rhythm_grade;
  if(grade?.grade!==last?.grade||grade?.score!==last?.score) {
    const box=$('#grade');
    box.replaceChildren();
    if(grade) { add(box,'b',grade.grade); add(box,'span',grade.score+' 分'); }
  }
  const result=grade?grade.grade+'  ·  '+grade.score+' 分':'';
  $('#advice').textContent=s.recommendation;
  if(old && s.judgement_id!==old.judgement_id && s.last_judgement) judgement(s.last_judgement);
  if(old && s.round_id!==old.round_id && s.loop_b!==null)
    notify(['本轮完成',result,s.recommendation].filter(Boolean).join(' · '));
  const mode=s.hand_mode==='both'?'当前按键':handNames[s.hand_mode];
  $('#target').textContent=!s.total?'自由演奏':s.pos===s.total?'已完成':
    (s.rhythm_mode?'闯关 · ':'')+(s.current?mode:'自动伴奏');
  add($('#target'),'b',[...s.current].join(' + '));
  $('#tempo').textContent=(s.shift?'移调 '+s.shift+'  ·  ':'')+Math.round(s.bpm*s.speed)+' BPM';
  updateKeys(s,old);
  renderSheet(s);
  if(s.speed!==old?.speed) $('#speed').innerHTML=icon('speed')+s.speed+'×';
  if(s.program!==old?.program) $('#program').innerHTML=icon('piano')+s.program;
  const lampStatus=s.light_status||'';
  const backendLabel=s.light_backend_label||'T88 有线';
  const failed=/失败|占用|未启动|未找到/.test(lampStatus);
  const guidance=s.light_backend==='openrgb'?'请检查 OpenRGB 的 SDK 服务器':
    '其他键盘可在「设置 → 音频与硬件」切换到 OpenRGB';
  const lampMessage=failed?lampStatus+'。'+guidance+'，也可关闭实体键盘灯继续弹奏。':lampStatus;
  $('#lamp').dataset.state=failed?'error':!s.lights?'off':
    lampStatus==='灯光同步中'?'syncing':'pending';
  $('#lamp').title=backendLabel+' · '+lampMessage;
  $('#light-backend').textContent=backendLabel;
  $('#connection').textContent=lampMessage;
  if(failed && lampStatus!==old?.light_status) notify(lampMessage);
  renderLooper(s.looper);
  $('#autoplay').disabled=!s.total;
  $('#free-play').classList.toggle('on',!s.total);
  $('#free-play').setAttribute('aria-pressed',!s.total);
  $('#library-free-play').classList.toggle('active',!s.total);
  $('#library-free-play span').textContent=s.total?'无需乐谱':'演奏中';
  for(const b of all('[role=switch]')) b.setAttribute('aria-checked',s[b.dataset.call.slice(7)]);
  if(s.warning && s.warning!==old?.warning) notify(s.warning);
  const tempoChanged=old && old.bpm*old.speed!==s.bpm*s.speed;
  if(tempoChanged && drumStyle) startDrums();
  if(!old || old.metronome!==s.metronome || tempoChanged) {
    clearInterval(beatTimer);
    beatIndex=0;
    if(s.metronome) beatTimer=setInterval(()=>!tour.open && !videoPreview.open && api.beat(beatIndex++%4===0),60000/s.bpm/s.speed);
  }
}
function stopAutoplay() {
  if(!autoPlaying && !autoTimer && !autoHeld.length) return;
  autoPlaying=false;
  call('stop_demo');
  clearTimeout(autoTimer);
  autoTimer=null;
  for(const k of autoHeld) {
    keycaps[k]?.classList.remove('down');
  }
  autoHeld=[];
  const btn=$('#autoplay');
  if(btn) {
    btn.classList.remove('on');
    btn.innerHTML=icon('play')+'演示';
  }
}
async function autoStep() {
  if(!autoPlaying || !state) return;
  for(const k of autoHeld) {
    keycaps[k]?.classList.remove('down');
  }
  autoHeld=[];
  if(!state.upcoming.length) {
    stopAutoplay();
    return;
  }
  const group=state.current||'';
  const sec=(state.delays && state.delays[0])?state.delays[0]:(60/state.bpm);
  const ms=Math.max(60,(sec*1000)/state.speed);
  for(const k of group) {
    if(!keycaps[k]) continue;
    keycaps[k].classList.add('down');
    burst(centers[k]);
    autoHeld.push(k);
  }
  const start=performance.now();
  await call('demo_step');
  if(autoPlaying) autoTimer=setTimeout(autoStep,Math.max(0,ms-(performance.now()-start)));
}
async function toggleAutoplay() {
  if(autoPlaying) { stopAutoplay(); return; }
  if(!state?.total) return;
  releaseAll();
  autoPlaying=true;
  await call('start_demo');
  if(!autoPlaying) return;
  const btn=$('#autoplay');
  if(btn) {
    btn.classList.add('on');
    btn.innerHTML=icon('stop')+'停止';
  }
  autoStep();
}
function press(source,k) {
  if(!keycaps[k] || sources.has(source) || panel.open) return;
  if(autoPlaying) stopAutoplay();
  const first=![...sources.values()].includes(k);
  sources.set(source,k);
  if(!first) return;
  lastKey=k;
  keycaps[k].classList.add('down');
  burst(centers[k]);
  call('key_down',k);
}
function release(source) {
  const k=sources.get(source);
  sources.delete(source);
  if(k!==undefined && ![...sources.values()].includes(k)) {
    keycaps[k].classList.remove('down');
    call('key_up',k);
  }
}
function releaseAll() { for(const id of sources.keys()) release(id); }
const viewButton=$('#key-view');
let pianoView=true;
try { pianoView=localStorage.getItem('keyView')!=='qwerty'; } catch {}
viewButton.onclick=()=>{
  pianoView=!pianoView;
  try { localStorage.setItem('keyView',pianoView?'piano':'qwerty'); } catch {}
  makeKeys();
  if(state) updateKeys(state,state);
};
function updateKeys(s,old) {
  for(const [k,el] of Object.entries(keycaps)) {
    if(s.midi_keys.includes(k) && !old?.midi_keys.includes(k)) burst(centers[k]);
    el.classList.toggle('down',s.held.includes(k)||autoHeld.includes(k));
    el.classList.toggle('next',s.current.includes(k));
    el.classList.toggle('wrong',k===s.wrong);
    if(k in s.black_pitches) {
      el.title=(s.notes[k]||el.dataset.pitch)+' · '+k;
      continue;
    }
    el.lastChild.hidden=!s.fingers[k];
    el.lastChild.textContent=s.fingers[k]||'';
    el.querySelector('small').textContent=s.notes[k]||s.pitches[k];
  }
}
function bindKey(b,k) {
  b.onpointerdown=e=>{
    if(e.button!==0) return;
    b.setPointerCapture(e.pointerId);
    press(e.pointerId,k);
  };
  b.onlostpointercapture=b.onpointerup=b.onpointercancel=e=>release(e.pointerId);
  b.onclick=e=>{if(!e.detail){press('assist',k);setTimeout(()=>release('assist'),160)}};
}
function makeKeys() {
  releaseAll();
  const labels=Object.fromEntries(Object.entries(state.black_pitches).map(([k,p])=>[p,k]));
  const keys=$('#keys');
  keys.replaceChildren();
  keys.className=pianoView?'piano':'qwerty';
  viewButton.querySelector('span').textContent=pianoView?'钢琴琴键':'电脑键盘';
  const rows=pianoView?['ZXCVBNMASDFGHJKLQWERTYUIOP']:['QWERTYUIOP','ASDFGHJKL','ZXCVBNM'];
  if(!pianoView) {
    const row=add(keys,'div','','row accidentals');
    for(const k of Object.values(labels)) {
      const b=keycaps[k]=add(row,'button',k,'key '+(LEFT.has(k)?'left':'right'));
      const white=Object.keys(state.white_pitches).find(w=>state.white_pitches[w]===state.black_pitches[k]-1);
      b.dataset.pitch=state.pitches[white].replace(/^./,'$&♯');
      bindKey(b,k);
    }
  }
  for(const letters of rows) {
    const row=add(keys,'div','','row');
    for(const [i,k] of [...letters].entries()) {
      const b=keycaps[k]=add(row,'button',k,'key '+(LEFT.has(k)?'left':'right'));
      if(pianoView && state.white_pitches[letters[i+1]]-state.white_pitches[k]===2) {
        const pitch=state.white_pitches[k]+1;
        const ebony=add(row,'button','','ebony');
        const hint=labels[pitch];
        ebony.dataset.pitch=state.pitches[k].replace(/^./,'$&♯');
        ebony.classList.add(LEFT.has(hint)?'left':'right');
        ebony.setAttribute('aria-label',ebony.dataset.pitch+'，快捷键 '+hint);
        ebony.style.left=((i+1)*100/letters.length)+'%';
        add(ebony,'span',hint,'shortcut').setAttribute('aria-hidden','true');
        keycaps[hint]=ebony;
        bindKey(ebony,hint);
      }
      if(pianoView && i%7===0) add(b,'span','C'+(3+i/7),'octave');
      add(b,'small');
      add(b,'em');
      bindKey(b,k);
    }
  }
  resize();
}
function typing(target) {
  const tag=target?.tagName;
  return tag==='INPUT' || tag==='TEXTAREA' || !!target?.isContentEditable;
}
const welcomeBackdrop=$('#welcome-backdrop');
window.onkeydown=e=>{
  if(tour.open || videoPreview.open) return;
  if(e.code==='Escape'&&!welcomeBackdrop.hidden){closeWelcome();return}
  if(e.repeat || e.ctrlKey || e.altKey || e.metaKey || panel.open || !welcomeBackdrop.hidden) return;
  if(e.code==='F11'){
    e.preventDefault();
    api.fullscreen();
    document.body.classList.toggle('immersive');
    revealTransport();
  }
  if(e.code==='F8'){e.preventDefault();cycleSheet()}
  if(typing(e.target)) return;
  if(/^Key[A-Z]$/.test(e.code)) press(e.code,e.code.slice(-1));
  else if(BLACK_CODE[e.code]) {
    e.preventDefault();
    press(e.code,BLACK_CODE[e.code]);
  }
};
window.onkeyup=e=>release(e.code);
window.onblur=()=>{stopAutoplay();releaseAll();if(state) call('pause_timing')};
document.onvisibilitychange=()=>{if(document.hidden) window.onblur()};
$('#autoplay').onclick=toggleAutoplay;
for(const b of all('[data-call]')) b.onclick=()=>{
  if(['reset_song','cycle_hand_mode','toggle_rhythm_mode'].includes(b.dataset.call)) stopAutoplay();
  call(b.dataset.call);
};
// Direct pickers: one frosted popover per control instead of blind cycling.
const menu=$('#menu');
let menuAnchor=null;
function closeMenu() {
  if(!menuAnchor) return;
  menu.hidden=true;
  menuAnchor.setAttribute('aria-expanded',false);
  menuAnchor=null;
}
function openMenu(anchor,label,items) {
  if(menuAnchor===anchor) { closeMenu(); return; }
  closeMenu();
  menu.replaceChildren();
  menu.setAttribute('aria-label',label);
  let current=null;
  for(const item of items) {
    const b=add(menu,'button',item.label);
    b.setAttribute('role','menuitemradio');
    b.setAttribute('aria-checked',item.checked);
    if(item.checked) current=b;
    b.onclick=()=>{ closeMenu(); item.pick(); };
    b.onkeydown=e=>{
      if(e.key!=='ArrowDown'&&e.key!=='ArrowUp') return;
      e.preventDefault();
      const list=[...menu.children];
      list[(list.indexOf(b)+(e.key==='ArrowDown'?1:list.length-1))%list.length].focus();
    };
  }
  menu.hidden=false;
  const box=anchor.getBoundingClientRect();
  menu.style.left=Math.max(8,Math.min(innerWidth-menu.offsetWidth-8,box.left))+'px';
  menu.style.top=Math.max(8,Math.min(innerHeight-menu.offsetHeight-8,box.bottom+8))+'px';
  menuAnchor=anchor;
  anchor.setAttribute('aria-expanded',true);
  (current||menu.firstElementChild)?.focus();
}
document.addEventListener('pointerdown',e=>{
  if(menuAnchor&&!menu.contains(e.target)&&!menuAnchor.contains(e.target)) closeMenu();
});
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'||!menuAnchor) return;
  const anchor=menuAnchor;
  closeMenu();
  anchor.focus();
});
$('#speed').onclick=()=>openMenu($('#speed'),'速度',SPEEDS.map(rate=>({
  label:rate+'×',
  checked:Math.abs((state?.speed??1)-rate)<1e-6,
  pick:()=>call('set_speed',rate),
})));
// The bridge only steps one program at a time, so walk until the name lands.
async function pickProgram(name) {
  for(let step=0;step<PROGRAMS.length&&state&&state.program!==name;step++) {
    const result=await call('cycle_program');
    if(!result||result.error||result.closed) return;
  }
}
$('#program').onclick=()=>openMenu($('#program'),'音色',PROGRAMS.map(name=>({
  label:name,
  checked:state?.program===name,
  pick:()=>pickProgram(name),
})));
// Backing strip: toggles in place, so playing never pauses for a dialog.
const backingToggle=$('#backing-toggle'), backingPanel=$('#backing');
backingToggle.onclick=()=>{
  const open=backingPanel.hidden;
  backingPanel.hidden=!open;
  backingToggle.setAttribute('aria-expanded',open);
  backingToggle.classList.toggle('on',open);
  resize();
};
$('#close').onclick=()=>panel.close();
// The sheet floats, so a click outside its rect on any side (left, right, top, bottom) closes it.
panel.onclick=e=>{
  const r=panel.getBoundingClientRect();
  if(e.target===panel&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)) panel.close();
};
$('#import').onclick=async e=>{
  const b=e.currentTarget;
  b.disabled=true;
  const result=await call('import_score');
  b.disabled=false;
  if(result?.imported) panel.close();
};
$('#play-score').onclick=async e=>{
  const button=e.currentTarget;
  button.disabled=true;
  try {
    const result=await call('load_text_score',$('#score-text').value);
    if(result?.song_id==='paste') panel.close();
    else $('#score-text').focus();
  } finally {
    button.disabled=false;
  }
};
function showTab(name) {
  for(const tab of all('[role=tab]')) {
    const on=tab.dataset.tab===name;
    tab.setAttribute('aria-selected',on);
    tab.tabIndex=on?0:-1;
    $('#'+tab.getAttribute('aria-controls')).hidden=!on;
  }
}
for(const tab of all('[role=tab]')) {
  tab.onclick=()=>showTab(tab.dataset.tab);
  tab.onkeydown=e=>{
    if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight') return;
    const tabs=[...all('[role=tab]')];
    const next=tabs[(tabs.indexOf(tab)+(e.key==='ArrowRight'?1:tabs.length-1))%tabs.length];
    next.focus();
    showTab(next.dataset.tab);
  };
}
async function enterFreePlay() {
  if(state && !state.total) {
    if(panel.open) panel.close();
    return;
  }
  stopAutoplay();
  releaseAll();
  if((await call('enter_free_play'))?.song_id && panel.open) panel.close();
}
$('#free-play').onclick=enterFreePlay;
$('#library-free-play').onclick=enterFreePlay;
$('#adapt-keyboard').onclick=async e=>{
  const button=e.currentTarget;
  const preview=$('#adapt-preview'), field=$('#adapt-prompt');
  button.disabled=true;
  try {
    const {prompt,device_count}=await api.get_keyboard_adapt_prompt();
    field.value=prompt;
    preview.hidden=false;
    const count='检测到 '+device_count+' 个 USB HID 设备';
    try {
      await navigator.clipboard.writeText(prompt);
      notify(count+' · 提示词已复制');
    } catch {
      preview.open=true;
      field.focus();
      field.select();
      field.scrollIntoView({block:'nearest'});
      notify(count+' · 已选中提示词，请按 Ctrl+C 复制');
    }
  } catch {
    notify('生成提示词失败，请重试');
  } finally {
    button.disabled=false;
  }
};
$('#song-search').oninput=library;
function library() {
  const el=$('#song-list');
  const query=$('#song-search').value.trim().toLowerCase();
  let found=0;
  el.replaceChildren();
  for(const level of ['示范','导入','入门','进阶','经典','内置']) {
    const songs=state.songs.filter(x=>x.id!=='builtin-自由演奏'&&x.level===level&&
      (x.title.toLowerCase().includes(query)||x.level.includes(query)));
    if(!songs.length) continue;
    add(el,'h3',level);
    for(const song of songs) {
      const active=song.id===state.song_id;
      const b=add(el,'button',song.title,'song'+(active?' active':''));
      add(b,'span',active?'练习中':song.bpm+' BPM');
      b.onclick=async()=>{if((await call('select_song',song.id))?.song_id) panel.close()};
      found++;
    }
  }
  if(!found) add(el,'small','没有匹配的曲目，换个关键词试试','empty');
}
async function statistics() {
  const el=$('#stats');
  el.replaceChildren();
  const data=await api.get_stats();
  add(el,'strong','连续打卡 '+data.streak+' 天');
  add(el,'p','累计准确率 '+data.accuracy.toFixed(1)+'%');
  add(el,'h3','我的成就');
  const grid=add(el,'div','','badges');
  data.achievements.forEach((a,i)=>{
    const badge=add(grid,'div',a.name,a.unlocked?'earned':'');
    badge.title=(a.unlocked?'已获得 · ':'未获得 · ')+a.hint;
    badge.insertAdjacentHTML('afterbegin',icon(['dawn','piano','star','tempo','week','clean'][i]));
  });
  add(el,'h3','弱项键位 · 失误率');
  if(!data.weak.length) add(el,'small','完成一首曲子后，这里会显示练习记录。');
  for(const item of data.weak) {
    const row=add(el,'div',item.key,'heat');
    const bar=add(row,'progress');
    bar.max=100;
    bar.value=100-item.accuracy;
    add(row,'span',Math.round(bar.value)+'%');
  }
}
for(const b of all('[data-panel]')) b.onclick=()=>{
  stopAutoplay();
  releaseAll();
  call('pause_timing');
  const name=b.dataset.panel;
  $('#heading').textContent={library:'曲库',settings:'设置',stats:'统计与成就'}[name];
  for(const section of all('dialog section')) section.hidden=section.id!==name;
  $('#import').hidden=name==='stats';
  if(name==='library') { $('#song-search').value=''; library(); }
  if(name==='settings') showTab('practice');
  if(name==='stats') statistics();
  panel.showModal();
  panel.scrollTop=0;
};
// 3-step luxury onboarding guide (auto-opens once on first visit).
const WELCOME_KEY='lumenpiano_onboarded_v1';
const WELCOME_STEPS=[
  {
    title:'用你的键盘，弹响深海蓝眼泪',
    lead:'不需要额外设备，打开就能直接弹奏；支持钢琴琴键与电脑键盘双视图切换。',
    items:[
      ['26 个白键与 18 个黑键','字母键 Z–M / A–L / Q–P 对应 C3–G6 白键，数字与符号键 1–5 / 6–0 / - = 弹奏核心黑键，也可直接用鼠标点击任意琴键。'],
      ['自由演奏 & 伴奏台','点「自由演奏」后可用「循环录音」录下乐句，再叠弹主旋律。展开「伴奏」可加入鼓点与和弦。'],
      ['随时切换键位视图','在「设置 → 练习」里可在「钢琴琴键 / 电脑键盘」之间自由切换，并支持单双手、跟拍与 A–B 循环。'],
    ],
  },
  {
    title:'海量乐谱，粘贴或 MP3 都能弹',
    lead:'除了内置 14+ 分级曲目与《晨光》示范，你喜欢的任何旋律都能轻松带进来。',
    items:[
      ['MIDI / MusicXML 严格节奏导入','曲库底部导入 .mid / .musicxml，完整保留原曲多段变速节奏，升降音跟随黑键高亮。'],
      ['字母谱 / 简谱粘贴即弹','在曲库展开「粘贴字母谱 / 简谱」，直接粘入 AAGGHHG- 或 1 1 5 5 6 6 5 - 立刻开弹。'],
      ['MP3 / 音频一键转 MIDI','曲库内置 Basic Pitch 入口，把喜欢的 MP3 拖进网页转成 .mid，再导入即可跟弹。'],
    ],
  },
  {
    title:'三角钢琴音色 & 实体键盘同步灯效',
    lead:'一步升级演奏质感，让你的桌面机械键盘也跟着旋律亮起来。',
    items:[
      ['SoundFont (.sf2) 真实钢琴音色','把免费 .sf2 音色库放进程序旁边的 soundfonts/ 目录，或在「设置 → 音频与硬件」加载，即刻告别系统合成器。'],
      ['T88 有线 & OpenRGB 通用灯效','在「设置 → 音频与硬件」可切换 T88 有线或 OpenRGB 通用键盘；无灯光设备关掉实体灯照常弹奏。'],
      ['AI 辅助适配你的专属键盘','其他品牌 RGB 键盘可在设置里点击「适配我的键盘」，一键复制带本机 HID 参数的提示词给你的 AI 助手自动适配。'],
    ],
  },
];
let welcomeIndex=0;
function renderWelcome() {
  const step=WELCOME_STEPS[welcomeIndex];
  $('#welcome-title').textContent=step.title;
  $('#welcome-lead').textContent=step.lead;
  const list=$('#welcome-list');
  list.replaceChildren();
  for(const [head,desc] of step.items) {
    const li=add(list,'li');
    add(li,'b',head);
    add(li,'span',desc);
  }
  const dots=$('#welcome-dots');
  dots.replaceChildren();
  WELCOME_STEPS.forEach((_,i)=>add(dots,'i','',i===welcomeIndex?'active':''));
  $('#welcome-prev').hidden=welcomeIndex===0;
  $('#welcome-next').textContent=welcomeIndex===WELCOME_STEPS.length-1?'开始弹奏':'下一步';
}
function openWelcome(step=0) {
  stopAutoplay();
  releaseAll();
  if(panel.open) panel.close();
  welcomeIndex=step;
  renderWelcome();
  welcomeBackdrop.hidden=false;
  $('#welcome-next').focus();
}
function closeWelcome() {
  welcomeBackdrop.hidden=true;
  try { localStorage.setItem(WELCOME_KEY,'1'); } catch {}
}
$('#welcome-skip').onclick=closeWelcome;
$('#welcome-prev').onclick=()=>{ if(welcomeIndex>0){ welcomeIndex--; renderWelcome(); } };
$('#welcome-next').onclick=()=>{
  if(welcomeIndex<WELCOME_STEPS.length-1){ welcomeIndex++; renderWelcome(); }
  else closeWelcome();
};
welcomeBackdrop.onclick=e=>{ if(e.target===welcomeBackdrop) closeWelcome(); };
$('#open-welcome').onclick=()=>openWelcome(0);
try {
  if(!localStorage.getItem(WELCOME_KEY)) setTimeout(()=>{if(!tour.open) openWelcome(0)},450);
} catch {}

const tourFrame=tour.querySelector('iframe');
$('#tours').onclick=()=>{
  closeMenu();
  stopAutoplay();
  releaseAll();
  if(api) call('pause_timing');
  tour.showModal();
  tourFrame.src='guides/index.html';
  tourFrame.focus();
};
window.addEventListener('message',event=>{
  if(event.source===tourFrame.contentWindow && event.data==='close-preview') tour.close();
});
tour.onclose=()=>{
  tourFrame.removeAttribute('src');
  $('#tours').focus();
};

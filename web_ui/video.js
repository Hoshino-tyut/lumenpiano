'use strict';

const performanceVideo=(()=>{
  const button=$('#record-video'), label=button.querySelector('span');
  const options=$('#video-options'), settings=$('#video-settings');
  const quality=$('#video-size'), mark=$('#video-mark'), score=$('#video-sheet');
  const player=videoPreview.querySelector('video'), download=videoPreview.querySelector('a');
  const last=$('#last-video');
  let take=null, url=null, resumeLoop=false, encoderReady=false;
  const pad=n=>String(n).padStart(2,'0');
  const timestamp=seconds=>pad(Math.floor(seconds/60))+':'+pad(Math.floor(seconds%60));

  for(const input of [quality,mark,score]) {
    try {
      const saved=localStorage.getItem(input.id);
      if(input===quality) input.value=saved==='1080'?'1080':'720';
      else if(saved!==null) input.checked=saved==='true';
    } catch {}
    input.onchange=()=>{
      try { localStorage.setItem(input.id,input===quality?input.value:input.checked); } catch {}
    };
  }
  settings.onbeforetoggle=e=>{
    if(e.newState!=='open') return;
    const r=options.getBoundingClientRect();
    settings.style.left=Math.max(8,Math.min(innerWidth-272,r.right-264))+'px';
    settings.style.top=(r.bottom+16)+'px';
  };
  function preview() {
    stopAutoplay();
    releaseAll();
    call('pause_timing');
    player.currentTime=0;
    videoPreview.showModal();
  }
  player.onplay=()=>{
    if(state.looper?.mode==='playing'&&!resumeLoop) {
      resumeLoop=true;
      call('looper','pause');
    }
  };
  videoPreview.onclose=()=>{
    player.pause();
    if(resumeLoop) call('looper','resume');
    resumeLoop=false;
  };
  videoPreview.querySelector('button').onclick=()=>videoPreview.close();
  last.onclick=()=>{ settings.hidePopover(); preview(); };

  // Work in a fixed 1280 × 720 stage. Measure DOM keys only after layout
  // changes. Ignore their CSS press transforms to keep resting positions stable.
  function layout() {
    const keys=$('#keys'), top=pianoView?520:464;
    const sy=(692-top)/keys.offsetHeight, sx=1280/width;
    const caps=Object.entries(keycaps).map(([key,b])=>({
      key,b,black:b.classList.contains('ebony'),x:centers[key]*sx,
      y:top+(b.parentElement.offsetTop-keys.offsetTop+b.offsetTop)*sy,
      w:b.offsetWidth*sx,h:b.offsetHeight*sy,
      octave:b.querySelector('.octave')?.textContent,
    }));
    caps.sort((a,b)=>a.black-b.black);
    return {top,caps};
  }

  function rect(c,x,y,w,h,r) {
    c.beginPath();
    c.roundRect(x,y,w,h,r);
    c.fill();
  }

  function keyboard(c,t,now) {
    const active=new Set();
    for(const voice of t.audio.voices.values()) if(voice.down) active.add(voice.key);
    c.textAlign='center';
    c.textBaseline='middle';
    for(const {key,b,x,y,w,h,black,octave} of t.layout.caps) {
      const down=b.classList.contains('down')||active.has(key);
      const wrong=b.classList.contains('wrong'), lit=down||wrong||b.classList.contains('next');
      const color=wrong?'#ff6584':LEFT.has(key)?'#60c6ff':'#ffac63';
      if(down) t.hits.set(key,now);
      const fade=Math.min(1,Math.max(0,1-(now-(t.hits.get(key)??-1000))/260));
      const top=y+fade*3;
      if(fade && pianoView) {
        const beam=c.createLinearGradient(0,y-150,0,y);
        beam.addColorStop(0,color+'00');
        beam.addColorStop(1,color+'94');
        c.fillStyle=beam;
        c.globalAlpha=fade;
        c.fillRect(x-w*.43,y-150,w*.86,150);
        c.globalAlpha=1;
      }
      const g=c.createLinearGradient(0,top,0,top+h);
      g.addColorStop(0,black?'#1c2637':'#344e69');
      g.addColorStop(.5,black?'#060912':'#142239');
      g.addColorStop(1,lit?color:black?'#151c28':'#263952');
      c.fillStyle=g;
      c.shadowColor=lit?color:black?'#000b':'transparent';
      c.shadowBlur=lit?17:black?6:0;
      rect(c,x-w/2,top,w,h,black?4:7);
      c.shadowBlur=0;
      if(fade) {
        c.globalAlpha=fade*.83;
        c.fillStyle=color;
        c.fill();
        c.globalAlpha=1;
      }
      c.strokeStyle=lit?color:black?'#030610':'#c1e2ff42';
      c.stroke();
      c.fillStyle=down?'#041427':lit?'white':black?'#b3c2db':'#deefff';
      c.font=black?'600 12px "Segoe UI"':'500 19px "Segoe UI"';
      c.fillText(key,x,top+(pianoView?h-(black?18:32):h/2));
      if(octave) {
        c.font='11px "Segoe UI"';
        c.fillText(octave,x,top+h-12);
      }
    }
  }

  // Cache a self-contained raster of the same SVG as the live score. No DOM
  // screenshots, external assets or per-frame SVG parsing.
  function sheetImage(t) {
    if(!t.score||sheet.hidden) return null;
    if(t.sheetKey!==sheetKey) {
      t.sheetKey=sheetKey;
      const svg=sheetSvg.cloneNode(true);
      svg.setAttribute('width',Math.round(sheetSvg.viewBox.baseVal.width*2));
      svg.setAttribute('height',176);
      svg.setAttribute('text-anchor','middle');
      svg.setAttribute('font-family','Segoe UI, sans-serif');
      svgPart(svg,'style',{},'.left{color:#76bdff}.right{color:#ffb375}.past{opacity:.32}.next{opacity:.84}.backing{opacity:.38}.playing .left{color:#a1ddff}.playing .right{color:#ffd1a4}');
      const image=new Image();
      image.onload=()=>{ if(t.pending===image) t.sheet=image; };
      t.pending=image;
      image.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(new XMLSerializer().serializeToString(svg));
    }
    return t.sheet;
  }

  function paint(t,now) {
    const c=t.brush;
    t.layout??=layout();
    const {top}=t.layout;
    c.fillStyle=t.background;
    c.fillRect(0,0,1280,720);
    const oceanHeight=top*height/line;
    c.drawImage(sea,0,0,1280,oceanHeight);
    keyboard(c,t,now);
    const image=sheetImage(t);
    if(image) {
      const h=Math.min(100,1176*image.height/image.width), w=h*image.width/image.height;
      c.fillStyle='#081425df';
      rect(c,34,50,1212,h+12,14);
      c.drawImage(image,(1280-w)/2,56,w,h);
    }
    if(t.mark) {
      c.textAlign='right';
      c.font='500 17px "Segoe UI","Microsoft YaHei UI"';
      c.fillStyle='#c5e3f1bc';
      c.fillText('拾光琴  LumenPiano',1244,29);
    }
  }

  function draw(now) {
    const t=take;
    if(!t || (!t.started&&!t.warming) || now+2<t.next || !line || !width) return;
    t.next=Math.max(t.next+1000/30,now+12);
    try {
      paint(t,now);
      if(t.warming) return;
      const time=timestamp((now-t.started)/1000);
      if(!t.stopping && label.textContent!==time) label.textContent=time;
    } catch(error) { fail(t,error); }
  }

  function cleanup(t) {
    clearInterval(t.timer);
    for(const track of t.stream?.getTracks()||[]) track.stop();
    t.context?.close();
    take=null;
    label.textContent='录视频';
    button.title='录制演奏视频';
    button.setAttribute('aria-label','录视频');
    button.setAttribute('aria-pressed','false');
    button.disabled=options.disabled=false;
  }

  function fail(t,error) {
    if(t!==take) return;
    if(t.recorder) {
      t.recorder.onstop=null;
      if(t.recorder.state!=='inactive') t.recorder.stop();
    }
    if(t.connected) api.video_events('stop').catch(()=>{});
    cleanup(t);
    notify('录制失败 · '+error.message);
  }

  // Chromium emits a live WebM segment without Duration. Only modify its
  // unindexed, unknown-size Segment with a 1 ms timecode scale. Leave other
  // muxers intact and share the original payload instead of copying the movie.
  async function withDuration(blob,milliseconds) {
    const bytes=new Uint8Array(await blob.slice(0,128).arrayBuffer());
    const matches=(i,pattern)=>pattern.every((byte,j)=>bytes[i+j]===byte);
    if(!matches(0,[0x1a,0x45,0xdf,0xa3])||!(bytes[4]&128)) return blob;
    const segment=5+(bytes[4]&127);
    if(!matches(segment,[0x18,0x53,0x80,0x67,1,255,255,255,255,255,255,255,0x15,0x49,0xa9,0x66])) return blob;
    const size=segment+16;
    if(bytes[size]<128 || bytes[size]>243 || !matches(size+1,[0x2a,0xd7,0xb1,0x83,0x0f,0x42,0x40])) return blob;
    const end=size+1+(bytes[size]&127);
    if(!matches(end,[0x16,0x54,0xae,0x6b])) return blob;
    for(let i=size+1;i<end;i++) if(matches(i,[0x44,0x89])) return blob;
    const duration=new Uint8Array(11);
    duration.set([0x44,0x89,0x88]);
    new DataView(duration.buffer).setFloat64(3,milliseconds);
    bytes[size]+=duration.length;
    return new Blob([bytes.subarray(0,end),duration,blob.slice(end)],{type:blob.type});
  }

  async function finish(t) {
    if(t!==take) return;
    if(!t.duration) {
      fail(t,new Error('录制意外中断，请重试'));
      return;
    }
    t.started=null;
    let blob=new Blob(t.parts,{type:'video/webm'});
    try { blob=await withDuration(blob,t.duration); } catch { /* Original stream remains playable. */ }
    cleanup(t);
    if(!blob.size) { notify('没有录到画面，请重试'); return; }
    if(url) URL.revokeObjectURL(url);
    url=URL.createObjectURL(blob);
    player.src=download.href=url;
    const date=new Date();
    download.download='LumenPiano-'+date.getFullYear()+pad(date.getMonth()+1)+pad(date.getDate())+
      '-'+pad(date.getHours())+pad(date.getMinutes())+pad(date.getSeconds())+'.webm';
    videoPreview.querySelector('small').textContent=
      t.size+'p · '+(blob.size/1048576).toFixed(1)+' MB'+(t.audio.sounded?'':' · 未检测到演奏声音')+
      (t.hidden?' · 窗口隐藏，已停止录制':'');
    last.hidden=false;
    preview();
  }

  async function poll(t) {
    if(t.pendingAudio||t.stopping) return;
    try {
      t.pendingAudio=api.video_events('read');
      const batch=await t.pendingAudio;
      if(t===take) t.audio.accept(batch);
    } catch(error) { fail(t,error); }
    finally { t.pendingAudio=null; }
  }

  async function start() {
    const t=take={size:Number(quality.value),mark:mark.checked,score:score.checked,
      hits:new Map(),parts:[],next:0};
    button.disabled=options.disabled=true;
    label.textContent='准备中';
    try {
      const canvas=document.createElement('canvas');
      const mimeType=window.MediaRecorder && ['video/webm;codecs=vp8,opus','video/webm;codecs=vp9,opus','video/webm']
        .find(type=>MediaRecorder.isTypeSupported(type));
      if(!mimeType||!canvas.captureStream||!window.AudioContext)
        throw new Error('当前环境不支持 WebM 录制，请更新 WebView2');
      canvas.height=t.size;
      canvas.width=t.size*16/9;
      t.brush=canvas.getContext('2d',{alpha:false});
      t.brush.scale(t.size/720,t.size/720);
      t.background=t.brush.createLinearGradient(0,0,0,720);
      t.background.addColorStop(0,'#02050c');
      t.background.addColorStop(.72,'#04132a');
      t.background.addColorStop(1,'#030711');
      t.context=new AudioContext({sampleRate:48000});
      await t.context.resume();
      if(t!==take) return;
      t.audio=new VideoAudio(t.context,t.hits);
      // The ocean rAF loop already throttles composition. A second capture
      // clock would drop frames whenever a paint missed its sampling tick.
      t.stream=canvas.captureStream();
      t.stream.addTrack(t.audio.output.stream.getAudioTracks()[0]);
      // Edge may stall the first video frames while initializing hardware
      // encoding. Discard this short silent preroll before starting the timer.
      if(!encoderReady) {
        const warmup=t.recorder=new MediaRecorder(t.stream,{mimeType});
        warmup.onerror=e=>fail(t,e.error||new Error('编码器不可用'));
        warmup.start();
        t.warming=true;
        await new Promise(resolve=>setTimeout(resolve,1400));
        if(t!==take) return;
        t.warming=false;
        warmup.stop();
        encoderReady=true;
      }
      const recorder=t.recorder=new MediaRecorder(t.stream,{
        mimeType,videoBitsPerSecond:t.size===720?5000000:9000000,audioBitsPerSecond:160000
      });
      recorder.ondataavailable=e=>{ if(e.data.size) t.parts.push(e.data); };
      recorder.onerror=e=>fail(t,e.error||new Error('编码器不可用'));
      recorder.onstop=()=>finish(t);
      t.connected=true;
      const initial=await api.video_events('start');
      if(t!==take) return;
      recorder.start(1000);
      t.started=performance.now();
      t.audio.accept(initial);
      t.next=t.started;
      draw(t.started);
      if(t!==take) return;
      t.timer=setInterval(()=>poll(t),24);
      button.disabled=false;
      button.title='停止录制并预览';
      button.setAttribute('aria-label',button.title);
      button.setAttribute('aria-pressed','true');
    } catch(error) { fail(t,error); }
  }

  async function stop(t) {
    button.disabled=t.stopping=true;
    clearInterval(t.timer);
    label.textContent='生成中';
    try {
      await t.pendingAudio;
      if(t!==take) return;
      t.audio.accept(await api.video_events('stop'));
      t.audio.fadeOut();
      t.connected=false;
      // Flush the final attacks and Opus packet before stopping both tracks.
      await new Promise(resolve=>setTimeout(resolve,130));
      if(t===take) {
        t.duration=performance.now()-t.started;
        t.recorder.stop();
      }
    } catch(error) { fail(t,error); }
  }

  button.onclick=()=>take?stop(take):start();
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden||!take||take.stopping) return;
    if(!take.started) { fail(take,new Error('请保持演奏窗口可见')); return; }
    take.hidden=true;
    stop(take);
  });
  window.addEventListener('pagehide',()=>{ if(url) URL.revokeObjectURL(url); });
  return {draw,invalidateKeys(){ if(take) take.layout=null; }};
})();

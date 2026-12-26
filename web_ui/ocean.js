// Additive illumination uses cached textures, so no per-particle gradients.
const sea=$('canvas'), ctx=sea.getContext('2d');
const rand=Math.random, sin=Math.sin, tau=2*Math.PI;
const reduce=matchMedia('(prefers-reduced-motion: reduce)');
let width,height,line,scale;
const particles=[], waves=[];
const dust=Array.from({length:560},()=>[rand(),rand(),rand(),rand()*tau]);
function texture(rgb,power) {
  const c=document.createElement('canvas');
  c.width=c.height=128;
  const brush=c.getContext('2d');
  const g=brush.createRadialGradient(64,64,0,64,64,64);
  for(let i=0;i<=32;i++) g.addColorStop(i/32,`rgba(${rgb},${(1-i/32)**power})`);
  brush.fillStyle=g;
  brush.fillRect(0,0,128,128);
  return c;
}
const mist=texture('0,108,255',2.5), foam=texture('0,233,255',2), pearl=texture('185,255,255',1.5);
function glow(sprite,x,y,rx,ry,a) {
  ctx.globalAlpha=Math.min(1,Math.max(0,a));
  ctx.drawImage(sprite,x-rx,y-ry,rx*2,ry*2);
}
function resize() {
  width=innerWidth; height=innerHeight;
  const d=devicePixelRatio;
  sea.width=Math.round(width*d);
  sea.height=Math.round(height*d);
  ctx.setTransform(d,0,0,d,0,0);
  line=$('footer').getBoundingClientRect().top-height*.065;
  scale=Math.min(width/1280,height/800);
  for(const [k,b] of Object.entries(keycaps)){
    const r=b.getBoundingClientRect();
    centers[k]=r.x+r.width/2;
  }
}
window.onresize=resize;
function spawn(x,y,cloud,trail=false) {
  const speed=trail?16+rand()*40:65+rand()**1.6*390;
  const life=trail?.28+rand()*.48:.55+rand()*1.45;
  particles.push({x,y,age:0,life,phase:rand()*tau,
    vx:(rand()-.5)*(trail?22:145),vy:speed*(cloud?.74:1),
    r:cloud?(trail?12:34)+rand()*(trail?16:48):.7+rand()**3*3.6,cloud,trail});
}
function burst(x) {
  if(reduce.matches) return;
  const count=60+Math.floor(rand()*61);
  for(let i=0;i<count;i++) spawn(x,line,false);
  for(let i=0;i<12;i++) spawn(x+(rand()-.5)*36,line,true);
  waves.push({x,age:0});
  if(waves.length>12) waves.shift();
}
function plume(dt,t) {
  if(particles.length>2400) particles.splice(0,particles.length-2400);
  for(let i=particles.length-1;i>=0;i--) {
    const p=particles[i];
    p.age+=dt;
    if(p.age>=p.life) {
      particles[i]=particles.at(-1);
      particles.pop();
      continue;
    }
    const f=p.age/p.life, fade=(1-f)**1.6;
    const curl=sin(p.y*.036+t*3)+sin(p.phase+f*9);
    p.vy+=((p.trail?9:26)-p.vy*1.55)*dt;
    p.vx*=1-dt*1.5;
    p.x+=(p.vx+curl*(p.trail?9:34))*dt*scale;
    p.y-=p.vy*dt*scale;
    const r=p.r*scale*(p.cloud?.65+f:1);
    if(p.cloud) {
      glow(mist,p.x,p.y,r,r*1.45,fade*(p.trail?.22:.43));
      if(!p.trail) glow(foam,p.x,p.y,r*.56,r*1.18,fade*.32);
    }
    else {
      glow(foam,p.x,p.y,r*3,r*3,fade*.46);
      glow(pearl,p.x,p.y,r,r*1.35,fade);
    }
  }
}
function surface(t,dt) {
  glow(mist,width*.5,line,width*.96,height*.41,.62);
  glow(foam,width*.51,line,width*.76,52*scale,.45);
  for(let i=waves.length-1;i>=0;i--) {
    const w=waves[i];
    w.age+=dt;
    if(w.age>1.6){waves.splice(i,1);continue}
    const f=1-w.age/1.6;
    glow(foam,w.x,line,(140+400*w.age)*scale,86*scale,f*f);
    glow(mist,w.x,line-35*scale,175*scale,240*scale,f);
    glow(pearl,w.x,line,95*scale,16*scale,f);
  }
  // Sample the impulse field once per column, shared by all wave filaments.
  const field=[];
  for(let x=0;x<=width+5;x+=5) {
    let h=0;
    for(const w of waves) {
      const u=Math.abs(x-w.x)/scale-w.age*245;
      h+=sin(u*.067)*Math.exp(-u*u/6000)*(1-w.age/1.6)*13;
    }
    field.push(h);
  }
  for(let j=0;j<32;j++) {
    const z=j/31;
    ctx.beginPath();
    for(let i=0;i<field.length;i++) {
      const x=i*5;
      const a=sin(x*.010+t*.66+z*4), b=sin(x*.017-t*.82+z*2);
      const swell=6+16*(.5+.5*sin(x*.008-t*.5));
      ctx.lineTo(x,line+scale*(field[i]+(a+.48*b)*swell*(.25+z*.84)+sin(x*.033+t+z*5)*2));
    }
    ctx.lineWidth=(j===0?1.8:.85)*scale;
    ctx.globalAlpha=j===0?.86:.065+.15*(1-z)**3;
    ctx.strokeStyle=j<9?'#53f5ff':'#087bfa';
    ctx.stroke();
  }
  for(const [u,v,r,p] of dust) {
    const x=u*width+sin(t+p)*9;
    const y=line+scale*((v-.5)*r*70+sin(u*15+t)*12);
    glow(foam,x,y,1+3*r,1+r,.4+.35*sin(p+t*2));
    if(r>.8) glow(mist,x,y+10*v,12,28,.28);
  }
}
function falling(t,dt) {
  if(!state) return;
  const step=Math.max(48,(line-height*.115)/5.6);
  travel=Math.max(0,travel-dt*state.bpm*state.speed/30*Math.max(1,travel));
  if(reduce.matches) travel=0;
  const size=Math.max(14,21*scale);
  ctx.font='600 '+Math.round(size*.92)+'px "Segoe UI"';
  ctx.textAlign='center';
  ctx.textBaseline='middle';
  state.upcoming.forEach((group,i)=>{
    const y=line-size-(i+travel)*step;
    if(y<60) return;
    const alpha=Math.min(1,(y-60)/90);
    for(const k of group) {
      // The bottom and middle rows share columns. Separate stacked chord notes.
      const stack=[...group].filter(other=>Math.abs(centers[other]-centers[k])<1);
      const x=centers[k]+(stack.indexOf(k)-(stack.length-1)/2)*size*2.05;
      const s=size*(i?.86:1);
      const light=i?.52:1;
      const opacity=alpha*(y<height*.21 && (x<width*.27 || x>width*.81) ? .12 : 1);
      if(!reduce.matches && rand()<dt*45) spawn(x+(rand()-.5)*s,y-7,rand()<.3,true);
      glow(mist,x,y-s,3*s,5*s,opacity*light*.74);
      glow(foam,x,y,2.1*s,2.4*s,opacity*light);
      for(let n=0;n<14;n++) {
        const f=n/14;
        glow(foam,x+sin(t*3+n*.3)*s*f*.32,y-s*(.6+f*2.5),s*(1-f*.8),s,opacity*(1-f)*.19);
      }
      if(!i) {
        glow(foam,x,line,145*scale,50*scale,1);
        glow(pearl,x,line,74*scale,9*scale,.94);
      }
      ctx.globalAlpha=opacity;
      ctx.globalCompositeOperation='source-over';
      ctx.fillStyle=i?'#064265ec':'#a6ffff';
      ctx.strokeStyle=i?'#69ecff':'#eeffff';
      ctx.lineWidth=1.5;
      ctx.beginPath();
      ctx.arc(x,y,s,0,tau);
      ctx.fill();ctx.stroke();
      ctx.fillStyle=i?'#f1ffff':'#00304e';
      ctx.fillText(k,x,y-1);
      ctx.globalCompositeOperation='lighter';
    }
  });
}
function frame(now) {
  const dt=Math.min(.05,(now-lastTime)/1000);
  lastTime=now;
  const t=reduce.matches?0:now*.001;
  ctx.clearRect(0,0,width,height);
  ctx.globalCompositeOperation='lighter';
  glow(mist,width*.48,line*.3,width*.68,line*1.16,.19);
  for(const [u,v,r,p] of dust) {
    const x=u*width+sin(p+t*.38)*22, y=((v+1-t*.009*r%1)%1)*line;
    glow(pearl,x,y,1+r,1+r,.12+.35*r+.1*sin(t+p));
    if(r>.91) glow(mist,x,y,8,8,.45);
  }
  surface(t,dt);
  plume(dt,t);
  falling(t,dt);
  requestAnimationFrame(frame);
}
resize();
requestAnimationFrame(frame);
window.addEventListener('pywebviewready',async()=>{
  api=window.pywebview.api;
  await call('get_state');
  setInterval(()=>{if(state?.lights) call('get_state')},1500);
},{once:true});


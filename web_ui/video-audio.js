'use strict';

// A private Web Audio bus for MediaRecorder. Never connect it to the speakers:
// monitoring stays on Python's selected SoundFont / WinMM device.
class VideoAudio {
  constructor(context,hits) {
    this.context=context;
    this.hits=hits;
    this.output=context.createMediaStreamDestination();
    this.bus=context.createDynamicsCompressor();
    this.bus.threshold.value=-15;
    this.bus.knee.value=10;
    this.bus.ratio.value=6;
    this.bus.attack.value=.003;
    this.bus.release.value=.18;
    this.master=context.createGain();
    this.bus.connect(this.master).connect(this.output);
    this.voices=new Map();
    this.waves=new Map();
    this.noise=context.createBuffer(1,Math.ceil(context.sampleRate*.22),context.sampleRate);
    const data=this.noise.getChannelData(0);
    for(let i=0;i<data.length;i++) data[i]=Math.random()*2-1;
    this.sustain=false;
    this.sounded=false;
  }

  wave(program) {
    if(!this.waves.has(program)) {
      // GM programs used by the desktop bridge, coefficients from the fundamental up.
      const harmonics={
        0:[1,.55,.26,.14,.07,.09,.035,.02,.03,.012],
        4:[1,.19,.06,.015,.02],
        10:[1,.03,.35,.02,.08,.14],
        19:[1,.65,.34,.45,.02,.18,.01,.09],
        48:[1,.65,.49,.37,.32,.26,.2,.14,.12,.1,.08,.06],
        24:[1,.64,.21,.03,.14,.06,.02,.05]
      };
      const imag=new Float32Array([0,...(harmonics[program]||harmonics[0])]);
      this.waves.set(program,this.context.createPeriodicWave(new Float32Array(imag.length),imag));
    }
    return this.waves.get(program);
  }

  release(id,time) {
    const v=this.voices.get(id);
    if(!v) return;
    const end=Math.max(time,v.start+.025);
    v.gain.cancelAndHoldAtTime(end);
    v.gain.setTargetAtTime(0,end,.035);
    for(const source of v.sources) source.stop(end+.22);
    this.voices.delete(id);
  }

  note(id,key,pitch,program,time) {
    this.release(id,time);
    const ctx=this.context, freq=440*2**((pitch-69)/12);
    const env=ctx.createGain(), tone=ctx.createBiquadFilter();
    const steady=program===19||program===48;
    tone.frequency.setValueAtTime(Math.min(18000,1800+freq*10),time);
    if(!steady) tone.frequency.setTargetAtTime(Math.min(18000,freq*2.4+240),time,.14);
    tone.Q.value=-3;
    tone.connect(env).connect(this.bus);
    const amp=env.gain, peak=.19;
    amp.setValueAtTime(0,time);
    amp.linearRampToValueAtTime(peak,time+(program===48?.075:.006));
    if(!steady) {
      amp.exponentialRampToValueAtTime(peak*.52,time+.22);
      const decay=program===24?.65:program===10?.9:Math.max(.7,1.7-(pitch-60)*.028);
      amp.setTargetAtTime(0,time+.22,decay);
    }
    const sources=[];
    for(const cents of [-2,2]) {
      const source=ctx.createOscillator();
      source.setPeriodicWave(this.wave(program));
      source.frequency.value=freq;
      source.detune.value=cents;
      source.connect(tone);
      source.start(time);
      sources.push(source);
    }
    this.voices.set(id,{key,sources,gain:amp,start:time,down:true});
  }

  drum(pitch,velocity,time) {
    const ctx=this.context, env=ctx.createGain();
    let duration=.055, level=.14;
    if(pitch===38||pitch===42) {
      const noise=ctx.createBufferSource(), filter=ctx.createBiquadFilter();
      noise.buffer=this.noise;
      filter.type='highpass';
      filter.frequency.value=pitch===42?6800:1100;
      duration=pitch===42?.072:.19;
      level=pitch===42?.13:.25;
      noise.connect(filter).connect(env);
      noise.start(time);
      noise.stop(time+duration);
    } else {
      const osc=ctx.createOscillator();
      if(pitch===36) {
        duration=.21;
        level=.42;
        osc.frequency.setValueAtTime(158,time);
        osc.frequency.exponentialRampToValueAtTime(46,time+.075);
      } else osc.frequency.value=pitch===76?1360:920;
      osc.connect(env);
      osc.start(time);
      osc.stop(time+duration);
    }
    env.connect(this.bus);
    env.gain.setValueAtTime(level*velocity/127,time);
    env.gain.exponentialRampToValueAtTime(.0001,time+duration);
  }

  accept(batch) {
    if(batch.inactive) throw new Error('音频录制已中断，请重新录制');
    // Schedule each batch against a fresh monotonic clock sample. A short
    // lookahead preserves intervals without accumulating polling drift.
    const now=this.context.currentTime;
    for(const [stamp,kind,value,channel,program,key] of batch.events) {
      const time=Math.max(now,now+.018+(stamp-batch.now));
      const id=channel+':'+value;
      if(kind==='on') {
        this.note(id,key,value,program,time);
        this.hits.set(key,performance.now());
        this.sounded=true;
      } else if(kind==='drum') {
        this.drum(value,channel,time);
        this.sounded=true;
      } else if(kind==='off') {
        const voice=this.voices.get(id);
        if(voice && !channel && this.sustain) voice.down=false;
        else this.release(id,time);
      } else if(kind==='reset'||kind==='sustain') {
        this.sustain=value;
        for(const [index,v] of this.voices) {
          if(kind==='reset'||(!value&&!v.down)) this.release(index,time);
        }
      }
    }
  }

  fadeOut() {
    // Avoid a click when the user stops in the middle of a held chord.
    const now=this.context.currentTime;
    this.master.gain.setValueAtTime(1,now+.025);
    this.master.gain.linearRampToValueAtTime(0,now+.095);
  }
}

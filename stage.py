"""Canvas presentation. Hit regions and keyboard focus follow the visible controls."""
import tkinter as tk
from tkinter import font
from time import perf_counter
import surfaces as fx
import hand_colors as hands
import practice
import notation
from midi_import import pitch_name
from fingering import format_fingering

from motion import W, H, Flow, PITCH, REPEAT_HEIGHT
STRIKE=354
BG="#01050d"
NAV="#181c22"
CARD="#112858"
LINE="#303640"
TEXT="#f4f6f8"
MUTED="#b4c9ef"
MINT="#53ddff"
RED="#ff7485"
PURPLE="#bfabff"
INK="#10241e"
NEUTRAL="#6f8fc4"
IDLE_SECONDS=3.0


def blend(a,b,t):
    return "#%02x%02x%02x"%tuple(round(x*(1-t)+y*t) for x,y in zip(hands.rgb(a),hands.rgb(b)))


def readable(color):
    r,g,b=hands.rgb(color)
    return blend(color,"#ffffff",.5) if 299*r+587*g+114*b<116000 else color


class Stage:
    def __init__(self,p):
        self.p=p
        self.c=p.canvas
        self.fonts={}
        self.regions=[]
        self.images=fx.Surfaces(self.c)
        self.menu=None
        self.animation=None
        self.last_song=None
        self.flow=Flow()
        self.bursts={}
        self.flash=None
        self.layout=None
        self.notes={}
        self.active_pos=None
        self.key_styles={}
        self.spark_state=None
        self.progress_state=None
        self.beat_reset=None
        self.immersive=False
        self.last_activity=perf_counter()
        self.idle_job=self.c.after(400,self.idle_check)
        self.warm_job=None
        self.warm_state=None
        self.positions={}
        self.c.bind("<Destroy>",lambda event:self.dispose())
        self.c.bind("<Button-3>",self.dismiss)
        self.focus=None
        self.pointer=None
        self.c.bind("<Motion>",self.motion)
        self.c.bind("<Leave>",lambda e:self.motion(None))
        self.c.bind("<Button-1>",self.click)
        self.c.bind("<ButtonRelease-1>",lambda e:self.motion(e))
        p.root.bind("<Tab>",self.tab)
        p.root.bind("<Return>",self.activate)
        p.root.bind("<Escape>",self.escape)

    def escape(self,event):
        self.focus=None
        self.reveal()
        if self.menu:
            self.dismiss()
        elif self.p.fullscreen:
            self.p.toggle_fullscreen()
        self.p.silence()
        self.p.schedule_accompaniment()
        self.highlight()

    def tab(self,e):
        if not self.regions:
            return "break"
        delta=-1 if e.state & 1 else 1
        self.focus=((self.focus if self.focus is not None else (-1 if delta>0 else 0))+delta)%len(self.regions)
        self.highlight()
        return "break"

    def activate(self,e):
        if self.focus is not None and self.focus<len(self.regions):
            self.regions[self.focus][-1]()
            self.p.release(e)
            return "break"

    def locate(self):
        if self.pointer:
            x,y=self.pointer
            for i,(a,b,w,h,_) in enumerate(self.regions):
                if a<=x<a+w and b<=y<b+h:
                    return i

    def click(self,e):
        self.last_activity=perf_counter()
        if self.immersive:
            self.reveal()
            return
        self.focus=None
        self.pointer=self.c.logical(e.x,e.y)
        i=self.locate()
        if i is not None:
            self.regions[i][-1]()
        elif self.menu:
            self.dismiss()

    def motion(self,e):
        if e is None:
            self.pointer=None
            self.highlight()
            return
        self.last_activity=perf_counter()
        if self.immersive:
            self.immersive=False
            self.pointer=self.c.logical(e.x,e.y)
            self.p.draw()
            return
        old=self.locate()
        self.pointer=self.c.logical(e.x,e.y)
        if old!=self.locate():
            self.highlight()

    def reveal(self):
        self.last_activity=perf_counter()
        if self.immersive:
            self.immersive=False
            self.pointer=None
            if self.p:
                self.p.draw()

    def idle_check(self):
        self.idle_job=None
        p=self.p
        if p is None:
            return
        try:
            idle=perf_counter()-self.last_activity>=IDLE_SECONDS
            finished=bool(p.song) and p.pos>=len(p.song)
            chrome_hover=bool(self.pointer) and (self.pointer[1]<50 or self.pointer[1]>639)
            if (not self.immersive and idle and not self.menu and not finished
                    and not chrome_hover and self.c.grab_current() is None):
                self.immersive=True
                self.pointer=None
                p.draw()
        finally:
            if self.p is not None:
                self.idle_job=self.c.after(400,self.idle_check)

    def highlight(self):
        self.c.delete("hover")
        index=self.locate()
        self.c.configure(cursor="hand2" if index is not None else "")
        for i,color in [(index,"#6ebcef"),(self.focus,MINT)]:
            if i is not None and i<len(self.regions):
                x,y,w,h,_=self.regions[i]
                self.box(x-1,y-1,w+2,h+2,"",9,outline=color,width=2,tags="hover")

    def text(self,x,y,s,size=14,color=TEXT,anchor="w",bold=False,limit=None,face="Microsoft YaHei UI"):
        size=max(1,round(size*self.c.factor))
        if limit:
            limit=int(limit*self.c.factor)
        spec=(face,-size,"bold" if bold else "normal")
        if spec not in self.fonts:
            self.fonts[spec]=font.Font(self.c,family=face,size=-size,weight=spec[2])
        f=self.fonts[spec]
        if limit and f.measure(s)>limit:
            s=s[:limit//4]
            while s and f.measure(s+"…")>limit:
                s=s[:-1]
            s+="…"
        return self.c.create_text(x,y,text=s,anchor=anchor,fill=color,font=f)

    def box(self,x,y,w,h,fill,r=9,**kw):
        r=min(r,w/2,h/2)
        self.c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,
            x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,
            smooth=True,fill=fill,**kw)

    def dot(self,x,y,color,r=4,tags=None):
        self.c.create_oval(x-r,y-r,x+r,y+r,fill=color,outline="",tags=tags)

    def hit(self,x,y,w,h,fn):
        self.regions.append((x,y,w,h,fn))

    def button(self,x,y,w,h,name,fn,fill="#163566",color=TEXT,size=13):
        self.box(x,y,w,h,fill)
        self.text(x+w/2,y+h/2,name,size,color,"center",True,w-8)
        self.hit(x,y,w,h,fn)

    def wave(self,x,y,color,heights,step=6,width=3):
        for i,h in enumerate(heights):
            self.box(x+i*step,y-h/2,width,h,color,width/2)


    def reset_motion(self,pos):
        self.cancel_effects()
        self.flow.reset(pos)

    def cancel_effects(self):
        self.stop_motion()
        self.clear_response()
        if self.warm_job is not None:
            self.c.after_cancel(self.warm_job)
            self.warm_job=None
            self.warm_state=None
        if self.beat_reset is not None:
            self.c.after_cancel(self.beat_reset)
            self.beat_reset=None
            self.beat_rest()

    def clear_response(self):
        self.bursts.clear()
        self.flash=None
        self.images.remove("response")

    def respond(self,keys,combo):
        if self.menu:
            return
        start=perf_counter()
        for key in keys:
            self.bursts[key]=start
        if combo and combo%10==0:
            self.flash=start

    def animate_response(self,clock):
        # Share the waterfall timer. Skip late frames instead of queuing them.
        for key,start in list(self.bursts.items()):
            tag="burst"+key
            frame=int((clock-start)/fx.BLOOM_STEP)
            if frame>=fx.BLOOM_FRAMES or key not in self.keys:
                self.images.remove(tag)
                del self.bursts[key]
                continue
            items=self.c.find_withtag(tag)
            if items:
                item=items[0]
                image=self.images.photo(fx.bloom,self.tint(key),frame)
                if self.images.visible[item] is not image:
                    self.c.itemconfigure(item,image=image)
                    self.images.visible[item]=image
            else:
                self.images.draw(self.keys[key][0],STRIKE-fx.BLOOM_OFFSET,fx.bloom,self.tint(key),frame,
                                 tags=("response","burst",tag))
        if self.flash is not None:
            phase=int((clock-self.flash)/.065)
            if phase>=4:
                self.flash=None
                self.images.remove("pulse")
                self.progress(self.p.practice_keys(self.p.pos))
            elif not self.c.find_withtag(f"pulse{phase}"):
                self.images.remove("pulse")
                self.images.draw(W/2,STRIKE,fx.string_light,W,1-phase/4,
                                 tags=("response","pulse",f"pulse{phase}"))

    def warm_effects(self):
        # Spread expensive Tk uploads over idle time. Never delay a hit to finish a batch.
        state=(self.c.factor,self.p.palette,self.p.show_colors)
        if state==self.warm_state:
            return
        self.warm_state=state
        if self.warm_job is not None:
            self.c.after_cancel(self.warm_job)
        colors={self.tint("D"),self.tint("J")}
        sprites=[(fx.string_light,W,1-i/4) for i in range(4)]
        sprites.extend((fx.bloom,color,i) for i in range(fx.BLOOM_FRAMES) for color in colors)
        sprites.extend((fx.spotlight,color,i) for i in range(1,9) for color in colors)
        self.warm_job=self.c.after(18,self.upload_effect,iter(sprites))

    def upload_effect(self,queue):
        self.warm_job=None
        sprite=next(queue,None)
        if sprite:
            self.images.photo(*sprite)
            self.warm_job=self.c.after(18,self.upload_effect,queue)

    def dispose(self):
        if self.p is None:
            return
        self.cancel_effects()
        if self.idle_job is not None:
            self.c.after_cancel(self.idle_job)
            self.idle_job=None
        self.images.clear()
        self.fonts.clear()
        self.regions.clear()
        self.p=None

    def beat_flash(self,accent):
        for item in self.c.find_withtag("beatdot"):
            self.c.itemconfig(item,fill=MINT if accent else "#8dd9ff")
        if self.beat_reset is not None:
            self.c.after_cancel(self.beat_reset)
        self.beat_reset=self.c.after(110,self.beat_rest)

    def beat_rest(self):
        self.beat_reset=None
        color="#53ddff" if self.p and self.p.metronome else "#315382"
        for item in self.c.find_withtag("beatdot"):
            self.c.itemconfig(item,fill=color)

    def stop_motion(self):
        if self.animation is not None:
            self.c.after_cancel(self.animation)
            self.animation=None

    def dismiss(self,event=None):
        if self.menu:
            self.menu=None
            self.p.schedule_accompaniment()
            self.focus=None
            self.p.draw()

    def show(self,menu):
        self.cancel_effects()
        self.reveal()
        self.p.silence()
        self.focus=None
        self.menu=menu
        self.p.draw()

    def run_action(self,fn):
        self.dismiss()
        fn()

    def paint(self):
        p,c=self.p,self.c
        now=p.practice_keys(p.pos)
        clock=perf_counter()
        if self.last_song is not p.song:
            self.last_song=p.song
            self.reset_motion(p.pos)
        self.flow.rate=p.speed
        self.flow.aim(p.pos,clock)
        layout=(c.factor,c.offset,p.fullscreen,p.hard,p.octave,p.palette,p.program,
                p.shift_down,p.sustain_latched,p.metronome,p.bpm,p.speed,p.loop_a,p.loop_b,
                p.hand_mode,p.autoplay,p.auto_done,p.show_note_letters,p.show_key_letters,
                p.show_pitch_names,p.show_colors,p.loading,
                p.filename,id(p.song),p.index,p.track_index,p.partner,p.want_lights,
                p.restarting,p.audio,str(p.lights.status) if p.lights else "",self.menu,
                self.immersive,p.show_notation,p.synth is not None,p.midi_listener is not None,
                p.duel_session is not None,p.rhythm_mode,p.duel_summary)
        rebuild=self.layout!=layout
        if rebuild:
            self.layout=layout
            self.stop_motion()
            c.delete("all")
            self.regions.clear()
            self.images.visible.clear()
            self.notes.clear()
            self.positions.clear()
            self.key_styles.clear()
            self.spark_state=self.progress_state=None
            self.keys=self.geometry(p.hard,p.black_keys)
            if not self.menu:
                self.warm_effects()
            lanes=tuple(x for x,_,_,_ in self.keys.values())
            self.images.draw(0,0,fx.backdrop,W,H,STRIKE,bool(p.song),lanes,anchor="nw")
            if not self.immersive:
                self.chrome(now)
        self.progress(now)
        self.keyboard(now,rebuild)
        if self.menu:
            self.stop_motion()
            self.clear_response()
            if rebuild:
                self.dropdown()
        else:
            self.waterfall(rebuild)
        self.highlight()

    def progress(self,now):
        p=self.p
        combo=getattr(p,"combo",0)
        signature=(p.pos,p.errors,combo,self.flash is not None,tuple(sorted(p.held)) if not p.song else None,p.autoplay,p.auto_done,
                   p.auto_pos if p.autoplay and p.show_notation else None)
        if self.progress_state==signature:
            return
        self.progress_state=signature
        self.images.remove("counter")
        if self.immersive and not p.show_notation and self.flash is None:
            return
        # Item ids grow with creation; display order does not (notes are raised).
        before=max(self.c.find_all(),default=0)
        if p.show_notation:
            groups=p.notation_steps()
            if groups:
                self.score(groups)
        if not self.immersive:
            self.progress_details(now)
        if combo>=2 and p.pos<len(p.song) and (not self.immersive or self.flash is not None):
            if self.flash is not None:
                self.images.draw(899,124,fx.badge,tags=("response","combo_badge"))
            else:
                self.box(856,112,86,24,CARD,12)
            self.text(899,124,f"连击 x{combo}",13,TEXT,"center",True,84)
        for item in self.c.find_all():
            if item>before:
                self.c.addtag_withtag("counter",item)

    def progress_details(self,now):
        p=self.p
        text,box=self.text,self.box
        if p.song:
            text(856,78,"进度",15,MUTED)
            text(1021,78,f"{p.pos:02d} / {len(p.song):02d}",17,TEXT,"e",True)
            box(856,98,165,5,"#243e77")
            if p.pos:
                box(856,98,165*p.pos/len(p.song),5,"#49bbff")
            text(1021,124,f"错键  {p.errors}",13,RED if p.errors else MUTED,"e")
        if p.song and p.pos>=len(p.song):
            if p.auto_done:
                text(W//2,295,"演示完成   ·   空格再来一次",20,TEXT,"center",True,780)
            else:
                self.result_card(p)
        elif not now and not p.song:
            title=" + ".join(sorted(p.held)) or "试试同时按下 A、D、G"
            text(W//2,295,title,20,TEXT,"center",True,780)

    def score(self,groups):
        self.box(356,54,456,86,"#061632",12,outline="#315382")
        self.box(362,59,108,76,"#154386",9,outline=MINT)
        if self.p.show_notation=="staff":
            self.staff(groups)
            return
        for i,group in enumerate(groups):
            color=MINT if i==0 else TEXT
            # Paint dots separately: combining marks can overlap in Tk fonts.
            cols=min(4,len(group))
            rows=(len(group)+cols-1)//cols
            size=min(24,60//rows,80//cols)
            for j,pitch in enumerate(group):
                row,col=divmod(j,cols)
                width=min(cols,len(group)-row*cols)
                x=416+110*i+(col-(width-1)/2)*min(30,96/cols)
                y=97+((rows-1)/2-row)*70/rows
                degree,octave=notation.spell(pitch)
                self.text(x,y,degree,size,color,"center",True)
                for d in range(abs(octave)):
                    self.dot(x,y+(-1 if octave>0 else 1)*(.65*size+4*d),color,1.5)

    def staff(self,groups):
        c=self.c
        notes=[[(notation.staff_position(n),notation.spell(n)[0][:-1]) for n in group]
               for group in groups]
        # Keep a stable scale across the usual keyboard range. Fit outliers too.
        positions=[pos for group in notes for pos,_ in group]
        low,high=min(-7,min(positions)),max(18,max(positions))
        step=68/(high-low)
        def y(pos):
            return 131-(pos-low)*step
        for line in range(2,11,2):
            c.create_line(367,y(line),801,y(line),fill="#6889ba",tags="staff")
        for i,group in enumerate(notes):
            color=MINT if i==0 else TEXT
            center=416+110*i
            previous=None
            offset=0
            for pos,accidental in group:
                offset=3*step if previous is not None and pos-previous<=1 and not offset else 0
                previous=pos
                x=center+offset
                for line in range(0,pos-1,-2) if pos<=0 else range(12,pos+1,2):
                    c.create_line(x-7,y(line),x+7,y(line),fill=MUTED)
                if accidental:
                    self.text(center-12,y(pos),accidental,12,color,"center",face="Segoe UI Symbol")
                c.create_oval(x-1.5*step,y(pos)-step,x+1.5*step,y(pos)+step,
                              fill=color,outline="",tags="notehead")

    def result_card(self,p):
        text,box=self.text,self.box
        box(312,160,480,232,"#061632",18,outline="#4b7bc0")
        text(552,196,"练习完成",24,TEXT,"center",True)
        title=p.catalog_song["title"] if p.index==-2 and getattr(p,"catalog_song",None) else (p.filename if p.index==-1 else list(p.songs)[p.index])
        text(552,226,title,13,MUTED,"center",False,420)
        stats=[("用时",f"{getattr(p,'elapsed',0):.1f} 秒"),("准确率",f"{p.accuracy()}%"),
               ("错键",str(p.errors)),("最高连击",str(getattr(p,"max_combo",0)))]
        for i,(label,value) in enumerate(stats):
            x=372+i*120
            text(x,270,label,12,MUTED,"center")
            text(x,300,value,20,RED if i==2 and p.errors else TEXT,"center",True)
        judge=getattr(p,"rhythm_judge",None)
        if getattr(p,"rhythm_mode",False) and judge is not None:
            _,g=judge.grade()
            text(552,328,f"节奏评级 {g['grade']}  ·  得分 {g['score']}  ·  P {g['perfect']} / G {g['good']} / M {g['miss']}",12,MINT,"center",True)
        if p.duel_summary:
            players=p.duel_summary
            line="     ".join(f"{key.upper()}  命中 {players[key]['hits']}  错键 {players[key]['misses']}"
                              for key in ("p1","p2"))
            text(552,376,line,13,MINT,"center",True)
        text(552,354,"空格再来一次    ·    Esc 松开所有键",14,MUTED,"center")

    @staticmethod
    def geometry(hard,black_keys=""):
        """Centers match the actual hit rectangles, staggered so lanes stay separate."""
        if not hard:
            return {k:(72+i*120,504,111,211) for i,k in enumerate("ASDFGHJKL")}
        result={}
        for row,(keys,offset) in enumerate([("QWERTYUIOP",66),("ASDFGHJKL",120),("ZXCVBNM",203)]):
            for i,k in enumerate(keys):
                y,h=(448+56*row,48) if black_keys else (422+78*row,64)
                result[k]=(offset+108*i,y,101,h)
        for i,k in enumerate(black_keys):
            result[k]=(42+60*i,391,54,48)
        return result

    def chrome(self,now):
        c,p=self.c,self.p
        text,box=self.text,self.box
        self.images.draw(W/2,24,fx.console,W-18,38)
        self.box(437,7,230,32,"#081934",16)
        self.wave(26,23,"#4fc3ff",[9,18,24,14,8],5,3)
        text(59,22,"拾光琴",21,TEXT,"w",True)
        c.create_line(144,14,144,32,fill="#65779e")
        def control(x,w,selected=False):
            if selected:
                self.images.draw(x+w/2,23,fx.glass,w,30)
        control(156,99,self.menu=="library")
        text(165,22,"♫",18,MINT,face="Segoe UI Symbol")
        text(188,23,"曲库",16)
        c.create_line(231,21,235,25,239,21,fill=MUTED,width=2)

        for i,name in enumerate(("简单","困难")):
            x=439+i*114
            control(x,112,p.hard==bool(i))
            text(x+56,23,name,16,TEXT if i==p.hard else MUTED,"center",True)
            self.hit(x,6,112,34,lambda i=i:p.difficulty(bool(i)))
        self.hit(156,6,99,34,lambda:self.show("library"))
        control(262,36,p.autoplay)
        text(280,23,"■" if p.autoplay else "▶",14,TEXT if p.autoplay else MINT,"center",True,face="Segoe UI Symbol")
        self.hit(262,6,36,34,p.toggle_autoplay)
        text(362,23,f"练习 {p.speed:g}×",13,TEXT,"center",True)
        if p.loop_on():
            self.dot(408,23,MINT,4)
        self.hit(306,6,116,34,lambda:practice.settings(p))
        status=str(p.lights.status) if p.lights else ""
        ok=p.want_lights and "同步" in status
        state=("重连中" if p.restarting else "T88 已连接" if ok else
               "T88 已关闭" if not p.want_lights and "失败" not in status else
               "哨灯占用" if "哨灯" in status else status or "连接中")
        self.device_color="#30e9bc" if ok else RED if "失败" in state else MUTED
        self.device_state=state
        self.dot(826,23,self.device_color,4)
        text(841,23,"读取中…" if p.loading else state,14,TEXT,limit=96)
        self.hit(812,6,128,34,lambda:self.show("settings"))
        control(954,40,self.menu=="settings")
        text(974,22,"⚙",22,TEXT,"center",face="Segoe UI Symbol")
        self.hit(954,5,40,36,lambda:self.show("settings"))
        # Fullscreen sits at the far right, under the window controls.
        text(1060,23,"退出全屏" if p.fullscreen else "全屏",13,TEXT,"center",True)
        f=-1 if p.fullscreen else 1
        for dx in (-1,1):
            for dy in (-1,1):
                x,y=1020+dx*7,23+dy*6
                if p.fullscreen:
                    x-=dx*4
                    y-=dy*4
                c.create_line(x-dx*4*f,y,x,y,x,y-dy*4*f,fill=TEXT,width=2)
        self.hit(1000,5,94,36,p.toggle_fullscreen)
        title=p.catalog_song["title"] if p.index==-2 and getattr(p,"catalog_song",None) else (p.filename if p.index==-1 else list(p.songs)[p.index])
        text(26,86,title,35,TEXT,"w",True,320,"Microsoft YaHei UI")
        mode="和弦练习" if p.index==4 else "自由演奏" if not p.song else "单音跟弹"
        if p.index==-1:
            mode="双手合练" if p.hard and p.partner is not None else "单轨练习"
            text(124,125,"音轨设置  ›",14,"#8dd9ff")
            self.hit(111,109,108,31,p.choose_track)
        if p.song and not p.autoplay and p.hand_mode!="both":
            mode=p.HAND_MODES[p.hand_mode]
        text(28,125,mode,16,MUTED)
        text(1064,89,"↻",28,TEXT,"center",face="Segoe UI Symbol")
        self.hit(1043,66,42,44,lambda:p.select(p.index))
        if p.autoplay:
            text(28,155,"自动演示中 · 按任意琴键停止",14,MINT)
        elif not p.audio and p.synth is None:
            text(28,155,"音源不可用",14,RED)
        elif p.duel_session is not None:
            text(28,155,"双人合练 · P1 左手区 / P2 右手区",14,MINT)
        elif p.duel_summary and p.pos<len(p.song):
            players=p.duel_summary
            text(28,155,"上局命中 / 错键   "+"   ".join(
                f"{k.upper()}  {players[k]['hits']} / {players[k]['misses']}" for k in ("p1","p2")),13,MINT)
        elif p.synth is not None:
            text(28,155,"SoundFont 已启用",14,MINT)
        self.images.draw(W/2,665,fx.console,W-28,36)
        for x in (204,446,648,961):
            c.create_line(x,658,x,672,fill="#355577")
        for i,title in enumerate(("左手","右手")):
            self.dot(36+91*i,665,p.palette[i],6)
            text(51+91*i,665,title,15)
        self.hit(22,647,180,36,lambda:hands.settings(p))
        text(284,665,"音色  "+p.program_name(),14,TEXT,"center",True,limit=120)
        self.hit(218,648,132,34,p.cycle_program)
        on=p.sustain_on()
        if on:
            self.images.draw(396,665,fx.glass,72,28)
        text(396,665,"延音",14,TEXT if on else MUTED,"center",True)
        self.hit(360,648,72,34,p.toggle_sustain)
        beat_on=p.metronome
        if beat_on:
            self.images.draw(708,665,fx.glass,96,28)
        self.dot(674,665,"#53ddff" if beat_on else "#315382",4,tags="beatdot")
        text(712,665,"节拍器",14,TEXT if beat_on else MUTED,"center",True)
        self.hit(660,648,96,34,p.toggle_metronome)
        text(803,665,f"{p.bpm} BPM",13,TEXT,"center",True)
        self.hit(764,648,78,34,p.cycle_bpm)
        text(898,665,"预备拍",14,TEXT,"center",True)
        self.hit(850,648,96,34,p.count_in)
        if p.hard:
            text(461,665,"八度",15,MUTED)
            for x,s,d in [(530,"−",-1),(620,"+",1)]:
                box(x-14,652,28,26,"#193458",13)
                text(x,665,s,18,TEXT,"center")
                self.hit(x-16,650,32,30,lambda d=d:p.shift(d))
            text(575,665,str(p.octave),17,TEXT,"center")
        else:
            text(W//2,665,"同音松开再按    ·    空格重来",14,MUTED,"center")
        for i,off in enumerate([14,5,12]):
            y=659+6*i
            c.create_line(984,y,1003,y,fill=TEXT)
            self.dot(984+off,y,TEXT,2)
        text(1015,665,"灯光设置",15)
        self.hit(970,647,121,36,lambda:hands.settings(p))

    def dropdown(self):
        p=self.p
        self.regions.clear()
        if self.menu=="library":
            x,title=145,"曲库"
            items=[(name,lambda i=i:p.select(i),i==p.index) for i,name in enumerate(p.songs)]
            if p.tracks:
                items.extend([(p.filename,lambda:p.select(-1),p.index==-1),
                              ("音轨与合练设置",p.choose_track,False)])
            if not p.demo_active:
                items.append(("晨光  ·  双手示范",p.prism_demo,False))
            elif p.before_demo[0]:
                items.append((p.before_demo[1],p.restore_import,False))
            items.append(("扩展曲库（14首）",p.open_catalog,p.index==-2))
            items.append(("自由演奏伴奏台",p.open_freestyle,False))
            items.append(("＋  导入 MIDI / MusicXML",p.import_midi,False))
            stride=min(41,(H-118)//len(items))
            width,h=264,61+len(items)*stride
            sections=[(x,75,title,items)]
            col,pad,size,limit=width,24,15,203
        else:
            hardware=[("关闭实体灯" if p.want_lights else "开启实体灯",p.toggle,p.want_lights),
                   ("日常常亮背光",p.toggle_ambient_lights,getattr(p,"ambient_lights",False)),
                   ("重新连接 T88",p.reconnect,False),
                   ("左右手灯光颜色",lambda:hands.settings(p),False),
                   ("加载 SoundFont 音色",p.load_soundfont,p.synth is not None),
                   ("USB MIDI 输入",p.toggle_midi_in,p.midi_listener is not None)]
            training=[("练习设置（速度/循环）",lambda:practice.settings(p),False),
                   ("练习报告与弱项",p.open_stats,False),
                   ("双人分键盘模式",p.toggle_duel_mode,p.duel_session is not None)]
            items=[("练习模式："+p.HAND_MODES[p.hand_mode],p.cycle_hand_mode,p.hand_mode!="both"),
                   ("MIDI 自动移调（白键适配）",p.toggle_auto_transpose,getattr(p,"auto_transpose",False)),
                   ("指法数字提示（1–5）",p.toggle_fingering,getattr(p,"show_fingering",False)),
                   ("节奏闯关模式",p.toggle_rhythm_mode,getattr(p,"rhythm_mode",False)),
                   ("识谱显示："+p.NOTATION_NAMES[p.show_notation],p.toggle_notation,bool(p.show_notation)),
                   ("停止演示" if p.autoplay else "自动演示当前曲目",p.toggle_autoplay,p.autoplay)]
            if p.hard:
                items.append(("精确黑键（导入曲目）",p.toggle_precise_keys,p.precise_keys))
            if p.tracks:
                items.append(("音轨与合练设置",p.choose_track,False))
            items.append(("退出全屏" if p.fullscreen else "全屏",p.toggle_fullscreen,False))
            items.append(("重新开始",lambda:p.select(p.index),False))
            items.append(("重启加载最新版",p.restart,False))
            width,stride=594,31
            col,pad,size,limit=width//2,24,14,208
            x=W-10-width
            split=104+len(hardware)*stride
            h=418
            sections=[(x,75,"灯光与硬件",hardware),(x,split+26,"练习与报告",training),
                      (x+col,75,"演奏与显示",items)]
        self.images.draw(0,46,fx.scrim,W,H-46,anchor="nw")
        self.images.draw(x-24,26,fx.menu_surface,width,h,anchor="nw")
        settings=self.menu=="settings"
        self.text(x+width-25,75,"×",19,TEXT,"center")
        self.hit(x+width-45,58,36,34,self.dismiss)
        if settings:
            self.box(x+12,50+h-41,col-24,30,"#10294a",9)
            self.dot(x+29,50+h-26,self.device_color,4,tags="device")
            self.text(x+42,50+h-26,self.device_state,13,MUTED,limit=col-65)
            self.c.create_line(x+col,66,x+col,50+h-16,fill="#244c82")
            self.c.create_line(x+20,split,x+col-20,split,fill="#244c82")
        height=stride-3
        for left,top,title,rows in sections:
            self.text(left+pad,top,title,15,MINT,"w",True)
            y=top+19
            for name,fn,active in rows:
                right,cy=left+col-20,y+height/2
                if settings and fn in (p.toggle,p.toggle_ambient_lights,p.toggle_auto_transpose,
                                       p.toggle_fingering,p.toggle_rhythm_mode,p.toggle_autoplay,p.toggle_precise_keys):
                    self.images.draw(right-18,cy,fx.switch,active,
                                     tags=("switch","enabled" if active else "disabled"))
                elif settings and fn in (p.toggle_midi_in,p.toggle_duel_mode):
                    self.text(right-18,cy,"开" if active else "关",14,MINT if active else MUTED,"center",True)
                elif settings and name=="左右手灯光颜色":
                    for i,color in enumerate(p.palette):
                        self.dot(right-26+i*19,cy,color,7,tags="swatch")
                elif settings and name in ("退出全屏","全屏","重新开始"):
                    shortcut="空格" if name=="重新开始" else "F11"
                    self.box(right-37,cy-10,37,20,"#162f52",8,outline="#38567e")
                    self.text(right-18,cy,shortcut,12,MUTED,"center",True)
                elif active:
                    self.box(left+10,y,col-20,height,"#154386")
                    self.dot(left+col-26,cy,MINT)
                elif settings:
                    self.text(right-6,cy,"›",19,"#7194bd","center")
                self.text(left+pad,cy,name,size,TEXT,limit=limit)
                self.hit(left+10,y,col-20,height,lambda fn=fn:self.run_action(fn))
                y+=stride

    def tint(self,k):
        return self.p.palette[int(k not in hands.CHROMATIC_LEFT)] if self.p.show_colors else NEUTRAL

    def waterfall(self,rebuild=False):
        p,c=self.p,self.c
        if rebuild and p.song:
            # Canvas clients query guide coordinates. Visible pixels live in backdrop.
            for y in range(STRIKE-PITCH,148,-PITCH):
                c.create_line(0,y,W,y,fill="#0c204a",tags="beatguide",state="hidden")
            c.tag_raise("counter")
        value=self.flow.sample(perf_counter())
        pending=value<p.pos and p.pos<len(p.song)
        wanted=set()
        for pos in range(p.pos,min(p.pos+5,len(p.song))):
            group=p.practice_keys(pos)
            if not group:
                continue
            y=STRIKE-(pos-value)*PITCH
            ceiling=143 if any(self.keys[k][0]<345 or self.keys[k][0]>826 for k in group) else 54
            if p.show_notation:
                ceiling=148
            if y<ceiling+30:
                if pos>p.pos:
                    break
                # Never drop the note the player still has to press, even when
                # several quick presses have pushed the stream far ahead.
                y=ceiling+30
            for k in group:
                key=pos,k
                wanted.add(key)
                x=self.keys[k][0]
                tag=f"n{pos}{k}"
                repeated=k in p.practice_keys(pos+1)
                size=REPEAT_HEIGHT if repeated else (62,74,82)[(pos+ord(k))%3]
                size=next(h for h in (82,74,62,52,44,36,30) if h<=size and h<=y-ceiling)
                tint=PURPLE if pos==p.pos and k in p.fresh else self.tint(k)
                style=(size,tint)
                active=pos==p.pos
                if self.notes.get(key)!=style or active!=(pos==self.active_pos):
                    self.images.remove(tag)
                    self.images.draw(x,y-size/2-(fx.TAIL-16)/2,fx.bar,size,tint,active,tags=(tag,"drops"))
                    if p.show_note_letters:
                        letter=self.text(x,y-18,k,18,"#021426","center",True)
                        c.addtag_withtag("drops",letter)
                        c.addtag_withtag(tag,letter)
                    self.notes[key]=style
                else:
                    c.move(tag,0,(y-self.positions[key])*c.factor)
                self.positions[key]=y
        self.active_pos=p.pos
        for key in self.notes.keys()-wanted:
            self.images.remove(f"n{key[0]}{key[1]}")
            del self.notes[key],self.positions[key]
        distance=(p.pos-value)*PITCH
        now=p.practice_keys(p.pos) if distance<=50 else ""
        level=max(1,8-int(distance*8/50)) if now else 0
        sparks=now,tuple(sorted(p.fresh)),level
        if self.spark_state!=sparks:
            self.spark_state=sparks
            self.images.remove("sparks")
            for k in now:
                tint=PURPLE if k in p.fresh else self.tint(k)
                self.images.draw(self.keys[k][0],STRIKE,fx.spotlight,tint,level,tags="sparks")
            for k in now:
                c.tag_raise(f"n{p.pos}{k}")
        self.animate_response(perf_counter())
        if self.bursts:
            c.tag_raise("drops")
        if (pending or self.bursts or self.flash is not None) and self.animation is None:
            self.animation=c.after(10,self.advance)

    def advance(self):
        self.animation=None
        if self.last_song is self.p.song and not self.menu:
            self.waterfall()

    def keyboard(self,now,rebuild):
        p=self.p
        fingers={}
        if getattr(p,"show_fingering",False) and now:
            try:
                fingers=format_fingering([k for k in now if k.isalpha()])
            except ValueError:
                fingers={}
        for k,(x,y,w,h) in self.keys.items():
            tint=self.tint(k)
            held=k in p.held
            if k==p.wrong:
                color=RED
            elif k in p.fresh:
                color=PURPLE
            elif k in now or (held and not p.song):
                color=tint
            elif held:
                color=PURPLE
            else:
                color=None
            if rebuild:
                self.hit(x-w/2,y-h/2,w,h+5,lambda key=k:p.click(key))
            note=pitch_name(p.pitch(k))
            finger=fingers.get(k)
            style=(color,held,note,p.show_key_letters,p.show_pitch_names,finger)
            if self.key_styles.get(k)==style:
                continue
            self.key_styles[k]=style
            tag="cap"+k
            self.images.remove(tag)
            y+=3 if held else 0
            self.images.draw(x,y,fx.cap,w,h,color,tags=tag)
            ink="#03132e" if color and hands.contrast(color)!="#ffffff" else TEXT
            items=[]
            if p.show_key_letters:
                items.append(self.text(x,y-8 if p.hard else y-14,k,27 if p.hard else 33,ink,"center",True))
            if p.show_pitch_names:
                items.append(self.text(x,y+16 if p.hard else y+23,note,13 if p.hard else 15,
                                       ink if color else "#c0d1ec","center"))
            if finger:
                bx,by=x+w*0.33,y-h*0.30
                self.box(bx-10,by-9,20,18,"#071b3d",6,outline=MINT,width=1,tags=tag)
                items.append(self.text(bx,by,str(finger),11 if p.hard else 13,
                                       MINT,"center",True))
            for item in items:
                self.c.addtag_withtag(tag,item)

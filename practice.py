import tkinter as tk

BG="#1c2030"
MUTED="#ced6f3"
ACCENT="#59ebc7"
BUTTON="#39445d"


def song_title(app):
    if app.index==-1:
        return app.filename or "导入曲目"
    try:
        return list(app.songs)[app.index]
    except IndexError:
        return ""


def settings(app):
    """Practice panel: speed, A-B loop and jumping to a section."""
    popup=tk.Toplevel(app.root)
    popup.title("练习设置 · 速度 / 循环 / 提示")
    popup.resizable(False,False)
    popup.transient(app.root)
    popup.configure(bg=BG,padx=22,pady=18)
    popup.geometry(f"+{app.root.winfo_rootx()+210}+{app.root.winfo_rooty()+80}")
    popup.grab_set()
    song=list(app.song)
    title=song_title(app)
    tk.Label(popup,text=f"当前曲目：{title} · 共 {len(song)} 组" if song else f"当前曲目：{title}（自由演奏）",
             font=("Microsoft YaHei UI",12,"bold"),bg=BG,fg="white").grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,14))

    # Speed
    tk.Label(popup,text="速度",bg=BG,fg="white",font=("Microsoft YaHei UI",11)).grid(row=1,column=0,sticky="w",pady=6)
    speed_row=tk.Frame(popup,bg=BG)
    speed_row.grid(row=1,column=1,sticky="w",pady=6)
    speed_buttons=[]
    def refresh_speed():
        for value,button in speed_buttons:
            active=abs(app.speed-value)<1e-9
            button.configure(bg=ACCENT if active else BUTTON,fg="black" if active else "white",
                             activebackground=ACCENT if active else BUTTON)
    def pick_speed(value):
        app.set_speed(value)
        refresh_speed()
    for value in app.SPEEDS:
        b=tk.Button(speed_row,text=f"{value:g}×",command=lambda v=value:pick_speed(v),
                    relief="flat",padx=12,pady=5,width=5)
        b.pack(side="left",padx=3)
        speed_buttons.append((value,b))
    refresh_speed()

    # A-B loop
    tk.Label(popup,text="循环",bg=BG,fg="white",font=("Microsoft YaHei UI",11)).grid(row=2,column=0,sticky="w",pady=6)
    loop_row=tk.Frame(popup,bg=BG)
    loop_row.grid(row=2,column=1,sticky="w",pady=6)
    loop_buttons=[]
    def loop_status():
        if not song:
            return "自由演奏没有可循环的段落"
        a,b=app.loop_a,app.loop_b
        if a is None:
            return "未设置：先设 A，再设 B"
        if b is None:
            return f"A = 第 {a+1} 组；再设 B"
        if a<=b<len(song):
            return f"循环：第 {a+1}–{b+1} 组（共 {len(song)} 组）"
        return "循环范围无效"
    status=tk.Label(popup,text=loop_status(),bg=BG,fg=MUTED,font=("Microsoft YaHei UI",10))
    def refresh_loop():
        status.configure(text=loop_status())
        for b in loop_buttons:
            b.configure(state="normal" if song else "disabled")
    def set_a():
        app.set_loop_a()
        refresh_loop()
    def set_b():
        app.set_loop_b()
        refresh_loop()
    def clear():
        app.clear_loop()
        refresh_loop()
    def jump_a():
        if app.loop_a is not None and song:
            index=app.loop_a
            popup.destroy()
            app.jump(index)
    for text,fn in [("设 A（当前）",set_a),("设 B（当前）",set_b),("清除循环",clear),("跳到 A",jump_a)]:
        b=tk.Button(loop_row,text=text,command=fn,relief="flat",padx=8,pady=5,bg=BUTTON,fg="white")
        b.pack(side="left",padx=3)
        loop_buttons.append(b)
    status.grid(row=4,column=0,columnspan=2,sticky="w",pady=(0,10))

    # Hints (remove aids gradually)
    tk.Label(popup,text="提示",bg=BG,fg="white",font=("Microsoft YaHei UI",11)).grid(row=3,column=0,sticky="nw",pady=6)
    hint_row=tk.Frame(popup,bg=BG)
    hint_row.grid(row=3,column=1,sticky="w",pady=6)
    for i,(name,label) in enumerate([("show_note_letters","落音字母"),("show_key_letters","键帽字母"),
                                     ("show_pitch_names","音名"),("show_colors","手色")]):
        var=tk.BooleanVar(value=bool(getattr(app,name,True)))
        cb=tk.Checkbutton(hint_row,text=label,variable=var,
                          command=lambda n=name,v=var:app.set_hint(n,v.get()),
                          bg=BG,fg="white",selectcolor="#112858",activebackground=BG,activeforeground="white",
                          highlightthickness=0,font=("Microsoft YaHei UI",10))
        cb.grid(row=i//2,column=i%2,sticky="w",padx=(0,16),pady=2)

    # Section list
    tk.Label(popup,text="段落",bg=BG,fg="white",font=("Microsoft YaHei UI",11)).grid(row=5,column=0,sticky="nw",pady=6)
    body=tk.Frame(popup,bg=BG)
    body.grid(row=5,column=1,sticky="ew",pady=6)
    scroll=tk.Scrollbar(body)
    scroll.pack(side="right",fill="y")
    choices=tk.Listbox(body,height=10,width=34,bg="#112858",fg="white",selectbackground=ACCENT,
                       selectforeground="black",font=("Consolas",11),borderwidth=0,
                       highlightthickness=0,yscrollcommand=scroll.set,exportselection=False)
    scroll.config(command=choices.yview)
    choices.pack(fill="both",expand=True)
    for i,group in enumerate(song):
        choices.insert("end",f"  {i+1:02d}   {' + '.join(group)}")
    if song:
        current=min(app.pos,len(song)-1)
        choices.selection_set(current)
        choices.activate(current)
        choices.see(current)
    else:
        choices.insert("end","  （自由演奏没有段落）")
        choices.configure(state="disabled")
    def jump_selected(event=None):
        if not song or not choices.curselection():
            return
        index=choices.curselection()[0]
        popup.destroy()
        app.jump(index)
    choices.bind("<Double-Button-1>",jump_selected)

    foot=tk.Frame(popup,bg=BG)
    foot.grid(row=6,column=0,columnspan=2,sticky="ew",pady=(16,0))
    jump=tk.Button(foot,text="从所选组开始",command=jump_selected,relief="flat",padx=12,pady=5,
                   bg=ACCENT,fg="black",state="normal" if song else "disabled")
    jump.pack(side="left",padx=3)
    def toggle_demo():
        popup.destroy()
        app.toggle_autoplay()
    demo=tk.Button(foot,text="停止演示" if app.autoplay else "自动演示",command=toggle_demo,
                   relief="flat",padx=12,pady=5,bg=BUTTON,fg="white",state="normal" if song else "disabled")
    demo.pack(side="left",padx=3)
    close=tk.Button(foot,text="关闭",command=popup.destroy,relief="flat",padx=12,pady=5,bg=BUTTON,fg="white")
    close.pack(side="right",padx=3)
    popup.bind("<Escape>",lambda e:popup.destroy())
    refresh_loop()
    return popup

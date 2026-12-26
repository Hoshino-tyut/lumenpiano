import json
import os
import re
import tkinter as tk
from tkinter import colorchooser, messagebox
from pathlib import Path

LEFT_KEYS = frozenset("QWERTASDFGZXCVB")
RIGHT_KEYS = frozenset("YUIOPHJKLNM")
CHROMATIC_LEFT = LEFT_KEYS.union("12345,./;'")
DEFAULT = ("#469DFF", "#FF9238")
CONFIG = Path(os.getenv("APPDATA", Path.home())) / "ShiguangPiano" / "hands.json"


def split(keys):
    return tuple("".join(k for k in keys if k in zone) for zone in (LEFT_KEYS, RIGHT_KEYS))


def rgb(color):
    return tuple(bytes.fromhex(color[1:]))


def contrast(color):
    r,g,b=rgb(color)
    return "#10121c" if 299*r+587*g+114*b>140000 else "#ffffff"


def load(path=CONFIG):
    try:
        data=json.loads(path.read_text(encoding="utf8"))
        pair=(data["left"],data["right"])
        if all(re.fullmatch("#[0-9a-fA-F]{6}",c) for c in pair):
            return pair
    except (OSError,ValueError,KeyError,TypeError):
        pass
    return DEFAULT


def save(pair,path=CONFIG):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(dict(zip(("left","right"),pair))),encoding="utf8")


def settings(app):
    bg="#1c2030"
    popup=tk.Toplevel(app.root)
    popup.title("灯光设置")
    popup.resizable(False,False)
    popup.transient(app.root)
    popup.configure(bg=bg,padx=22,pady=20)
    popup.geometry(f"+{app.root.winfo_rootx()+205}+{app.root.winfo_rooty()+112}")
    popup.grab_set()
    initial=app.palette
    colors=list(initial)
    def cancel():
        app.palette=initial
        popup.destroy()
        app.draw()
    popup.protocol("WM_DELETE_WINDOW",cancel)
    buttons=[]
    def repaint():
        app.palette=tuple(colors)
        app.draw()
        for i,button in enumerate(buttons):
            button.configure(text=colors[i],bg=colors[i],fg=contrast(colors[i]),activebackground=colors[i])
    def pick(i):
        result=colorchooser.askcolor(initialcolor=colors[i],parent=popup,title=("左手灯光","右手灯光")[i])[1]
        if result:
            colors[i]=result.upper()
            repaint()
    def reset():
        colors[:]=DEFAULT
        repaint()
    def swap():
        colors.reverse()
        repaint()
    def apply():
        if any(max(rgb(c))<20 for c in colors) or colors[0]==colors[1]:
            messagebox.showwarning("颜色提示","请选两种不同的颜色，并避免接近黑色的灯光。",parent=popup)
            return
        try:
            save(colors)
        except OSError:
            messagebox.showerror("保存失败","无法写入本地灯光设置。",parent=popup)
            return
        app.palette=tuple(colors)
        popup.destroy()
        app.draw()
    tk.Label(popup,text="点击色块选择左右手的灯光颜色",font=("Microsoft YaHei UI",12,"bold"),bg=bg,fg="white").grid(row=0,columnspan=3,sticky="w",pady=(0,14))
    for i,(name,area) in enumerate([("左手","QWERT   ASDFG   ZXCVB"),("右手","YUIOP    HJKL     NM")]):
        tk.Label(popup,text=name,bg=bg,fg="white",font=("Microsoft YaHei UI",11)).grid(row=i+1,column=0,padx=5)
        tk.Label(popup,text=area,bg=bg,fg="#ced6f3",font=("Consolas",12)).grid(row=i+1,column=1,padx=14,sticky="w")
        b=tk.Button(popup,width=12,relief="flat",pady=7,command=lambda i=i:pick(i))
        b.grid(row=i+1,column=2,pady=6)
        buttons.append(b)
    repaint()
    foot=tk.Frame(popup,bg=bg)
    foot.grid(row=3,columnspan=3,sticky="ew",pady=(20,0))
    for text,fn in [("恢复默认",reset),("互换颜色",swap),("保存并应用",apply)]:
        tk.Button(foot,text=text,command=fn,relief="flat",padx=12,pady=5,
                  bg="#59ebc7" if fn==apply else "#39445d",fg="black" if fn==apply else "white").pack(side="right" if fn==apply else "left",padx=3)
    tk.Button(foot,text="取消",command=cancel,relief="flat",padx=10,pady=5,
              bg=bg,fg="white").pack(side="right",padx=3)
    popup.bind("<Escape>",lambda e:cancel())

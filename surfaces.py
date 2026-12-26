"""Reusable transparent surfaces for the prism keyboard and note lanes."""
from PIL import Image, ImageDraw, ImageFilter, ImageTk
from pathlib import Path
from hand_colors import rgb
from motion import PITCH


def mix(a,b,f):
    return tuple(round(x+(y-x)*f) for x,y in zip(a,b))


def gradient(w,h,stops):
    image=Image.new("RGBA",(1,h))
    pixels=[]
    for y in range(h):
        t=y/max(1,h-1)
        for (u,a),(v,b) in zip(stops,stops[1:]):
            if t<=v:
                pixels.append(mix(a,b,(t-u)/(v-u)))
                break
    image.putdata(pixels)
    return image.resize((w,h))


def panel(image,rect,r,colors):
    x,y,w,h=rect
    mask=Image.new("L",(w,h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),r,fill=255)
    image.paste(gradient(w,h,colors),(x,y),mask)


def halo(image,rect,r,color,blur):
    mask=Image.new("L",image.size)
    ImageDraw.Draw(mask).rounded_rectangle(rect,r,fill=color[3])
    haze=Image.new("RGBA",image.size,color[:3])
    haze.putalpha(mask.filter(ImageFilter.GaussianBlur(blur)))
    image.alpha_composite(haze)


def cap(w,h,color):
    # Render each key surface once at double resolution, including the beveled lip.
    w,h=w*2,h*2
    p=38
    im=Image.new("RGBA",(w+2*p,h+2*p))
    a=rgb(color) if color else (30,73,147)
    white=(255,255,255)
    if color:
        halo(im,(p,p,w+p,h+p),20,a+(155,),18)
    else:
        halo(im,(p,p+18,w+p,h+p+3),24,(0,0,12,230),12)
    panel(im,(p,p+8,w,h),22,[(0,(1,16,45)),(.88,mix(a,(0,9,29),.6)),(1,a)])
    border=mix(a,white,.64 if color else .28)
    panel(im,(p,p,w,h),21,[(0,border),(.62,a),(1,mix(a,white,.42 if color else .12))])
    if color:
        stops=[(0,mix(a,white,.48)),(.10,mix(a,white,.14)),(.55,mix(a,(4,13,68),.26)),(.92,a),(1,mix(a,white,.77))]
    else:
        stops=[(0,(29,53,101)),(.14,(21,43,84)),(.69,(6,22,53)),(.91,(6,27,65)),(1,(12,44,88))]
    panel(im,(p+2,p+2,w-4,h-4),20,stops)
    return im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS)


def bar(h,color,active):
    a=rgb(color)
    white=(255,255,255)
    w,p,h=56,29,h*2
    im=Image.new("RGBA",(w+2*p,h+2*p))
    halo(im,(p,p,p+w,p+h),19,a+(170 if active else 95,),13)
    panel(im,(p,p,w,h),18,[(0,mix(a,white,.92)),(.36,mix(a,white,.45)),(.75,a),(1,white)])
    shade=mix(a,(0,20,73),.38 if active else .56)
    panel(im,(p+2,p+3,w-4,h-6),16,[
        (0,mix(a,white,.62)+(210,)),(.10,a+(206,)),(.55,shade+(230,)),
        (.86,mix(shade,a,.60)+(245,)),(1,white+(255,))])
    gloss=ImageDraw.Draw(im)
    gloss.arc((p+5,p+6,p+w-6,p+33),195,322,fill=white+(205,),width=2)
    gloss.line((p+5,p+20,p+5,p+h-17),fill=white+(110,),width=2)
    gloss.line((p+w-6,p+20,p+w-6,p+h-18),fill=white+(68,))
    if not active:
        im.putalpha(im.getchannel("A").point(lambda v:v*min(1,.40+h/260)))
    return im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS)


def spark(color):
    a=rgb(color)
    im=Image.new("RGBA",(180,80))
    for w,h,blur,tint in [(41,7,10,a),(17,4,4,a),(4,12,4,a),(5,4,2,(255,255,255))]:
        halo(im,(90-w,40-h,90+w,40+h),h,tint+(255,),blur)
    ImageDraw.Draw(im).ellipse((87,38,93,42),fill="white")
    return im


def string_light(w,level=1):
    im=Image.new("RGBA",(w,64))
    for r,blur,color in [(5,10,(0,131,255,170)),(2,4,(0,203,255,185)),(0,1,(105,247,255,240))]:
        halo(im,(0,32-r,w,33+r),r,color,blur)
    draw=ImageDraw.Draw(im)
    for x in range(w):
        strength=min(1,x/104,(w-1-x)/104)
        draw.point((x,32),fill=(208,254,255,int(245*strength)))
    im.putalpha(im.getchannel("A").point(lambda v:v*level))
    return im


def backdrop(w,h,line,guides=True):
    sea=(2,12,38)
    im=Image.new("RGBA",(w,h),sea)
    with Image.open(Path(__file__).parent/"assets"/"prism.png") as art:
        im.paste(art.resize((w,round(w*.49)),Image.Resampling.LANCZOS),(0,10))
    im=Image.blend(im,Image.new("RGBA",im.size,sea),.23)
    fade=gradient(w,112,[(0,sea+(0,)),(1,sea+(255,))])
    im.alpha_composite(fade,(0,round(w*.49)+10-112))
    vignette=Image.radial_gradient("L").resize(im.size)
    im.paste((0,5,25),mask=vignette.point(lambda v:98*(v/255)**3))
    im.alpha_composite(gradient(w,48,[(0,sea+(238,)),(1,sea+(0,))]),(0,46))
    if guides:
        guide=gradient(w,5,[(0,(82,176,255,0)),(.49,(82,176,255,6)),
                            (.5,(133,206,255,26)),(.51,(82,176,255,6)),(1,(82,176,255,0))])
        for y in range(line-PITCH,148,-PITCH):
            im.alpha_composite(guide,(0,y-2))
    im.alpha_composite(string_light(w,.78),(0,line-32))
    return im


def bloom(color,frame):
    """Fourteen cached exposures over 224 ms. The contact point is (108,80)."""
    a=rgb(color)
    t=frame/14
    im=Image.new("RGBA",(216,116))
    radius=round(22+44*t)
    for w,h,blur,tint in [(radius,12,14,a),(radius,3,6,a),(9,15,6,a),(12,2,2,(255,255,255))]:
        halo(im,(108-w,80-h,108+w,80+h),h,tint+(255,),blur)
    im.putalpha(im.getchannel("A").point(lambda v:v*(1-t)**1.5))
    draw=ImageDraw.Draw(im)
    core=mix(a,(255,255,255),.87)+(round(255*(1-t)),)
    length=round(20*(1-t))
    draw.polygon([(108,80-length),(110,78),(108+length,80),(110,82),
                  (108,80+length//2),(106,82),(108-length,80),(106,78)],fill=core)
    direction=1 if a[2]>=a[1] else -1
    for dx,dy,r in [(-46,31,2),(-34,64,1),(-12,26,2),(6,72,2),(35,53,1),(57,19,2)]:
        x=108+direction*dx*(.23+t)
        y=78-dy*(1-(1-t)**2)
        draw.ellipse((x-r,y-r,x+r,y+r),fill=mix(a,(255,255,255),.68)+(round(255*(1-t*t)),))
    return im


def badge():
    im=Image.new("RGBA",(124,60))
    halo(im,(18,18,105,42),12,(0,213,255,235),8)
    ImageDraw.Draw(im).rounded_rectangle((18,18,105,42),12,fill="#1465a2",outline="#95ffff")
    return im


def switch(on):
    im=Image.new("RGBA",(144,80))
    draw=ImageDraw.Draw(im)
    draw.rounded_rectangle((0,0,143,79),40,fill="#18bace" if on else "#193356",
                           outline="#70f5ff" if on else "#466488",width=4)
    x=104 if on else 40
    draw.ellipse((x-27,13,x+27,67),fill="#ffffff" if on else "#94accf")
    return im.resize((36,20),Image.Resampling.LANCZOS)


def menu_surface(w,h):
    im=Image.new("RGBA",(w+48,h+48))
    halo(im,(20,26,w+28,h+32),18,(0,3,20,246),9)
    panel(im,(24,24,w,h),16,[(0,(16,42,78)),(.44,(8,27,57)),(1,(5,20,47))])
    ImageDraw.Draw(im).rounded_rectangle((24,24,w+23,h+23),16,outline="#4976aa")
    return im


def glass(w,h,selected):
    im=Image.new("RGBA",(w*2,h*2))
    top,bottom=((31,101,172),(14,56,130)) if selected else ((21,48,91),(8,26,59))
    panel(im,(0,0,*im.size),18,[(0,top),(1,bottom)])
    ImageDraw.Draw(im).rounded_rectangle((0,0,w*2-1,h*2-1),18,
        outline="#68dbff" if selected else "#386095",width=2)
    return im.resize((w,h),Image.Resampling.LANCZOS)


class Surfaces:
    def __init__(self,canvas):
        self.canvas=canvas
        self.photos={}
        self.visible={}

    def photo(self,source,*args):
        scale=self.canvas.factor
        key=(source,args,scale)
        if key not in self.photos:
            if len(self.photos)>160:
                self.photos.pop(next(iter(self.photos)))
            bitmap=source(*args)
            if scale!=1:
                bitmap=bitmap.resize((round(bitmap.width*scale),round(bitmap.height*scale)),Image.Resampling.LANCZOS)
            self.photos[key]=ImageTk.PhotoImage(bitmap,master=self.canvas)
        return self.photos[key]

    def draw(self,x,y,source,*args,**kw):
        image=self.photo(source,*args)
        item=self.canvas.create_image(x,y,image=image,**kw)
        self.visible[item]=image
        return item

    def remove(self,tag):
        for item in self.canvas.find_withtag(tag):
            self.visible.pop(item,None)
        self.canvas.delete(tag)

    def clear(self):
        self.visible.clear()
        self.photos.clear()

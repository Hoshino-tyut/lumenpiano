"""Reusable transparent surfaces for the prism keyboard and note lanes."""
from PIL import Image, ImageDraw, ImageFilter, ImageTk
from pathlib import Path
from hand_colors import rgb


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
    panel(im,(p,p,w,h),18,[(0,mix(a,white,.5)),(.55,a),(1,mix(a,white,.93))])
    shade=mix(a,(0,20,73),.37 if active else .53)
    panel(im,(p+2,p+2,w-4,h-4),16,[(0,a+ (245,)),(.36,shade+(233,)),(.80,mix(shade,a,.65)+(238,)),(.97,mix(a,white,.46)+(255,)),(1,white+(255,))])
    return im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS)


def spark(color):
    a=rgb(color)
    im=Image.new("RGBA",(180,80))
    for w,h,blur,tint in [(41,7,10,a),(17,4,4,a),(4,12,4,a),(5,4,2,(255,255,255))]:
        halo(im,(90-w,40-h,90+w,40+h),h,tint+(255,),blur)
    ImageDraw.Draw(im).ellipse((87,38,93,42),fill="white")
    return im


def backdrop(w,h,line):
    im=Image.new("RGBA",(w,h),(2,12,38,255))
    with Image.open(Path(__file__).parent/"assets"/"prism.png") as art:
        im.paste(art.resize((w,round(w*0.49)),Image.Resampling.LANCZOS),(0,10))
    fade=gradient(w,92,[(0,(2,12,38,0)),(1,(2,12,38,255))])
    im.alpha_composite(fade,(0,round(w*.49)+10-92))
    haze=Image.new("RGBA",(w,h))
    halo(haze,(0,line-1,w,line+1),1,(34,115,255,255),6)
    halo(haze,(0,line,w,line+1),1,(58,109,255,235),2)
    draw=ImageDraw.Draw(haze)
    for x in range(w):
        strength=min(1,x/112,(w-x)/112)
        draw.line((x,line,x,line+1),fill=(170,210,255,int(210*strength)))
    return Image.alpha_composite(im,haze)


class Surfaces:
    def __init__(self,canvas):
        self.canvas=canvas
        self.photos={}
        self.visible={}

    def draw(self,x,y,source,*args,**kw):
        scale=self.canvas.factor
        key=(source,args,scale)
        if key not in self.photos:
            if len(self.photos)>160:
                self.photos.pop(next(iter(self.photos)))
            bitmap=source(*args)
            if scale!=1:
                bitmap=bitmap.resize((round(bitmap.width*scale),round(bitmap.height*scale)),Image.Resampling.LANCZOS)
            self.photos[key]=ImageTk.PhotoImage(bitmap,master=self.canvas)
        image=self.photos[key]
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

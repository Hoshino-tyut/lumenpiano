"""Reusable transparent surfaces for the prism keyboard and note lanes."""
from functools import lru_cache
from random import Random
from PIL import ImageChops, Image, ImageDraw, ImageFilter, ImageTk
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
    a=rgb(color) if color else (38,84,155)
    white=(255,255,255)
    if color:
        halo(im,(p-5,p-2,w+p+5,h+p+9),20,a+(230,),19)
    else:
        halo(im,(p,p+18,w+p,h+p+3),24,(0,0,12,230),12)
    panel(im,(p,p+8,w,h),22,[(0,(1,16,45)),(.88,mix(a,(0,9,29),.6)),(1,a)])
    border=mix(a,white,.64 if color else .28)
    panel(im,(p,p,w,h),21,[(0,border),(.62,a),(1,mix(a,white,.42 if color else .12))])
    if color:
        stops=[(0,mix(a,white,.48)),(.10,mix(a,white,.14)),(.55,mix(a,(4,13,68),.08)),(.92,a),(1,mix(a,white,.77))]
    else:
        stops=[(0,(41,70,125)),(.14,(23,44,84)),(.69,(8,18,44)),(.91,(6,27,65)),(1,(18,56,103))]
    panel(im,(p+2,p+2,w-4,h-4),20,stops)
    return im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS)


TAIL=40


def bar(h,color,active):
    """The body ends 16 px above the sprite bottom. Keep the tail out of hit geometry."""
    a=rgb(color)
    white=(255,255,255)
    ice=mix(a,white,.72)
    shade=mix(a,(2,10,48),.66)
    im=Image.new("RGBA",(76,h+TAIL+16))
    y=TAIL
    for x,w,opacity in [(38,15,203 if active else 143),(26,2,145),(50,2,145)]:
        trail=gradient(w*2,y+8,[(0,a+(0,)),(.62,a+(opacity//3,)),(1,ice+(opacity,))])
        im.alpha_composite(trail,(x-w,0))
    halo(im,(22,y-2,54,y+h),7,a+(230 if active else 155,),9)
    halo(im,(25,y,51,y+h),5,a+(245,),4)
    # Transverse facets and a narrow luminous spine under the glass.
    facets=gradient(h,32,[(0,white),(.07,a),(.16,shade),(.29,a),(.5,ice),
                          (.71,a),(.84,shade),(.93,a),(1,white)])
    facets=facets.transpose(Image.Transpose.TRANSPOSE)
    facets.alpha_composite(gradient(32,h,[(0,white+(255,)),(.09,ice+(65,)),
        (.36,a+(0,)),(max(.39,1-22/h),shade+(210,)),(1,shade+(240,))]))
    mask=Image.new("L",(32,h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,31,h-1),5,fill=255)
    im.paste(facets,(22,y),mask)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((22,y,53,y+h-1),5,outline=ice)
    d.line((26,y,49,y),white,2)
    d.line((26,y+h-2,49,y+h-2),white,2)
    if h>=44:
        core=gradient(2,h-26,[(0,white+(70,)),(.22,white+(255,)),(1,white+(0,))])
        im.alpha_composite(core,(37,y+2))
    return im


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


def backdrop(w,h,line,guides=True,lanes=()):
    sea=(3,9,29)
    im=gradient(w,h,[(0,sea),(.27,(5,16,48)),(.51,(12,48,100)),
                     (.59,(6,21,54)),(.93,(3,10,31)),(1,sea)])
    # Refract the original prism in the wings, leaving clear space for the score.
    with Image.open(Path(__file__).parent/"assets"/"prism.png") as art:
        wing=art.convert("RGB").resize((720,352),Image.Resampling.LANCZOS).crop((368,0,720,352))
    fade=gradient(352,352,[(0,(0,0,0,0)),(.25,(0,0,0,160)),(.51,(0,0,0,175)),(1,(0,0,0,0))])
    wing=Image.composite(wing,Image.new("RGB",wing.size),fade.getchannel("A"))
    sky=Image.new("RGB",im.size)
    # Feather both ends so there is no seam over the keys or song title.
    sky.paste(wing,(0,119))
    sky.paste(wing.transpose(Image.Transpose.FLIP_LEFT_RIGHT),(w-wing.width,119))
    # Soft spectral light along the horizon.
    for x,tint in [(w//4,(37,40,152)),(3*w//4,(76,21,122))]:
        haze=Image.radial_gradient("L").resize((w//2,252))
        glow=Image.new("RGB",haze.size,tint)
        sky.paste(glow,(x-w//4,line-154),haze.point(lambda v:115*(1-v/255)**2))
    im=ImageChops.screen(im.convert("RGB"),sky).convert("RGBA")
    rng=Random(31)
    dust=Image.new("RGBA",(w,line))
    d=ImageDraw.Draw(dust)
    for i in range(720):
        x,y=rng.randrange(w),rng.randrange(46,line)
        light=rng.randrange(38,205)
        if i%30==0:
            d.line((x-3,y,x+3,y),fill=(130,206,255,light//2))
            d.line((x,y-4,x,y+4),fill=(130,206,255,light//2))
        d.point((x,y),fill=(202,236,255,light))
    im.alpha_composite(dust)
    for width,alpha in [(23,12),(9,15),(1,56)]:
        rail=gradient(width,line,[(0,(92,129,255,0)),(.4,(92,129,255,alpha//4)),
              (.85,(74,182,255,alpha)),(1,(133,244,255,alpha*3))])
        for x in lanes:
            im.alpha_composite(rail,(x-width//2,0))
    if guides:
        guide=gradient(w,5,[(0,(82,176,255,0)),(.5,(133,206,255,34)),(1,(82,176,255,0))])
        for y in range(line-PITCH,148,-PITCH):
            im.alpha_composite(guide,(0,y-2))
    im.alpha_composite(string_light(w,.86),(0,line-32))
    reflection=gradient(39,64,[(0,(89,230,255,145)),(1,(50,108,250,0))])
    falloff=gradient(64,39,[(0,(0,0,0,0)),(.5,(0,0,0,255)),(1,(0,0,0,0))])
    reflection.putalpha(ImageChops.multiply(reflection.getchannel("A"),
                        falloff.getchannel("A").transpose(Image.Transpose.TRANSPOSE)))
    for x in lanes:
        im.alpha_composite(reflection,(x-19,line+2))
    return im


def spotlight(color,level):
    im=spark(color)
    a=rgb(color)
    halo(im,(74,17,106,59),12,a+(205,),10)
    im.putalpha(im.getchannel("A").point(lambda v:v*level/8))
    return im


@lru_cache(maxsize=16)
def rings(frame):
    """Antialias the expanding wavefronts once, independent of hand colour."""
    travel=1-(1-frame/16)**2
    mask=Image.new("L",(648,480))
    d=ImageDraw.Draw(mask)
    for r,ratio,light in [(20+80*travel,.25,190),(12+62*travel,.32,255),
                          (8+39*travel,1,170)]:
        r*=3
        d.ellipse((324-r,360-r*ratio,324+r,360+r*ratio),outline=light,width=4)
    return mask.resize((216,160),Image.Resampling.LANCZOS)


def bloom(color,frame):
    """Sixteen exposures over 256 ms, anchored at (108, 120)."""
    a=rgb(color)
    white=(255,255,255)
    t=frame/16
    travel=1-(1-t)**2
    im=Image.new("RGBA",(216,160))
    for w,h,blur,tint in [(54,9,13,a),(13,36,10,a),(32,2,3,white)]:
        halo(im,(108-w,120-h,108+w,min(133,120+h)),6,tint+(245,),blur)
    length=round(92*(1-t))
    for width,tint in [(16,a),(5,mix(a,white,.7)),(2,white)]:
        beam=gradient(width,length,[(0,tint+(0,)),(1,tint+(255,))])
        im.alpha_composite(beam,(108-width//2,120-length))
    wave=Image.new("RGBA",im.size,mix(a,white,.55))
    wave.putalpha(rings(frame))
    im.alpha_composite(wave)
    d=ImageDraw.Draw(im)
    rng=Random(18)
    for i in range(34):
        x=108+rng.uniform(-84,84)*(.14+travel)
        y=118-rng.uniform(20,112)*travel
        tint=mix(a,white,rng.random())
        d.line((x,y,x,y+1+i%3),tint,width=1+i%2)
        if i%5==0:
            d.line((x-2,y+2,x+2,y+2),white)
    d.polygon([(108,98),(111,117),(152,120),(111,123),(108,132),
               (105,123),(64,120),(105,117)],white)
    im.putalpha(im.getchannel("A").point(lambda v:v*(1-t*t)**2))
    return im


def badge():
    im=Image.new("RGBA",(138,60))
    halo(im,(18,16,120,44),14,(0,201,255,220),8)
    panel(im,(18,16,102,28),14,[(0,(31,116,170)),(1,(13,44,105))])
    ImageDraw.Draw(im).rounded_rectangle((18,16,119,43),14,outline="#83faff")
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
    panel(im,(24,24,w,h),21,[(0,(22,48,86)),(.44,(8,27,57)),(1,(5,20,47))])
    ImageDraw.Draw(im).rounded_rectangle((24,24,w+23,h+23),21,outline="#34577d")
    return im


def scrim(w,h):
    return Image.new("RGBA",(w,h),(1,6,24,108))


def console(w,h):
    im=Image.new("RGBA",(w,h))
    panel(im,(0,0,w,h),h//2,[(0,(26,53,95,218)),(1,(8,23,52,195))])
    return im


def glass(w,h):
    im=Image.new("RGBA",(w*2,h*2))
    panel(im,(0,0,*im.size),h,[(0,(36,133,211)),(1,(27,74,158))])
    return im.resize((w,h),Image.Resampling.LANCZOS)


class Surfaces:
    def __init__(self,canvas):
        self.canvas=canvas
        self.photos={}
        self.visible={}

    def photo(self,source,*args):
        scale=self.canvas.factor
        key=(source,args,scale)
        if key in self.photos:
            return self.photos[key]
        if len(self.photos)>=192:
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

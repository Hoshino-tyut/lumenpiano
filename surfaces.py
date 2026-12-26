"""Reusable transparent surfaces for the underwater keyboard and note lanes."""
from functools import lru_cache
from random import Random
from PIL import ImageChops, Image, ImageDraw, ImageFilter, ImageTk
from math import sin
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


@lru_cache(maxsize=96)
def glow(rx, ry):
    """Soft elliptical density with no visible edge."""
    return Image.radial_gradient("L").point(
        lambda v: 255*max(0,1-v/180)**2
    ).resize((2*rx+1, 2*ry+1), Image.Resampling.BILINEAR)


@lru_cache(maxsize=384)
def luminous_spot(rx, ry, color, opacity):
    mask=glow(rx, ry)
    if opacity!=255:
        mask=mask.point(lambda v: v*opacity/255)
    layer=Image.new("RGBA", mask.size, color)
    layer.putalpha(mask)
    return layer


def light(im, x, y, rx, ry, color, opacity=255):
    layer=luminous_spot(rx,ry,color,opacity)
    im.alpha_composite(layer, (round(x)-rx, round(y)-ry))


def water_color(color):
    return mix(rgb(color),(0,235,255),.46)


def diffuse(mask,x,y,rx,ry,strength):
    stamp=glow(rx,ry)
    mask.paste(strength,(round(x)-rx,round(y)-ry),stamp)


@lru_cache(maxsize=24)
def spectrum(color):
    # Map optical density to colour, reserving ice white for overlapping filaments.
    a=water_color(color)
    stops=[(0,(0,46,141,0)),(.15,(0,98,250,110)),
           (.43,mix(a,(0,174,255),.42)+(218,)),
           (.68,a+(250,)),(.86,(139,255,255,255)),(1,(244,255,255,255))]
    ramp=gradient(1,256,stops)
    return [list(channel.tobytes()) for channel in ramp.split()]


def develop(mask,color,scale):
    # Scattered light travels farther than the bright suspended cells.
    wide=mask.filter(ImageFilter.GaussianBlur(11*scale))
    soft=mask.filter(ImageFilter.GaussianBlur(3.4*scale))
    fine=mask.filter(ImageFilter.GaussianBlur(.68))
    density=ImageChops.screen(ImageChops.blend(fine,soft,.25),wide)
    return Image.merge("RGBA",[density.point(lut) for lut in spectrum(color)])


@lru_cache(maxsize=1)
def turbulence():
    """A continuous multiscale density field, sampled higher with each exposure."""
    rng=Random(513)
    field=Image.new("L",(256,512),128)
    for pitch,weight in ((24,.86),(10,.58),(4,.39),(2,.18)):
        noise=Image.new("L",(256//pitch,512//pitch))
        noise.frombytes(rng.randbytes(noise.width*noise.height))
        field=Image.blend(field,noise.resize(field.size,Image.Resampling.BICUBIC),weight)
    return field.point(lambda v: max(0,min(255,(v-86)*3.2)))


def current(size,origin,height,width,seed,phase,color,note=False):
    """Advect a fixed family of wisps and cells together as the column rises."""
    x,y=origin
    rng=Random(seed)
    mask=Image.new("L",size)
    ribbons=Image.new("L",size)
    cells=Image.new("RGBA",size)
    points=ImageDraw.Draw(cells)
    angle=rng.uniform(0,6.28)
    count=6 if note else 12
    for strand in range(count):
        offset=rng.uniform(-1,1)
        curl=rng.uniform(0,6.28)
        reach=rng.uniform(.52,1)
        def flow(u):
            spread=width*(.54+.66*u)
            bend=.46*sin(7*u+angle-phase*4)+.24*sin(15*u+angle+phase*3)
            roll=.36*sin(10*u+curl+phase*5)+.14*sin(24*u+curl)
            return (x+spread*(offset+roll+bend)*min(1,u*6+.18),
                    y-u*height+spread*.21*sin(13*u+curl+phase*4))
        path=[]
        for step in range(41):
            u=reach*step/40
            px,py=flow(u)
            path.append((px,py))
            if step%4==0:
                radius=rng.randint(4,10) if note else rng.randint(6,16)
                diffuse(mask,px,py,radius,radius+3,round(rng.randint(120,255)*(1-u*.78)))
        d=ImageDraw.Draw(ribbons)
        for k in range(0,40,5):
            d.line(path[k:k+6],fill=round(rng.randint(60,190)*(1-k/42)),width=1)
        # Stratify particles by streamline so a cell follows the same eddy every frame.
        for _ in range(4 if note else 10):
            u=rng.random()*reach
            px,py=flow(u)
            px=round(px+rng.gauss(0,width*.37))
            py=round(py+rng.gauss(0,4))
            brightness=rng.randrange(82,256)
            points.line((px,py,px,py+(brightness>217)),fill=(184,255,255,brightness))
    top=round(height*.83)+seed%95
    left=seed%38
    eddies=turbulence().crop((left,top,left+size[0],top+size[1]))
    mask=ImageChops.multiply(mask,eddies)
    mask=ImageChops.screen(mask,ribbons)
    if note:
        diffuse(mask,x,y,23,24,255)
    else:
        diffuse(mask,x,y-7,32,31,255)
    im=develop(mask,color,.64 if note else 1)
    if not note:
        light(im,x,y-23,37,50,(79,241,255),190)
    im.alpha_composite(cells)
    return im


@lru_cache(maxsize=64)
def bar(h,color,active):
    y=TAIL+h-18
    im=current((76,y+34),(38,y),y-8,12,h+sum(rgb(color)),0,color,True)
    light(im,38,y,34,30,water_color(color),125 if active else 80)
    light(im,38,y,22,23,(226,255,255))
    light(im,38,y,14,14,(248,255,255))
    return im


def string_light(w,level=1):
    im=Image.new("RGBA",(w,64))
    rng=Random(357)
    for x in range(0,w,51):
        light(im,x,32,110,rng.randrange(14,32),(0,139,208),86)
    for _ in range(w//4):
        x=rng.randrange(w)
        y=round(32+rng.gauss(0,3))
        light(im,x,y,rng.choice((12,24,39)),rng.choice((4,6,8)),
              (30,217,255),rng.choice((18,36,44)))
    im=im.filter(ImageFilter.GaussianBlur(1.8))
    im.putalpha(im.getchannel("A").point(lambda v:v*level))
    return im


def backdrop(w,h,line,guides=True,lanes=()):
    depth=line/h
    im=gradient(w,h,[(0,(1,5,13)),(depth,(3,18,38)),(1,(1,5,14))])
    vignette=Image.radial_gradient("L").point(lambda v:150*(v/255)**3).resize((w,h))
    im.paste((0,2,8,255),(0,0,w,h),vignette)
    rng=Random(31)
    for i in range(w//11):
        x,y=rng.randrange(w),rng.randrange(46,line)
        light(im,x,y,2,2,(68,205,244),rng.choice((16,28,42,60,80)))
        if i%9==0:
            light(im,x,y,6,6,(16,154,225),46)
    for width,alpha in [(11,5),(1,18)]:
        rail=gradient(width,line,[(0,(92,129,255,0)),(.4,(92,155,255,alpha//3)),
              (.85,(74,182,255,alpha)),(1,(133,244,255,alpha*2))])
        for x in lanes:
            im.alpha_composite(rail,(x-width//2,0))
    if guides:
        guide=gradient(w,5,[(0,(82,176,255,0)),(.5,(133,206,255,13)),(1,(82,176,255,0))])
        for y in range(line-PITCH,148,-PITCH):
            im.alpha_composite(guide,(0,y-2))
    im.alpha_composite(string_light(w,.86),(0,line-32))
    return im


def spotlight(color,level):
    im=Image.new("RGBA",(180,80))
    a=water_color(color)
    light(im,90,40,88,19,a,205)
    light(im,90,40,42,12,(200,255,255))
    im.putalpha(im.getchannel("A").point(lambda v:v*level/8))
    return im


BLOOM_FRAMES=20
BLOOM_STEP=.016
BLOOM_OFFSET=72  # 240 px sprite, surface at y=192


def reflection(color,travel):
    mask=Image.new("L",(216,64))
    rng=Random(52)
    for _ in range(44):
        dx=rng.uniform(-1,1)
        diffuse(mask,108+dx*(14+66*travel),32+rng.gauss(0,4),
                rng.randrange(13,32),rng.randrange(5,17),round(255-160*abs(dx)))
    patch=develop(mask,color,.82)
    patch.putalpha(patch.getchannel("A").point(lambda v:v*.64))
    return patch


@lru_cache(maxsize=80)
def bloom(color,frame):
    t=frame/BLOOM_FRAMES
    travel=1-(1-t)**2
    im=current((216,240),(108,192),22+154*travel,13+15*travel,
               18+sum(rgb(color)),t,color)
    im.alpha_composite(reflection(color,travel),(0,160))
    light(im,108,189,46,23,(207,255,255))
    im.putalpha(im.getchannel("A").point(lambda v:v*(1-t**5)**2))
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

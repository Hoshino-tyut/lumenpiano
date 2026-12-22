"""Logical 1104 x 690 canvas, scaled to a window or a borderless screen."""
import tkinter as tk
from time import perf_counter

W,H=1104,690
PITCH=64
REPEAT_HEIGHT=44
STEP_SECONDS=.5   # steady stream: one pitch every half second


class Viewport(tk.Canvas):
    def __init__(self,root,**kw):
        super().__init__(root,**kw)
        self.resize(W,H)

    def resize(self,w,h):
        self.factor=min(w/W,h/H)
        self.offset=((w-W*self.factor)/2,(h-H*self.factor)/2)

    def logical(self,x,y):
        return ((x-self.offset[0])/self.factor,(y-self.offset[1])/self.factor)

    def _points(self,coords):
        return [n*self.factor+self.offset[i%2] for i,n in enumerate(coords)]

    def create_text(self,*coords,**kw):
        return super().create_text(*self._points(coords),**kw)

    def create_image(self,*coords,**kw):
        return super().create_image(*self._points(coords),**kw)

    def create_line(self,*coords,**kw):
        return super().create_line(*self._points(coords),**kw)

    def create_oval(self,*coords,**kw):
        return super().create_oval(*self._points(coords),**kw)

    def create_polygon(self,*coords,**kw):
        return super().create_polygon(*self._points(coords),**kw)

    def create_rectangle(self,*coords,**kw):
        return super().create_rectangle(*self._points(coords),**kw)


class Flow:
    """Steady score position in chord units.

    Notes keep falling at one pitch per STEP_SECONDS. The stream only waits
    when the current note has reached the judgement line and the player has
    not pressed it yet. A correct press retargets the flow without rewinding,
    and pressing ahead speeds the stream up smoothly so the target stays in
    view; it never snaps or pauses between presses.
    """
    def __init__(self):
        self.rate=1.0
        self.reset(0)

    def reset(self,pos):
        self.value=float(pos)
        self.target=pos
        self.clock=0.

    def speed(self):
        if self.value>=self.target:
            return 0.
        return (self.rate/STEP_SECONDS)*max(1.,self.target-self.value)

    def sample(self,clock):
        if self.value>=self.target:
            return float(self.target)
        return min(float(self.target),self.value+self.speed()*max(0.,clock-self.clock))

    def aim(self,pos,clock):
        self.value=self.sample(clock)
        self.target=pos
        self.clock=clock

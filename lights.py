"""T88 live preview. No profile or flash commit commands."""
import threading
import time
from transport import sentry_active
from transport import Device, frame, HB_A

# Wire order from T88 Driver 1.0.0.1 preview, 16 LEDs per report.
ORDER = [*range(1,14),16,112,113,115,*range(19,32),103,116,
         117,118,*range(37,50),67,119,120,121,*range(55,67),85,
         *range(73,85),101,*range(91,101),102]
LED = {**dict(zip("QWERTYUIOP",range(38,48))),
       **dict(zip("ASDFGHJKL",range(56,65))),
       **dict(zip("ZXCVBNM",range(74,81)))}
START = frame(4,32,{9:9})

_PALETTE = ((12,82,225),(235,86,6))

def _colors(now="", upcoming="", wrong="", held=(), left="", right="", palette=_PALETTE,
            *, highlight=(0,175,145)):
    colors = {LED[k]:(60,24,0) for k in upcoming}
    colors.update({LED[k]:highlight for k in now})
    colors.update({LED[k]:palette[0] for k in left})
    colors.update({LED[k]:palette[1] for k in right})
    if wrong:
        colors[LED[wrong]]=(175,0,12)
    colors.update({LED[k]:(100,50,175) for k in held})
    return colors

def _pack(colors, default):
    data = b"".join(bytes((i,*colors.get(i,default))) for i in ORDER).ljust(576,b"\0")
    return [b"\0"+data[i:i+64] for i in range(0,576,64)]

def reports(now="", upcoming="", wrong="", default=(0,0,0), held=(), left='', right='', palette=_PALETTE):
    return _pack(_colors(now, upcoming, wrong, held, left, right, palette), default)

def preview_frames(now, upcoming, *, default=(0,0,0), **state):
    """循环播放一轮琥珀色预告。当前组保持高亮，分手色和按键反馈优先。"""
    colors = _colors(now=now, highlight=(0,235,195), **state)
    targets = {LED[k] for k in upcoming} - colors.keys()
    pulse = ((48,20,0), (88,38,0), (128,56,0), (88,38,0))
    return [_pack(colors | dict.fromkeys(targets, rgb), default) for rgb in pulse]

def wrong_flash_frames(key, *, default=(0,0,0), **state):
    """错键红闪两次，包括仍按住的错键。间隔和末帧恢复 reports 底色。"""
    colors = _colors(**state)
    flash = _pack(colors | {LED[key]: (255,0,0)}, default)
    base = _pack(colors, default)
    return [flash, base, flash.copy(), base.copy()]

def ripple_frames(key, *, default=(0,0,0), **state):
    """按对后从中心向三排字母键扩散，保留周围提示，末帧恢复底色。"""
    colors = _colors(**state)
    # 三排字母的首个 LED 编号相隔 18，按行列距离扩散，避免跨行回绕。
    row, col = divmod(LED[key] - LED["Q"], 18)
    rings = [{LED[key]}, set(), set()]
    for index in LED.values():
        y, x = divmod(index - LED["Q"], 18)
        distance = abs(y - row) + abs(x - col)
        if 0 < distance < len(rings) and index not in colors:
            rings[distance].add(index)
    shades = ((80,255,180), (40,160,110), (20,80,55))
    frames = [_pack(colors | dict.fromkeys(ring, rgb), default)
              for ring, rgb in zip(rings, shades)]
    return frames + [_pack(colors, default)]

def send(dev, packets):
    with dev._io_lock:
        for packet in packets:
            if not dev.set_feature(packet):
                raise OSError("T88 发送失败")

class Lights(threading.Thread):
    def __init__(self):
        super().__init__()
        self._target = ()
        self.wake = threading.Event()
        self.stop_event = threading.Event()
        self.status = "连接中…"

    @property
    def target(self):
        return self._target

    @target.setter
    def target(self, value):
        if value != self._target:
            self._target = value
            self.wake.set()

    def stop(self):
        self.stop_event.set()
        self.wake.set()

    @staticmethod
    def refresh(dev, packets, *, stable=False, latest=None):
        # On this T88 firmware a successful host write can still yield 00 or FF.
        def command(packet):
            send(dev, [packet])
            time.sleep(.003 if stable else .0015)
            # This firmware can answer 00/FF or a stale report right after a
            # write; re-read a couple of times before treating it as a miss.
            for attempt in range(3):
                reply = dev.get_feature(packet)
                if reply[:5] == packet[:4] + bytes([1]):
                    return True
                if attempt < 2:
                    time.sleep(.001)
            return False

        ready = command(START)
        for index in range(len(packets)):
            # Q starts in packet three. Latch before any playing key is sent.
            if index == 2 and latest is not None:
                packets = latest(packets)
            send(dev, [packets[index]])
            time.sleep(.002 if stable else .0013)
        finished = command(HB_A)
        return ready and finished

    def latest_note(self, packets):
        current = self.target
        if any(current):
            return reports(*current)
        return packets

    def run(self):
        try:
            with Device(background=False) as dev:
                misses = 0
                stable_until = 0
                while not self.stop_event.is_set():
                    if sentry_active():
                        self.status = "哨灯占用"
                        self.stop_event.wait(.35)
                        continue
                    self.wake.clear()
                    target = self.target
                    packets = reports(*target) if any(target) else reports(default=(14,14,14))
                    if self.refresh(dev, packets, stable=time.monotonic() < stable_until,
                                    latest=self.latest_note if any(target) else None):
                        misses = 0
                        self.status = "灯光同步中"
                        self.wake.wait(.032)
                    else:
                        stable_until = time.monotonic() + 2
                        misses += 1
                        if misses >= 6:
                            self.status = "回读重试中"
                        self.stop_event.wait(.008 if misses < 4 else .15)
                if not sentry_active():
                    self.refresh(dev, reports(default=(25,25,25)), stable=True)
                self.status = "已关闭"
        except Exception as exc:
            self.status = "连接失败 · 请重连"
            self.error = str(exc)

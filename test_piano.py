import unittest
from piano import Piano, tk, SONGS
from lights import reports, ORDER, LED

class Tests(unittest.TestCase):
    def test_packets(self):
        self.assertEqual(len(set(ORDER)),88)
        for key,idx in LED.items():
            packets=reports(key)
            self.assertEqual([len(p) for p in packets],[65]*9)
            data=b''.join(p[1:] for p in packets)
            self.assertEqual([data[j] for j in range(0,576,4) if any(data[j+1:j+4])],[idx])

    def test_lesson(self):
        r=tk.Tk()
        r.withdraw()
        p=Piano(r)
        self.addCleanup(p.close)
        p.sound=lambda *args: None
        p.down("S")
        self.assertEqual((p.pos,p.errors),(0,1))
        p.up("S")
        p.down("A")
        p.down("A")
        self.assertEqual(p.pos,1)
        for i in range(len(SONGS)):
            p.select(i)
            for k in p.song:
                p.down(k)
                p.up(k)
            self.assertEqual((p.pos,p.errors),(len(p.song),0))
        for k in "ADG":
            p.down(k)
        self.assertEqual(len(p.held),3)
        p.silence()
        self.assertFalse(p.held)

    def test_preview_sequence(self):
        from unittest.mock import patch
        from lights import Lights, START
        from transport import HB_A
        import threading
        with patch("lights.sentry_active", return_value=False), patch("lights.Device") as device:
            dev = device.return_value.__enter__.return_value
            dev.get_feature.side_effect = lambda cmd: cmd[:4]+bytes([1])
            frames = []
            initial = threading.Event()
            moved = threading.Event()
            def accept(packet):
                frames.append(packet)
                if len(frames) == 11:
                    initial.set()
                if len(frames) >= 22:
                    moved.set()
                return True
            dev.set_feature.side_effect = accept
            worker = Lights()
            worker.target = ("A", "", "")
            worker.start()
            try:
                self.assertTrue(initial.wait(2))
                self.assertEqual(frames[:11], [START] + reports("A") + [HB_A])
                worker.target = ("G", "", "")
                self.assertTrue(moved.wait(2))
                self.assertEqual(frames[11:22], [START] + reports("G") + [HB_A])
            finally:
                worker.stop_event.set()
                worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertFalse(any(p[:3] == bytes([0,4,240]) for p in frames))

    def test_windows_keys(self):
        import ctypes as ct
        r=tk.Tk()
        r.geometry("1x1")
        p=Piano(r)
        self.addCleanup(p.close)
        events=[]
        p.sound=lambda k,on: events.append((k,on))
        r.update()
        r.focus_force()
        r.update()
        for _ in range(2):
            for msg,param in [(256,0x1e0001),(257,0xc01e0001)]:
                ct.windll.user32.PostMessageW(r.winfo_id(),msg,65,param)
                r.update()
        self.assertEqual(events,[("A",True),("A",False)]*2)
        self.assertEqual(p.song[p.pos],"G")
        r.event_generate("<KeyPress-a>",state=8)
        self.assertIn("A",p.held)
        r.event_generate("<KeyRelease-a>",state=8)
        r.event_generate("<KeyPress-a>",state=4)
        self.assertFalse(p.held)

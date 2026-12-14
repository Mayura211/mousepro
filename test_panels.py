import unittest
import panels as p

class ClassicUI(unittest.TestCase):
    def test_render(self):
        font = p.load_font(48)
        for base, render, size in [
            (p.volume_base(), lambda b,n:p.volume_frame(b,n,font), (58,240)),
            (p.brightness_base(), p.brightness_frame, (56,220))]:
            frames=[render(base,n) for n in (0,50,100)]
            self.assertEqual(len({im.crop((0,0,size[0],44)).tobytes() for im in frames}),3)
            self.assertEqual(len({im.tobytes() for im in frames}),3)
            for im in frames:
                self.assertEqual(im.size,size)
                self.assertEqual(im.getpixel((0,0)),(1,1,1))

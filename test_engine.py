import unittest
from engine import *
class Routing(unittest.TestCase):
    devices={'hdmi':{'main':False},'usb':{'main':True}}
    def test_primary(self):
        self.assertEqual(target(self.devices,'auto'),'usb')
    def test_pin(self):
        self.assertEqual(target(self.devices,'hdmi'),'hdmi')
    def test_unplug(self):
        self.assertIsNone(target(self.devices,'headset'))
    def test_empty(self):
        self.assertIsNone(target({},'auto'))
    def test_secondary(self):
        self.assertIsNone(edge((0,0,1920,1080),-1,100,4))
    def test_negative(self):
        self.assertEqual(edge((-800,-100,0,500),-800,20,4),'audio')
        self.assertEqual(edge((-800,-100,0,500),-1,20,4),'screen')
    def test_corner(self):
        self.assertIsNone(edge((0,0,800,600),0,0,4))
    def test_limits(self):
        self.assertEqual(adjust(20,-500,3,'audio'),0)
        self.assertEqual(adjust(20,-500,3,'screen'),5)
        self.assertEqual(adjust(90,500,5,'audio'),100)
    def test_filter(self):
        self.assertEqual(opacity(100),0)
        self.assertLessEqual(opacity(0),.85)
    def test_auto(self):
        self.assertEqual(backend('Auto',None),'TV')
        self.assertEqual(backend('Auto',0),'DDC')
        self.assertEqual(backend('TV',50),'TV')

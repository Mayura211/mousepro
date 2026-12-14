import ctypes as c
from ctypes import wintypes as w
import win32api as api
from pycaw.pycaw import AudioUtilities

class Physical(c.Structure):
    _pack_ = 1
    _fields_ = [('handle',w.HANDLE),('description',w.WCHAR*128)]

dx=c.WinDLL('dxva2')
D=w.DWORD
P=c.POINTER(D)
for name, args in {
    'GetNumberOfPhysicalMonitorsFromHMONITOR':[w.HANDLE,P],
    'GetPhysicalMonitorsFromHMONITOR':[w.HANDLE,D,c.POINTER(Physical)],
    'DestroyPhysicalMonitors':[D,c.POINTER(Physical)],
    'GetMonitorBrightness':[w.HANDLE,P,P,P],
    'SetMonitorBrightness':[w.HANDLE,D]
}.items():
    getattr(dx,name).argtypes=args

def displays():
    out={}
    for h,_,rect in api.EnumDisplayMonitors():
        info=api.GetMonitorInfo(h)
        name=info['Device']
        try:
            dev=api.EnumDisplayDevices(name,0,1)
            key=dev.DeviceID or name
            label=dev.DeviceString
        except Exception:
            key,label=name,'Display'
        out[key]=dict(name=name.split('\\')[-1]+'  '+label,rect=tuple(rect),
                      main=bool(info['Flags']&1),handle=int(h))
    return out

def brightness(key,value=None):
    monitor=displays()[key]['handle']
    count=D()
    if not dx.GetNumberOfPhysicalMonitorsFromHMONITOR(monitor,c.byref(count)) or count.value!=1:
        raise RuntimeError('Use TV mode for mirrored or unsupported displays')
    devices=(Physical*1)()
    if not dx.GetPhysicalMonitorsFromHMONITOR(monitor,1,devices):
        raise RuntimeError('Monitor unavailable')
    try:
        h=devices[0].handle
        lo,cur,hi=D(),D(),D()
        if not dx.GetMonitorBrightness(h,c.byref(lo),c.byref(cur),c.byref(hi)) or hi.value<=lo.value:
            raise RuntimeError('DDC unavailable. Choose TV mode.')
        span=hi.value-lo.value
        if value is not None:
            if not dx.SetMonitorBrightness(h,lo.value+round(span*value/100)):
                raise RuntimeError('DDC write failed. Choose TV mode.')
            return value
        return round(100*(cur.value-lo.value)/span)
    finally:
        dx.DestroyPhysicalMonitors(1,devices)

def outputs():
    try:
        default=AudioUtilities.GetSpeakers().id
    except Exception:
        default=None
    collection=AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(0,1)
    out={}
    for i in range(collection.GetCount()):
        d=AudioUtilities.CreateDevice(collection.Item(i))
        if d:
            out[d.id]=dict(name=d.FriendlyName or d.id,main=d.id==default,device=d)
    return out

def volume(device,value=None):
    ep=device['device'].EndpointVolume
    if value is not None:
        ep.SetMasterVolumeLevelScalar(value/100,None)
    return round(ep.GetMasterVolumeLevelScalar()*100)

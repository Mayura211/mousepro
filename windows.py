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

names={}

def init_com():
    import pythoncom
    pythoncom.CoInitialize()

def wmi():
    import win32com.client
    return win32com.client.GetObject(r'winmgmts:\\.\root\wmi')

def instance_prefix(device_id):
    """Turn a monitor interface path into the matching WMI instance prefix."""
    parts=device_id.split('#')
    if len(parts)<3:
        return None
    return f'DISPLAY\\{parts[1]}\\{parts[2]}'.upper()+'_'

def wmi_find(cls,device_id):
    prefix=instance_prefix(device_id)
    if prefix:
        for item in wmi().InstancesOf(cls):
            if str(item.InstanceName).upper().startswith(prefix):
                return item
    return None

def friendly(device_id,fallback):
    """Model name from the monitor EDID, cached for the session."""
    if device_id not in names:
        try:
            item=wmi_find('WmiMonitorID',device_id)
            text=''.join(chr(n) for n in (item.UserFriendlyName or ()) if n).strip() if item else ''
        except Exception:
            text=''
        names[device_id]=text
    return names[device_id] or fallback

def displays():
    out={}
    for h,_,rect in api.EnumDisplayMonitors():
        info=api.GetMonitorInfo(h)
        name=info['Device']
        try:
            dev=api.EnumDisplayDevices(name,0,1)
            key=dev.DeviceID or name
            label=friendly(key,dev.DeviceString)
        except Exception:
            key,label=name,'Display'
        out[key]=dict(name=name.split('\\')[-1]+'  '+label,rect=tuple(rect),
                      main=bool(info['Flags']&1),handle=int(h))
    return out

def ddc(monitor,value):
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

def panel(key,value):
    """Built-in laptop screens do not speak DDC/CI; Windows exposes them via WMI."""
    if value is None:
        item=wmi_find('WmiMonitorBrightness',key)
        if item is None:
            raise RuntimeError('No hardware brightness control')
        return int(item.CurrentBrightness)
    item=wmi_find('WmiMonitorBrightnessMethods',key)
    if item is None:
        raise RuntimeError('No hardware brightness control')
    args=item.Methods_('WmiSetBrightness').InParameters.SpawnInstance_()
    args.Properties_.Item('Timeout').Value=0
    args.Properties_.Item('Brightness').Value=int(value)
    item.ExecMethod_('WmiSetBrightness',args)
    return value

def brightness(key,value=None):
    data=displays()
    if key not in data:
        raise RuntimeError('Monitor disconnected')
    try:
        return ddc(data[key]['handle'],value)
    except RuntimeError as error:
        try:
            return panel(key,value)
        except Exception:
            raise error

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

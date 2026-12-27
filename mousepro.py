from datetime import date
import ctypes as c, os, json, queue, time, threading, sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import win32api as api, win32gui as gui, win32con as wc
import pystray, updates, ui, themes
from brightness import Controller
from engine import edge_enabled, shortcut
from tkinter import messagebox
from PIL import Image, ImageDraw
from engine import target, edge, adjust, opacity, backend

# The handle argument must be pointer sized, and failure is reported by the return value.
try:
    set_context=c.windll.user32.SetProcessDpiAwarenessContext
    set_context.argtypes=[c.c_void_p]
    if not set_context(c.c_void_p(-4)):
        c.windll.user32.SetProcessDPIAware()
except Exception:
    c.windll.user32.SetProcessDPIAware()
import windows as win

import win32event
open_event=win32event.CreateEvent(None,False,False,r'Local\MousePro2Open')
mutex=c.windll.kernel32.CreateMutexW(None,False,'Local\\MouseProStudio2')
if c.windll.kernel32.GetLastError()==183:
    if '--tray' not in sys.argv:
        win32event.SetEvent(open_event)
    sys.exit()
path=Path(os.environ['LOCALAPPDATA'])/'MousePro2'/'preferences.json'
try:
    prefs=json.loads(path.read_text())
except Exception:
    prefs={}
root=tk.Tk()
if '--tray' in sys.argv:
    root.withdraw()
root.title('MousePro')
root.resizable(False,False)
ui.init(root)
px,label=ui.px,ui.label
bg,card,white,muted,mint=ui.BG,ui.CARD,ui.TEXT,ui.MUTED,ui.ACCENT
events=queue.Queue()
channels=['audio','screen']
devices={k:{} for k in channels}
pins={k:prefs.get(k,'auto') for k in channels}
modes=prefs.get('modes',{})
levels={}
methods={}
shades={}
rows={}
pending={}
soft={}                      # software dimming level per monitor, kept across rescans
generation=0
active=None
hold=tk.BooleanVar(value=prefs.get('hold',False))
speed=tk.IntVar(value=prefs.get('speed',5))
theme=tk.StringVar(value=prefs.get('theme','Auto') if prefs.get('theme','Auto') in themes.THEME_CHOICES else 'Auto')
warm=tk.BooleanVar(value=prefs.get('warm',False))
greeted_year=prefs.get('greeted_year')
last_audio={}
mode=tk.StringVar(value='Auto')
status=tk.StringVar(value='Detecting devices…')

choices=['F'+str(i) for i in (1,2,3,4,5,6,7,8,11,12)]
enabled=tk.BooleanVar(value=prefs.get('enabled',False))
bindings=[tk.StringVar(value=v) for v in prefs.get('bindings',['F7','F8'])]
repeat={}
controller=Controller(win.brightness,lambda *event:events.put(event),setup=win.init_com)

def save():
    try:
        path.parent.mkdir(exist_ok=True)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(pins,enabled=enabled.get(),bindings=[v.get() for v in bindings],modes=modes,hold=hold.get(),speed=speed.get(),theme=theme.get(),warm=warm.get(),greeted_year=greeted_year)))
        tmp.replace(path)
    except OSError:
        status.set('Preferences could not be saved.')

def button(parent,text,fn,tip=None,accent=False):
    b=ui.Button(parent,text,fn,accent)
    if tip:
        ui.Tooltip(b,tip)
    return b

def shade_color():
    return '#241000' if warm.get() else 'black'

def floatbox():
    box=tk.Toplevel(root,bg=shade_color())
    box.withdraw()
    box.overrideredirect(True)
    box.attributes('-topmost',True)
    box.attributes('-alpha',0.0)
    box.update_idletasks()
    return box

def place(box,rect,alpha):
    l,t,r,b=rect
    box.deiconify()
    box.update_idletasks()
    h=gui.GetParent(box.winfo_id()) or box.winfo_id()
    flags=gui.GetWindowLong(h,-20)
    gui.SetWindowLong(h,-20,flags|0x80000|0x20|0x8000000|0x80)
    gui.SetWindowPos(h,-1,l,t,r-l,b-t,0x10|0x40)
    box.attributes('-alpha',alpha)

from panels import SidePanels, NewYearGreeting
sides=SidePanels(root,ui.scale,theme.get())
def clear(key):
    if key in shades:
        shades.pop(key).destroy()

def dim(key,value):
    if value>=100:
        clear(key)
    else:
        if key not in shades:
            shades[key]=floatbox()
        place(shades[key],devices['screen'][key]['rect'],opacity(value))

def current(k):
    return target(devices[k],pins[k])

def display_method(key):
    return methods.get(key,'Checking…' if key else 'Offline')

def render(k):
    combo,bar,amount,lock,detail=rows[k]
    key=current(k)
    data=devices[k]
    names=['Follow Windows default' if k=='audio' else 'Follow primary display']
    names.extend(str(i+1)+'   '+v['name']+('   • Primary' if v['main'] else '') for i,v in enumerate(data.values()))
    if pins[k]!='auto' and not key:
        names.append('Pinned device offline')
    combo['values']=names
    combo.current(0 if pins[k]=='auto' else list(data).index(key)+1 if key else len(names)-1)
    lock.config(text='Unpin' if pins[k]!='auto' else 'Pin device')
    lock.set_accent(pins[k]!='auto')
    val=levels.get((k,key))
    bar.set(val,val is not None)
    amount.config(text='—' if val is None else str(val)+'%')
    if not data:
        note='No audio output detected. Connect a device, then Refresh.' if k=='audio' else 'No display detected. Reconnect, then Refresh.'
    else:
        note=data[key]['name'] if key else 'Pinned device is offline'
        if k=='screen':
            mode.set(modes.get(key,'Auto'))
            note+='  ·  '+display_method(key)
    detail.config(text=note[:72])

def choose(k,pin):
    global active
    active=None
    pins[k]=pin
    render(k)
    save()

def select(k):
    i=rows[k][0].current()
    if 0<=i<=len(devices[k]):
        choose(k,(['auto']+list(devices[k]))[i])

def pin(k):
    if pins[k]!='auto':
        choose(k,'auto')
    elif current(k):
        choose(k,current(k))

def configure(key,value):
    method=backend(modes.get(key,'Auto'),value)
    if method=='TV':
        level=soft.get(key,100)
        levels['screen',key]=level
        methods[key]='TV • software dimming'
        dim(key,level)
    else:
        clear(key)
        levels['screen',key]=value
        methods[key]='Hardware control' if value is not None else 'DDC unavailable • select TV'
    render('screen')

def load(k):
    try:
        found=win.outputs() if k=='audio' else win.displays()
        devices[k]=dict(sorted(found.items(),key=lambda item:not item[1]['main']))
    except Exception as e:
        if '--smoke' in sys.argv: raise
        devices[k]={}
        status.set(str(e)[:70])

def scan_audio():
    for item in [i for i in pending if i[0]=='audio']:
        del pending[item]
    for item in [i for i in levels if i[0]=='audio']:
        del levels[item]
    load('audio')
    for key,d in devices['audio'].items():
        try:
            levels['audio',key]=win.volume(d)
        except Exception:
            status.set('Audio device unavailable. Reconnect and refresh.')
    render('audio')

def scan_screens():
    global generation
    generation+=1
    controller.reset()
    for item in [i for i in pending if i[0]=='screen']:
        del pending[item]
    for key in list(shades):
        clear(key)
    methods.clear()
    for item in [i for i in levels if i[0]=='screen']:
        del levels[item]
    sides.hover(None,None)
    sides.layout(api.GetSystemMetrics(0),api.GetSystemMetrics(1))
    load('screen')
    for key in devices['screen']:
        if modes.get(key)=='TV':
            configure(key,None)
        else:
            controller.probe(key,generation)
    render('screen')

def rebuild_quick():
    if popup is not None:
        mixer(quick_kind,page)

def scan():
    global active
    dismiss()
    active=None
    status.set('Ready   ·   Choose TV mode if hardware brightness has no effect.')
    scan_audio()
    scan_screens()

def clear_filters():
    soft.clear()
    scan()

def refresh_levels():
    """Re-read hardware brightness, which can change from the monitor's own buttons."""
    for key in devices['screen']:
        if not methods.get(key,'TV').startswith('TV') and ('screen',key) not in pending:
            controller.probe(key,generation)

def change_mode(event):
    key=current('screen')
    if key:
        modes[key]=mode.get()
        soft.pop(key,None)
        save()
        scan_screens()

def setlevel(k,v,key=None):
    if key is None:
        key=current(k)
    if not key or levels.get((k,key)) is None:
        return
    v=max(5 if k=='screen' else 0,min(100,int(round(float(v)))))
    if v==levels[k,key]:
        render(k)
        return
    levels[k,key]=v
    pending[k,key]=v
    if key==current(k):
        render(k)

def flush():
    for (k,key),v in list(pending.items()):
        del pending[k,key]
        try:
            if k=='audio':
                win.volume(devices[k][key],v)
            elif methods.get(key,'').startswith('TV'):
                soft[key]=v
                dim(key,v)
            else:
                controller.set(key,v,generation)
            if key==current(k) and not popup: sides.show(k,v)
        except Exception as e:
            if '--smoke' in sys.argv: raise
            status.set(str(e)[:70])
    root.after(65,flush)

def toggle():
    global active
    active=None
    hold.set(not hold.get())
    sides.hover(None,None)
    sync_lock()
    save()

def sync_lock():
    locked=hold.get()
    pause.config(text='Unlock edges   F9' if locked else 'Lock edges   F9')
    pause.set_accent(locked)
    lock_label.config(text='Edges locked  ·  hold Ctrl to use' if locked else 'Edges unlocked')

def check_updates():
    update_btn.config(state='disabled',text='Checking…')
    def worker():
        try:
            result=updates.check()
        except Exception:
            result=False
        events.put(lambda:finish_check(result))
    threading.Thread(target=worker,daemon=True).start()

def finish_check(info):
    update_btn.config(state='normal',text='Check for updates')
    if info is False:
        messagebox.showerror('MousePro','Could not check for a verified update. Please try again later.',parent=root)
    elif info is None:
        messagebox.showinfo('MousePro','You have the latest available installer.',parent=root)
    elif messagebox.askyesno('MousePro',f'{info[0]} is available ({info[1]/1048576:.1f} MB).\nDownload inside MousePro?',parent=root):
        begin_download(info)

def begin_download(info):
    update_btn.config(state='disabled',text='Downloading…')
    window=tk.Toplevel(root,bg=bg)
    ui.dark_titlebar(window)
    window.title('MousePro update')
    window.transient(root)
    window.resizable(False,False)
    window.grab_set()
    label(window,'MousePro  ·  '+info[0],white,14,True).pack(padx=30,pady=(20,8))
    meter=ttk.Progressbar(window,length=px(320),maximum=100)
    meter.pack(padx=24,pady=8)
    note=label(window,'Connecting to GitHub…',muted)
    note.pack()
    stop=threading.Event()
    def reset():
        update_btn.config(state='normal',text='Check for updates')
        window.destroy()
    def cancel():
        stop.set()
        action.config(state='disabled')
        note.config(text='Cancelling…')
    action=button(window,'Cancel',cancel)
    action.pack(pady=16)
    window.protocol('WM_DELETE_WINDOW',cancel)
    def progress(n):
        if not stop.is_set():
            meter.config(value=n)
            note.config(text=f'Downloading   {n}%' if n<100 else 'Verifying SHA-256…')
    def complete(dest):
        if stop.is_set() or not dest:
            reset()
            if dest:
                dest.unlink(missing_ok=True)
            if not stop.is_set():
                messagebox.showerror('MousePro','Download or verification failed. No changes were made.',parent=root)
            return
        def later():
            reset()
            dest.unlink(missing_ok=True)
        def apply():
            try:
                updates.install(dest,info)
            except (OSError,ValueError):
                messagebox.showerror('MousePro','Could not start the verified installer.',parent=window)
                return
            window.withdraw()
            events.put(quit_app)
        note.config(text='Verified  ·  MousePro will close and reopen.')
        action.config(text='Install and restart',command=apply,state='normal')
        window.protocol('WM_DELETE_WINDOW',later)
    def worker():
        try:
            dest=updates.download(info,path.parent/'Downloads',
                lambda percent:events.put(lambda:progress(percent)),stop)
        except Exception:
            dest=None
        events.put(lambda:complete(dest))
    threading.Thread(target=worker,daemon=True).start()

def show():
    root.deiconify()
    root.lift()
    refresh_levels()

def quit_app():
    controller.stop()
    tray.stop()
    root.destroy()

popup=None
quick_rows={}
quick_kind=None
page=0
def dismiss():
    global popup, quick_kind, active
    if popup:
        popup.destroy()
    popup=quick_kind=active=None
    quick_rows.clear()

def refresh_quick():
    if popup is None:
        return
    k=quick_kind
    for key,(slider,reading,pinbtn,note) in quick_rows.items():
        value=levels.get((k,key))
        slider.set(value,value is not None)
        reading.config(text='—' if value is None else f'{value}%')
        pinned=pins[k]==key
        pinbtn.config(text='Unpin' if pinned else 'Pin')
        pinbtn.set_accent(pinned)
        d=devices[k].get(key)
        if d:
            note.config(text=('Primary  ·  ' if d['main'] else '')+('Playback' if k=='audio' else display_method(key)))

def quick_pin(k,key):
    choose(k,'auto' if pins[k]==key else key)
    refresh_quick()

def mixer(k,index=0):
    global popup,quick_kind,page
    dismiss()
    sides.hover(None,None)
    quick_kind=k
    popup=tk.Toplevel(root,bg=ui.LINE)
    popup.withdraw()
    popup.overrideredirect(True)
    popup.attributes('-topmost',True)
    popup.bind('<Escape>',lambda e:dismiss())
    body=tk.Frame(popup,bg=bg)
    body.pack(padx=1,pady=1)
    header=tk.Frame(body,bg=bg)
    header.pack(fill='x',padx=px(14),pady=px(10))
    label(header,'Audio outputs' if k=='audio' else 'Displays',white,13,True).pack(side='left')
    button(header,'×',dismiss,'Close (Esc)').pack(side='right')
    items=list(devices[k])
    count=max(1,min(4,(api.GetSystemMetrics(1)-px(200))//px(150)))
    page=max(0,min(index,(len(items)-1)//count))
    if not items:
        label(body,'No audio output detected' if k=='audio' else 'No display detected',muted).pack(padx=px(60),pady=px(24))
    for n,key in enumerate(items[page*count:(page+1)*count],page*count+1):
        d=devices[k][key]
        if k=='audio' and (k,key) not in pending:
            try:
                levels[k,key]=win.volume(d)
            except Exception:
                levels[k,key]=None
        box=tk.Frame(body,bg=card,padx=px(12),pady=px(8))
        box.pack(fill='x',padx=px(12),pady=px(3))
        accent=ui.ACCENT if k=='audio' else ui.SUN
        name=label(box,f"{n}   {d['name']}",white,10,True)
        name.config(wraplength=px(270),justify='left')
        name.grid(row=0,column=0,sticky='w')
        pinbtn=button(box,'Pin',lambda key=key:quick_pin(k,key),'Use this device for edge and keyboard control')
        pinbtn.config(width=5)
        pinbtn.grid(row=0,column=1,sticky='e')
        note=label(box,'',muted,9)
        note.grid(row=1,column=0,sticky='w')
        def apply(value,key=key):
            setlevel(k,value,key)
            refresh_quick()
        slider=ui.Slider(box,apply,accent,5 if k=='screen' else 0,length=280)
        slider.grid(row=2,column=0,pady=(px(4),0))
        reading=label(box,'',white,11,True)
        reading.config(width=5,anchor='e')
        reading.grid(row=2,column=1,sticky='e')
        quick_rows[key]=(slider,reading,pinbtn,note)
    footer=tk.Frame(body,bg=bg)
    footer.pack(fill='x',padx=px(12),pady=px(10))
    button(footer,'Follow default',lambda: (choose(k,'auto'),refresh_quick())).pack(side='left')
    if page:
        button(footer,'‹',lambda:mixer(k,page-1),'Previous devices').pack(side='left',padx=px(4))
    if (page+1)*count<len(items):
        button(footer,'›',lambda:mixer(k,page+1),'More devices').pack(side='left')
    button(footer,'Settings',lambda:(dismiss(),show())).pack(side='right')
    refresh_quick()
    popup.update_idletasks()
    w,h=popup.winfo_reqwidth(),popup.winfo_reqheight()
    x=px(78) if k=='audio' else max(0,api.GetSystemMetrics(0)-w-px(78))
    popup.geometry(f'+{x}+{max(0,(api.GetSystemMetrics(1)-h)//2)}')
    popup.deiconify()
    popup.lift()
    if k=='screen':
        refresh_levels()

def toggle_mute():
    key=current('audio')
    val=levels.get(('audio',key))
    if not key or val is None:
        return
    if val>0:
        last_audio[key]=val
        setlevel('audio',0,key)
    else:
        setlevel('audio',last_audio.get(key,50),key)
    refresh_quick()

def toggle_warm():
    col=shade_color()
    for box in shades.values():
        box.config(bg=col)
    save()

def icon_click(k,event):
    if event.y<=px(45) and edge_enabled(hold.get(),bool(api.GetAsyncKeyState(17)&0x8000)):
        if quick_kind==k:
            dismiss()
        else:
            mixer(k)

for kind,panel in sides.items.items():
    panel.label.bind('<Button-1>',lambda e,k=kind:icon_click(k,e))
    if kind=='audio':
        panel.label.bind('<Button-2>',lambda e:toggle_mute() if e.y<=px(45) and edge_enabled(hold.get(),bool(api.GetAsyncKeyState(17)&0x8000)) else None)
    panel.label.bind('<Motion>',lambda e:e.widget.config(cursor='hand2' if e.y<=px(45) else ''))

def handle_shortcuts():
    if not enabled.get():
        return
    pair=[111+int(v.get()[1:]) for v in bindings]
    now=time.monotonic()
    for code in pair:
        if api.GetAsyncKeyState(code)&0x8000:
            if now>=repeat.get(code,0):
                k,delta=shortcut(code,pair,bool(api.GetAsyncKeyState(16)&0x8000))
                value=levels.get((k,current(k)))
                if value is not None:
                    setlevel(k,value+delta)
                    refresh_quick()
                repeat[code]=now+(.1 if code in repeat else .36)
        else:
            repeat.pop(code,None)

def save_keys(event=None):
    if bindings[0].get()==bindings[1].get():
        other=1 if event and event.widget==keyboxes[0] else 0
        bindings[other].set(next(x for x in choices if x!=bindings[1-other].get()))
    repeat.clear()
    save()

def hardware_event(action,key,g,value):
    if g!=generation or key not in devices['screen']:
        return
    # A newer request from the user always wins over an older reading.
    if ('screen',key) in pending or controller.has_write(key):
        return
    known=levels.get(('screen',key))
    if action=='probe':
        # One failed re-read must not switch a working monitor to another mode.
        if value is not None or known is None:
            configure(key,value)
    elif action=='level':
        levels['screen',key]=value
        render('screen')
    else:
        if value is not None:
            levels['screen',key]=value
        render('screen')
        status.set('Monitor did not accept the change. Try again, or choose TV mode.')
    refresh_quick()

keys=set()
def tick():
    global active
    if win32event.WaitForSingleObject(open_event,0)==0:
        show()
    while not events.empty():
        event=events.get()
        if callable(event):
            event()
            if event==quit_app:
                return
            continue
        hardware_event(*event)
    for code,fn in [(120,toggle),(121,show)]:
        if api.GetAsyncKeyState(code)&0x8000:
            if code not in keys:
                keys.add(code)
                fn()
        else:
            keys.discard(code)
    rect=next((d['rect'] for d in devices['screen'].values() if d['main']),None)
    try:
        x,y=api.GetCursorPos()
    except Exception:
        active=None
        root.after(200,tick)
        return
    handle_shortcuts()
    if popup:
        active=None
        if api.GetAsyncKeyState(27)&0x8000:
            dismiss()
        elif api.GetAsyncKeyState(1)&0x8000:
            if root.winfo_containing(x,y) is None:
                dismiss()
        root.after(30,tick)
        return
    allowed=edge_enabled(hold.get(),bool(api.GetAsyncKeyState(17)&0x8000))
    k=edge(rect,x,y,4) if rect and allowed else None
    if not k and rect and allowed and not sides.focus:
        for candidate,panel in sides.items.items():
            if panel.visible and panel.y<=y<panel.y+panel.h and panel.shown_x<=x<panel.shown_x+panel.w:
                k=candidate
                break
    if not k and sides.focus and rect and allowed:
        panel=sides.items[sides.focus]
        if panel.y<=y<panel.y+panel.h and 0<=x<rect[2]:
            if (sides.focus=='audio' and x<panel.shown_x+panel.w) or (sides.focus=='screen' and x>=panel.shown_x):
                k=sides.focus
    key=current(k) if k else None
    value=levels.get((k,key))
    sides.hover(k,value)
    if value is None or edge(rect,x,y,4)!=k:
        active=None
    elif not active or active[:2]!=(k,key):
        active=(k,key,time.monotonic(),y,value)
    elif time.monotonic()-active[2]<.18:
        active=(*active[:3],y,value)
    else:
        new=adjust(active[4],active[3]-y,speed.get(),k)
        if new!=value:
            setlevel(k,new)
    root.after(30,tick)

def monitor():
    global active
    try:
        screens=win.displays()
        sound=win.outputs()
        def signature(data):
            return {i:(d['main'],d.get('rect')) for i,d in data.items()}
        screen_change=signature(screens)!=signature(devices['screen'])
        audio_change=signature(sound)!=signature(devices['audio'])
        # Audio and display changes are handled apart, so plugging in a headset
        # never touches brightness.
        if screen_change or audio_change:
            active=None
            if audio_change:
                scan_audio()
                status.set('Audio devices updated.')
            if screen_change:
                scan_screens()
                status.set('Displays updated.')
            rebuild_quick()
        elif not active:
            key=current('audio')
            if key and ('audio',key) not in pending:
                val=win.volume(sound[key])
                if val!=levels.get(('audio',key)):
                    levels['audio',key]=val
                    render('audio')
                    refresh_quick()
    except Exception:
        status.set('Device check failed • use Refresh.')
    root.after(3500,monitor)

top=tk.Frame(root,bg=bg)
top.pack(fill='x',padx=px(20),pady=(px(16),px(10)))
label(top,'MousePro',white,18,True).pack(side='left')
label(top,'  '+updates.VERSION,muted,9).pack(side='left',pady=(px(8),0))
holiday_lbl=label(top,'',mint,9,True)
holiday_lbl.pack(side='left',padx=(px(10),0),pady=(px(8),0))
update_btn=button(top,'Check for updates',check_updates)
update_btn.config(width=17)
update_btn.pack(side='right')
button(top,'Refresh',scan,'Detect devices again and reset TV filters').pack(side='right',padx=px(6))
tabs=ttk.Notebook(root)
tabs.pack(fill='both',expand=True,padx=px(20))
devices_tab=tk.Frame(tabs,bg=bg)
controls_tab=tk.Frame(tabs,bg=bg)
tabs.add(devices_tab,text='Devices')
tabs.add(controls_tab,text='Controls & keys')

def card_frame(parent,pady):
    outer=tk.Frame(parent,bg=ui.LINE)
    outer.pack(fill='x',pady=pady)
    inner=tk.Frame(outer,bg=card,padx=px(16),pady=px(12))
    inner.pack(fill='x',padx=1,pady=1)
    return inner

label(devices_tab,'Click the speaker or sun at the screen edge to adjust individual devices.',muted,9).pack(anchor='w',pady=(px(10),px(2)))
for k,title,color,every in [('audio','Volume  ·  left edge',ui.ACCENT,'All outputs  ›'),('screen','Brightness  ·  right edge',ui.SUN,'All displays  ›')]:
    f=card_frame(devices_tab,px(5))
    f.columnconfigure(0,weight=1)
    f.columnconfigure(1,minsize=px(116))
    head=tk.Frame(f,bg=card)
    head.grid(row=0,column=0,columnspan=2,sticky='ew')
    label(head,title,white,11,True).pack(side='left')
    button(head,every,lambda k=k:mixer(k),'Separate slider for every device').pack(side='right')
    combo=ttk.Combobox(f,width=42,state='readonly')
    combo.grid(row=1,column=0,pady=px(8),sticky='ew',padx=(0,px(10)))
    combo.bind('<<ComboboxSelected>>',lambda e,k=k:select(k))
    lock=button(f,'Pin device',lambda k=k:pin(k),'Keep controlling this device when the default changes')
    lock.config(width=10)
    lock.grid(row=1,column=1,sticky='ew')
    bar=ui.Slider(f,lambda v,k=k:setlevel(k,v),color,5 if k=='screen' else 0,length=360)
    bar.grid(row=2,column=0,sticky='ew',padx=(0,px(10)))
    amount=label(f,'—',white,20,True)
    amount.grid(row=2,column=1,sticky='e')
    detail=label(f,'',muted,9)
    detail.config(anchor="w",width=1)
    detail.grid(row=3,column=0,columnspan=2,sticky='ew')
    rows[k]=combo,bar,amount,lock,detail
    if k=='screen':
        label(f,'Brightness mode  ·  TV uses a screen filter',muted,9).grid(row=4,column=0,sticky='w',pady=(px(8),0))
        method=ttk.Combobox(f,width=8,textvariable=mode,state='readonly',values=['Auto','DDC','TV'])
        method.grid(row=4,column=1,sticky='ew',pady=(px(8),0))
        method.bind('<<ComboboxSelected>>',change_mode)
tools=card_frame(controls_tab,(px(12),px(5)))
tools.columnconfigure(0,weight=1)
lock_label=label(tools,'',white,11,True)
lock_label.grid(row=0,column=0,sticky='w')
pause=button(tools,'',toggle,'Stop accidental changes at the screen edges')
pause.config(width=17)
pause.grid(row=0,column=1,sticky='e')
sync_lock()
line=tk.Frame(tools,bg=card)
line.grid(row=1,column=0,sticky='w',pady=(px(10),0))
label(line,'Sensitivity   ',muted,9).pack(side='left')
sens=ttk.Combobox(line,width=3,values=[2,3,5,7,10],textvariable=speed,state='readonly')
sens.pack(side='left')
sens.bind('<<ComboboxSelected>>',lambda e:save())
label(line,'   pixels per 1%  ·  F10 opens settings',muted,9).pack(side='left')
button(tools,'Clear TV filters',clear_filters).grid(row=1,column=1,sticky='e',pady=(px(10),0))
look=tk.Frame(tools,bg=card)
look.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(px(10),0))
look.columnconfigure(1,weight=1)
label(look,'Theme   ',muted,9).grid(row=0,column=0,sticky='w')
theme_box=ttk.Combobox(look,width=11,values=themes.THEME_CHOICES,textvariable=theme,state='readonly')
theme_box.grid(row=0,column=1,sticky='w')
tk.Checkbutton(look,text='Warm night filter (TV mode)',variable=warm,command=toggle_warm,fg=white,bg=card,
               selectcolor=ui.CONTROL,activebackground=card,activeforeground=white,highlightthickness=0,bd=0).grid(row=0,column=2,sticky='e')
kb=card_frame(controls_tab,px(5))
kb.columnconfigure(0,weight=1)
label(kb,'Keyboard shortcuts',white,11,True).grid(row=0,column=0,sticky='w')
tk.Checkbutton(kb,text='Enable',variable=enabled,command=save_keys,fg=white,bg=card,selectcolor=ui.CONTROL,
               activebackground=card,activeforeground=white,highlightthickness=0,bd=0).grid(row=0,column=1,sticky='e')
label(kb,'Press the keys for volume. Hold Shift with them for brightness.',muted,9).grid(row=1,column=0,columnspan=2,sticky='w',pady=px(6))
keyboxes=[]
for i,title in enumerate(['Decrease   − 2%','Increase   + 2%']):
    label(kb,title,white).grid(row=i+2,column=0,sticky='w',pady=px(8))
    box=ttk.Combobox(kb,width=8,textvariable=bindings[i],values=choices,state='readonly')
    box.grid(row=i+2,column=1,sticky='e')
    box.bind('<<ComboboxSelected>>',save_keys)
    keyboxes.append(box)
label(kb,'Keys also reach the active app. F9 locks mouse edges only.',muted,9).grid(row=4,column=0,columnspan=2,sticky='w',pady=px(6))
tk.Label(root,textvariable=status,fg=muted,bg=bg,font=('Segoe UI',9),width=1,anchor='w').pack(fill='x',padx=px(20),pady=px(6))
bottom=tk.Frame(root,bg=bg)
bottom.pack(fill='x',padx=px(20),pady=(0,px(14)))
button(bottom,'Exit',quit_app,'Close MousePro and remove filters').pack(side='left')
hide_btn=button(bottom,'Hide to tray',root.withdraw,accent=True)
hide_btn.pack(side='right')
ui.dark_titlebar(root)
def tray_image(pal):
    im=Image.new('RGBA',(64,64),bg)
    draw=ImageDraw.Draw(im)
    for x,y in [(12,28),(28,10),(44,20)]:
        draw.rounded_rectangle((x,y,x+8,52),4,fill=pal['accent'])
    if pal.get('effect'):
        draw.ellipse((46,6,58,18),fill=pal['sun'])
    return im
def menu_item(name,fn,default=False):
    return pystray.MenuItem(name,lambda icon,item:events.put(fn),default=default)
tray=pystray.Icon('MousePro2',tray_image(themes.palette(theme.get())),'MousePro',pystray.Menu(
    menu_item('Open',show,True),menu_item('Mute / unmute audio',toggle_mute),
    menu_item('Lock / unlock edges (F9)',toggle),
    menu_item('Clear filters',clear_filters),menu_item('Exit',quit_app)))
def apply_theme(event=None):
    pal=themes.palette(theme.get())
    ui.set_theme_colors(pal['accent'],pal['accent_hover'],pal['sun'],root)
    rows['audio'][1].set_color(pal['accent'])
    rows['screen'][1].set_color(pal['sun'])
    sides.set_theme(theme.get())
    badge=themes.holiday_badge(theme.get())
    holiday_lbl.config(text=badge or '',fg=pal['accent'])
    tray.icon=tray_image(pal)
    sync_lock()
    render('audio')
    render('screen')
    hide_btn.set_accent(True)
    if event is not None:
        save()
theme_box.bind('<<ComboboxSelected>>',apply_theme)
apply_theme()
def show_new_year_greeting():
    global greeted_year
    today=date.today()
    if themes.should_greet_new_year(theme.get(),greeted_year,today):
        greeted_year=today.year
        save()
        NewYearGreeting(root,today.year,ui.scale)

if __name__=='__main__':
    controller.start()
    scan()
    if '--smoke' in sys.argv:
        def fail(*args):
            sys.excepthook(*args)
            os._exit(1)
        root.report_callback_exception=fail
        sides.show('audio',65)
        sides.show('screen',75)
        NewYearGreeting(root,2027,ui.scale,duration_ms=250)
        class TestEndpoint:
            def GetMasterVolumeLevelScalar(self): return 0.5
        class TestOutput:
            EndpointVolume=TestEndpoint()
        for kind in channels:
            devices[kind]={str(i):dict(name=f'Test {i}',main=i==0,device=TestOutput()) for i in range(5)}
            pins[kind]='auto'
            for i in range(5):
                levels[kind,str(i)]=50
        mixer('audio')
        setlevel('audio',75,'1')
        assert current('audio')=='0' and levels['audio','0']==50 and pending['audio','1']==75
        tabs.select(controls_tab)
        root.after(150,lambda:mixer('screen'))
        root.after(400,root.destroy)
        root.mainloop()
    else:
        tray.run_detached()
        root.protocol('WM_DELETE_WINDOW',root.withdraw)
        if themes.should_greet_new_year(theme.get(),greeted_year):
            root.after(300000,show_new_year_greeting)
        tick()
        flush()
        root.after(3500,monitor)
        root.mainloop()

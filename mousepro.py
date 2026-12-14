import ctypes as c, os, json, queue, time, threading, sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import win32api as api, win32gui as gui, win32con as wc
import pystray, updates
from engine import edge_enabled, shortcut
from tkinter import messagebox
from PIL import Image, ImageDraw
from engine import target, edge, adjust, opacity, backend

try:
    c.windll.user32.SetProcessDpiAwarenessContext(-4)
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
root.title('MousePro   /   2.0 beta')
bg='#101320'
card='#1d2336'
mint='#83ebd0'
white='#f2f6ff'
muted='#afbdd3'
root.configure(bg=bg)
root.resizable(False,False)
root.option_add('*Font','{Segoe UI} 10')
root.option_add('*TCombobox*Listbox.font','{Segoe UI} 10')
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
busy=set()
generation=0
active=None
hold=tk.BooleanVar(value=prefs.get('hold',False))
speed=tk.IntVar(value=prefs.get('speed',5))
mode=tk.StringVar(value='Auto')
status=tk.StringVar(value='Detecting devices…')

choices=['F'+str(i) for i in (1,2,3,4,5,6,7,8,11,12)]
enabled=tk.BooleanVar(value=prefs.get('enabled',False))
bindings=[tk.StringVar(value=v) for v in prefs.get('bindings',['F7','F8'])]
repeat={}

def save():
    try:
        path.parent.mkdir(exist_ok=True)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(pins,enabled=enabled.get(),bindings=[v.get() for v in bindings],modes=modes,hold=hold.get(),speed=speed.get())))
        tmp.replace(path)
    except OSError:
        status.set('Preferences could not be saved.')

def label(parent,text,color=white,size=10,bold=False):
    return tk.Label(parent,text=text,bg=parent['bg'],fg=color,
                    font=('Segoe UI',size,'bold' if bold else 'normal'))

def button(parent,text,fn):
    return tk.Button(parent,text=text,command=fn,bg='#304057',fg=white,bd=0,
                     padx=13,pady=6,activebackground=mint,cursor='hand2')

def floatbox():
    box=tk.Toplevel(root,bg='black')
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

from panels import SidePanels
sides=SidePanels(root)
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
    val=levels.get((k,key))
    bar.config(state='normal')
    bar.set(val if val is not None else 0)
    if val is None:
        bar.config(state='disabled')
    amount.config(text='—' if val is None else str(val)+'%')
    note=data[key]['name'] if key else 'No active target'
    if k=='screen':
        mode.set(modes.get(key,'Auto'))
        note+='  /  '+methods.get(key,'Checking…' if key else 'Offline')
    detail.config(text=note[:65])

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

def probe(key,g):
    try:
        value=win.brightness(key)
    except Exception:
        value=None
    events.put(('probe',key,g,value))

def configure(key,value):
    method=backend(modes.get(key,'Auto'),value)
    if method=='TV':
        levels['screen',key]=100
        methods[key]='TV • software dimming'
    else:
        levels['screen',key]=value
        methods[key]='DDC hardware' if value is not None else 'DDC unavailable • select TV'
    render('screen')

def scan():
    global generation,active
    dismiss()
    generation+=1
    active=None
    pending.clear()
    for key in list(shades):
        clear(key)
    methods.clear()
    levels.clear()
    sides.hover(None,None)
    sides.layout(api.GetSystemMetrics(0),api.GetSystemMetrics(1))
    status.set('Ready   /   Choose TV if hardware brightness has no effect.')
    for k,fn in zip(channels,[win.outputs,win.displays]):
        try:
            devices[k]=dict(sorted(fn().items(),key=lambda item:not item[1]['main']))
        except Exception as e:
            if '--smoke' in sys.argv: raise
            devices[k]={}
            status.set(str(e)[:70])
        for key,d in devices[k].items():
            if k=='audio':
                try:
                    levels[k,key]=win.volume(d)
                except Exception:
                    status.set('Audio device unavailable. Reconnect and refresh.')
            elif modes.get(key)=='TV':
                configure(key,None)
            else:
                threading.Thread(target=probe,args=(key,generation),daemon=True).start()
        render(k)

def change_mode(event):
    key=current('screen')
    if key:
        modes[key]=mode.get()
        save()
        scan()

def setlevel(k,v,key=None):
    if key is None:
        key=current(k)
    if not key or levels.get((k,key)) is None:
        return
    v=max(5 if k=='screen' else 0,min(100,int(float(v))))
    levels[k,key]=v
    pending[k,key]=v
    if key!=current(k): return
    rows[k][1].set(v)
    rows[k][2].config(text=str(v)+'%')

def write(key,v,g):
    try:
        win.brightness(key,v)
        error=None
    except Exception as e:
        error=str(e)
    events.put(('write',key,g,error))

def flush():
    for (k,key),v in list(pending.items()):
        if key in busy:
            continue
        del pending[k,key]
        try:
            if k=='audio':
                win.volume(devices[k][key],v)
            elif methods[key].startswith('TV'):
                dim(key,v)
            else:
                busy.add(key)
                threading.Thread(target=write,args=(key,v,generation),daemon=True).start()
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
    pause.config(text='Unlock edges   F9' if locked else 'Lock edges   F9',
                 bg=mint if locked else '#304057',fg=bg if locked else white)
    lock_label.config(text='Locked   ·   Hold Ctrl at either edge' if locked else 'Unlocked   ·   Move along either edge')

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
    window.title('MousePro update')
    window.transient(root)
    window.resizable(False,False)
    window.grab_set()
    label(window,'MousePro  ·  '+info[0],white,14,True).pack(padx=30,pady=(20,8))
    meter=ttk.Progressbar(window,length=320,maximum=100)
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

def quit_app():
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
    for key,(slider,reading,pinbtn) in quick_rows.items():
        value=levels.get((k,key))
        if value is not None:
            slider.config(state='normal')
            if not api.GetAsyncKeyState(1)&0x8000:
                slider.set(value)
        else:
            slider.config(state='disabled')
        reading.config(text='—' if value is None else f'{value}%')
        pinned=pins[k]==key
        pinbtn.config(text='Unpin' if pinned else 'Pin',bg=mint if pinned else '#394362',
                      fg=bg if pinned else white)

def quick_pin(k,key):
    choose(k,'auto' if pins[k]==key else key)
    refresh_quick()

def mixer(k,index=0):
    global popup,quick_kind,page
    dismiss()
    sides.hover(None,None)
    quick_kind=k
    popup=tk.Toplevel(root,bg=bg)
    popup.withdraw()
    popup.overrideredirect(True)
    popup.attributes('-topmost',True)
    popup.bind('<Escape>',lambda e:dismiss())
    header=tk.Frame(popup,bg=bg)
    header.pack(fill='x',padx=14,pady=10)
    label(header,'Audio outputs' if k=='audio' else 'Displays',white,14,True).pack(side='left')
    button(header,'×',dismiss).pack(side='right')
    items=list(devices[k])
    count=max(1,min(4,(api.GetSystemMetrics(1)-200)//140))
    page=max(0,min(index,(len(items)-1)//count))
    if not items:
        label(popup,'No devices connected',muted).pack(padx=30,pady=15)
    for n,key in enumerate(items[page*count:(page+1)*count],page*count+1):
        d=devices[k][key]
        if k=='audio' and (k,key) not in pending:
            try:
                levels[k,key]=win.volume(d)
            except Exception:
                levels[k,key]=None
        box=tk.Frame(popup,bg=card,padx=12,pady=8)
        box.pack(fill='x',padx=12,pady=3)
        accent='#93caff' if k=='audio' else '#ffd388'
        name=label(box,f"{n}   {d['name']}",white,10,True)
        name.config(wraplength=275,justify='left')
        name.grid(row=0,column=0,sticky='w')
        pinbtn=button(box,'Pin',lambda key=key:quick_pin(k,key))
        pinbtn.config(width=5)
        pinbtn.grid(row=0,column=1)
        note=('Primary  ·  ' if d['main'] else '')+('Playback' if k=='audio' else methods.get(key,'Checking…'))
        label(box,note,muted,9).grid(row=1,column=0,sticky='w')
        slider=tk.Scale(box,from_=0,to=100,orient='horizontal',showvalue=False,bg=accent,
                        troughcolor='#354159',activebackground=accent,highlightthickness=0,
                        sliderlength=15,width=12,bd=0,length=280)
        slider.grid(row=2,column=0,pady=5)
        reading=label(box,'',accent,11,True)
        reading.grid(row=2,column=1)
        def apply(e,key=key,reading=reading):
            setlevel(k,e.widget.get(),key)
            reading.config(text=str(levels.get((k,key),'—'))+'%')
        slider.bind('<ButtonRelease-1>',apply)
        slider.bind('<KeyRelease>',apply)
        quick_rows[key]=(slider,reading,pinbtn)
    footer=tk.Frame(popup,bg=bg)
    footer.pack(fill='x',padx=12,pady=10)
    button(footer,'Follow default',lambda: (choose(k,'auto'),refresh_quick())).pack(side='left')
    if page:
        button(footer,'‹',lambda:mixer(k,page-1)).pack(side='left',padx=4)
    if (page+1)*count<len(items):
        button(footer,'›',lambda:mixer(k,page+1)).pack(side='left')
    button(footer,'Settings',lambda:(dismiss(),show())).pack(side='right')
    refresh_quick()
    popup.update_idletasks()
    w,h=popup.winfo_reqwidth(),popup.winfo_reqheight()
    x=78 if k=='audio' else max(0,api.GetSystemMetrics(0)-w-78)
    popup.geometry(f'+{x}+{max(0,(api.GetSystemMetrics(1)-h)//2)}')
    popup.deiconify()
    popup.lift()

def icon_click(k,event):
    if event.y<=45 and edge_enabled(hold.get(),bool(api.GetAsyncKeyState(17)&0x8000)):
        if quick_kind==k:
            dismiss()
        else:
            mixer(k)

for kind,panel in sides.items.items():
    panel.label.bind('<Button-1>',lambda e,k=kind:icon_click(k,e))
    panel.label.bind('<Motion>',lambda e:e.widget.config(cursor='hand2' if e.y<=45 else ''))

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
        action,key,g,result=event
        if action=='write':
            busy.discard(key)
        if g!=generation:
            continue
        if action=='probe':
            configure(key,result)
            refresh_quick()
        elif result:
            pending.pop(('screen',key),None)
            configure(key,None)
            status.set('DDC failed. Select TV for software dimming.')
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
    try:
        screens=win.displays()
        sound=win.outputs()
        def signature(data):
            return {i:(d['main'],d.get('rect')) for i,d in data.items()}
        if signature(screens)!=signature(devices['screen']) or signature(sound)!=signature(devices['audio']):
            scan()
            status.set('Devices changed • TV dimming reset.')
        elif not active:
            key=current('audio')
            if key and ('audio',key) not in pending:
                val=win.volume(sound[key])
                if val!=levels.get(('audio',key)):
                    levels['audio',key]=val
                    render('audio')
    except Exception:
        status.set('Device check failed • use Refresh.')
    root.after(3500,monitor)

top=tk.Frame(root,bg=bg)
top.pack(fill='x',padx=22,pady=14)
label(top,'MousePro',white,20,True).pack(side='left')
label(top,'   '+updates.VERSION,mint,9,True).pack(side='left')
update_btn=button(top,'Check for updates',check_updates)
update_btn.config(width=17)
update_btn.pack(side='right')
button(top,'Refresh',scan).pack(side='right',padx=6)
style=ttk.Style(root)
style.theme_use('clam')
style.configure('TCombobox',padding=5,arrowsize=14,arrowcolor=white,background='#304057',bordercolor='#304057')
style.map('TCombobox',fieldbackground=[('readonly','#26364b')],foreground=[('readonly',white)],selectbackground=[('readonly','#26364b')],selectforeground=[('readonly',white)])

style.configure('TNotebook',background=bg,borderwidth=0,tabmargins=0)
style.configure('TNotebook.Tab',background=card,foreground=muted,padding=(24,10),font=('Segoe UI',10,'bold'))
style.map('TNotebook.Tab',background=[('selected','#393554')],foreground=[('selected','#e4d9ff')])
tabs=ttk.Notebook(root)
tabs.pack(fill='both',expand=True,padx=20)
devices_tab=tk.Frame(tabs,bg=bg)
controls_tab=tk.Frame(tabs,bg=bg)
tabs.add(devices_tab,text='  Devices  ')
tabs.add(controls_tab,text='  Controls & keys  ')
label(devices_tab,'Click the speaker or sun on the screen edge to adjust individual devices.',muted,9).pack(pady=(12,5))
for k,title,color in [('audio','♫    Volume    ·    Left edge','#91bcff'),('screen','☀    Brightness    ·    Right edge','#ffcf81')]:
    f=tk.Frame(devices_tab,bg=card,padx=16,pady=10)
    f.pack(fill='x',pady=5)
    f.columnconfigure(0,weight=1)
    f.columnconfigure(1,minsize=116)
    button(f,title,lambda k=k:mixer(k)).grid(row=0,column=0,sticky='w')
    amount=label(f,'—',color,15,True)
    amount.grid(row=0,column=1)
    combo=ttk.Combobox(f,width=42,state='readonly')
    combo.grid(row=1,column=0,pady=5,sticky='ew',padx=(0,10))
    combo.bind('<<ComboboxSelected>>',lambda e,k=k:select(k))
    lock=button(f,'Pin device',lambda k=k:pin(k))
    lock.config(width=10)
    lock.grid(row=1,column=1,sticky='ew')
    bar=tk.Scale(f,from_=0,to=100,orient='horizontal',showvalue=False,bg=card,
                 fg=color,troughcolor='#384961',activebackground=color,highlightthickness=0,
                 sliderlength=17,width=14,bd=0)
    bar.config(bg=color)
    bar.grid(row=2,column=0,columnspan=2,sticky='ew',pady=5)
    bar.bind('<ButtonRelease-1>',lambda e,k=k:setlevel(k,e.widget.get()))
    bar.bind('<KeyRelease>',lambda e,k=k:setlevel(k,e.widget.get()))
    detail=label(f,'',muted,9)
    detail.config(anchor="w",width=1)
    detail.grid(row=3,column=0,columnspan=2,sticky='ew')
    rows[k]=combo,bar,amount,lock,detail
    if k=='screen':
        label(f,'Brightness mode     •     TV uses a screen filter',muted,9).grid(row=4,column=0,sticky='w')
        method=ttk.Combobox(f,width=8,textvariable=mode,state='readonly',values=['Auto','DDC','TV'])
        method.grid(row=4,column=1,pady=3)
        method.bind('<<ComboboxSelected>>',change_mode)
tools=tk.Frame(controls_tab,bg=card,padx=16,pady=10)
tools.pack(fill='x',pady=(14,6))
tools.columnconfigure(0,weight=1)
lock_label=label(tools,'',white,10,True)
lock_label.grid(row=0,column=0,sticky='w')
pause=button(tools,'',toggle)
pause.config(width=17)
pause.grid(row=0,column=1,sticky='e')
sync_lock()
line=tk.Frame(tools,bg=card)
line.grid(row=1,column=0,sticky='w',pady=(6,0))
label(line,'Sensitivity   ',muted,9).pack(side='left')
sens=ttk.Combobox(line,width=3,values=[2,3,5,7,10],textvariable=speed,state='readonly')
sens.pack(side='left')
sens.bind('<<ComboboxSelected>>',lambda e:save())
label(line,'   pixels per 1%    ·    F10 opens settings',muted,9).pack(side='left')
button(tools,'Clear TV filters',scan).grid(row=1,column=1,sticky='e',pady=(6,0))
kb=tk.Frame(controls_tab,bg=card,padx=16,pady=14)
kb.pack(fill='x',pady=6)
kb.columnconfigure(0,weight=1)
label(kb,'Keyboard shortcuts',white,12,True).grid(row=0,column=0,sticky='w')
tk.Checkbutton(kb,text='Enable',variable=enabled,command=save_keys,fg=mint,bg=card,selectcolor=bg,activebackground=card,activeforeground=mint).grid(row=0,column=1,sticky='e')
label(kb,'Press the keys for volume. Hold Shift with them for brightness.',muted,9).grid(row=1,column=0,columnspan=2,sticky='w',pady=6)
keyboxes=[]
for i,title in enumerate(['Decrease   − 2%','Increase   + 2%']):
    label(kb,title,white).grid(row=i+2,column=0,sticky='w',pady=8)
    box=ttk.Combobox(kb,width=8,textvariable=bindings[i],values=choices,state='readonly')
    box.grid(row=i+2,column=1,sticky='e')
    box.bind('<<ComboboxSelected>>',save_keys)
    keyboxes.append(box)
label(kb,'Keys also reach the active app. F9 locks mouse edges only.',muted,9).grid(row=4,column=0,columnspan=2,sticky='w',pady=6)
tk.Label(root,textvariable=status,fg=muted,bg=bg,font=('Segoe UI',9),width=1).pack(fill='x',padx=22,pady=6)
bottom=tk.Frame(root,bg=bg)
bottom.pack(fill='x',padx=22,pady=(0,14))
button(bottom,'Exit',quit_app).pack(side='left')
button(bottom,'Hide to tray',root.withdraw).pack(side='right')
im=Image.new('RGBA',(64,64),bg)
draw=ImageDraw.Draw(im)
for x,y in [(12,28),(28,10),(44,20)]:
    draw.rounded_rectangle((x,y,x+8,52),4,fill=mint)
def menu_item(name,fn,default=False):
    return pystray.MenuItem(name,lambda icon,item:events.put(fn),default=default)
tray=pystray.Icon('MousePro2',im,'MousePro',pystray.Menu(
    menu_item('Open',show,True),menu_item('Lock / unlock edges (F9)',toggle),
    menu_item('Clear filters',scan),menu_item('Exit',quit_app)))
if __name__=='__main__':
    scan()
    if '--smoke' in sys.argv:
        def fail(*args):
            sys.excepthook(*args)
            os._exit(1)
        root.report_callback_exception=fail
        sides.show('audio',65)
        sides.show('screen',75)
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
        tick()
        flush()
        root.after(3500,monitor)
        root.mainloop()

import ctypes as c, os, json, queue, time, threading, sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import win32api as api, win32gui as gui, win32con as wc
import pystray, updates, webbrowser
from engine import edge_enabled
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
bg='#101621'
card='#1b2535'
mint='#66ebc8'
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

def save():
    try:
        path.parent.mkdir(exist_ok=True)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(pins,modes=modes,hold=hold.get(),speed=speed.get())))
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

def setlevel(k,v):
    key=current(k)
    if not key or levels.get((k,key)) is None:
        return
    v=max(5 if k=='screen' else 0,min(100,int(float(v))))
    levels[k,key]=v
    pending[k,key]=v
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
            sides.show(k,v)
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

def finish_check(tag):
    update_btn.config(state='normal',text='Check for updates')
    if tag is False:
        if messagebox.askyesno('MousePro','Could not check for updates. Open GitHub Releases?',parent=root):
            webbrowser.open(updates.RELEASES)
    elif tag is None:
        messagebox.showinfo('MousePro','No newer Windows installer found.',parent=root)
    elif messagebox.askyesno('MousePro',f'{tag} is available. Download the installer?\n\nExit MousePro before running setup.',parent=root):
        webbrowser.open(updates.RELEASES+'/download/'+tag+'/MousePro_Setup.exe')

def show():
    root.deiconify()
    root.lift()

def quit_app():
    tray.stop()
    root.destroy()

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
    allowed=edge_enabled(hold.get(),bool(api.GetAsyncKeyState(17)&0x8000))
    k=edge(rect,x,y,4) if rect and allowed else None
    if not k and sides.focus and rect and allowed:
        panel=sides.items[sides.focus]
        if panel.y<=y<panel.y+panel.h and 0<=x<rect[2]:
            if (sides.focus=='audio' and x<panel.shown_x+panel.w) or (sides.focus=='screen' and x>=panel.shown_x):
                k=sides.focus
    key=current(k) if k else None
    value=levels.get((k,key))
    sides.hover(k,value)
    if value is None:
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

for k,title,color in [('audio','01    VOLUME     /     LEFT EDGE','#91bcff'),('screen','02    BRIGHTNESS     /     RIGHT EDGE',mint)]:
    f=tk.Frame(root,bg=card,padx=16,pady=10)
    f.pack(fill='x',padx=22,pady=5)
    f.columnconfigure(0,weight=1)
    f.columnconfigure(1,minsize=116)
    label(f,title,color,10,True).grid(row=0,column=0,sticky='w')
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
tools=tk.Frame(root,bg=card,padx=16,pady=10)
tools.pack(fill='x',padx=22,pady=5)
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
        root.after(400,root.destroy)
        root.mainloop()
    else:
        tray.run_detached()
        root.protocol('WM_DELETE_WINDOW',root.withdraw)
        tick()
        flush()
        root.after(3500,monitor)
        root.mainloop()

import re
import json
from urllib.request import Request, urlopen

VERSION = 'v2.0.0-beta.7'
RELEASES = 'https://github.com/Mayura211/mousepro/releases'

def rank(tag):
    match = re.fullmatch(r'v(\d+)\.(\d+)\.(\d+)(?:-beta\.(\d+))?', tag)
    if not match:
        return ()
    a,b,c,beta = match.groups()
    return int(a),int(b),int(c),beta is None,int(beta or 0)

def newest(items):
    if not isinstance(items, list):
        raise ValueError('Invalid response')
    tags = [item['tag_name'] for item in items if not item.get('draft')
            and rank(item.get('tag_name','')) > rank(VERSION)
            and any(a.get('name')=='MousePro_Setup.exe' for a in item.get('assets',[]))]
    return max(tags,key=rank,default=None)

def check():
    req=Request('https://api.github.com/repos/Mayura211/mousepro/releases',
                headers={'User-Agent':'MousePro/'+VERSION})
    with urlopen(req,timeout=10) as response:
        items=json.load(response)
        tag=newest(items)
        if not tag: return None
        return metadata(items,tag)

import hashlib
from pathlib import Path
import tempfile
import subprocess
import os

NAME='MousePro_Setup.exe'
LIMIT=200*1024*1024

def metadata(items,tag):
    asset=next(a for item in items if item['tag_name']==tag
               for a in item['assets'] if a['name']==NAME)
    digest=asset.get('digest') or ''
    size=asset['size']
    if not 0<size<=LIMIT or not re.fullmatch('sha256:[a-fA-F0-9]{64}',digest):
        raise ValueError('Missing installer verification data')
    return tag,size,digest[7:].lower()

def verify(path,info):
    if path.stat().st_size!=info[1]:
        raise ValueError('Incomplete update')
    with path.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=info[2]:
        raise ValueError('Installer checksum mismatch')

def download(info,folder,progress,cancel):
    tag,size,_=info
    if rank(tag)<=rank(VERSION) or not 0<size<=LIMIT:
        raise ValueError('Invalid update')
    folder.mkdir(parents=True,exist_ok=True)
    directory=Path(tempfile.mkdtemp(prefix='update-',dir=folder))
    dest=directory/NAME
    try:
        req=Request(f'{RELEASES}/download/{tag}/{NAME}',headers={'User-Agent':'MousePro/'+VERSION})
        with urlopen(req,timeout=30) as response, dest.open('xb') as f:
            total=0
            while True:
                if cancel.is_set():
                    raise InterruptedError()
                chunk=response.read(256*1024)
                if not chunk:
                    break
                total+=len(chunk)
                if total>size:
                    raise ValueError('Unexpected download size')
                f.write(chunk)
                progress(total*100//size)
        verify(dest,info)
        return dest
    except Exception:
        dest.unlink(missing_ok=True)
        directory.rmdir()
        raise

def install(dest,info):
    verify(dest,info)
    env=os.environ.copy()
    env['PYINSTALLER_RESET_ENVIRONMENT']='1'
    subprocess.Popen([str(dest),'/SILENT','/NORESTART','/MOUSEPROUPDATE=1'],
                     cwd=dest.parent,env=env,close_fds=True)

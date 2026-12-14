import re
import json
from urllib.request import Request, urlopen

VERSION = 'v2.0.0-beta.4'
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
        return newest(json.load(response))

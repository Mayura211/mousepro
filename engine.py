def target(devices, pin):
    if pin == 'auto':
        return next((key for key, d in devices.items() if d['main']), None)
    return pin if pin in devices else None

def edge(rect, x, y, width):
    l,t,r,b = rect
    if l <= x < r and t+12 <= y < b-12:
        if x < l+width:
            return 'audio'
        if x >= r-width:
            return 'screen'

def adjust(start, dy, sensitivity, channel):
    return max(5 if channel=='screen' else 0, min(100, round(start+dy/sensitivity)))

def opacity(level):
    return min(.85, max(0, (100-level)/100))

def backend(choice, hardware):
    return 'TV' if choice=='TV' or (choice=='Auto' and hardware is None) else 'DDC'

def edge_enabled(locked, ctrl):
    return not locked or ctrl

def shortcut(code, pair, shifted):
    if code not in pair:
        return None
    return ('screen' if shifted else 'audio', -2 if code==pair[0] else 2)

"""Render draw.io stencils (decoded XML) and the pid2misc column to SVG, following mxStencil's drawing model."""
import math, os, re
import xml.etree.ElementTree as ET

ST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'st')
if not os.path.isdir(ST_DIR):   # unpack the draw.io P&ID stencils shipped with the repository
    import tarfile
    with tarfile.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pid_stencils.tgz')) as _t:
        _t.extractall(os.path.dirname(os.path.abspath(__file__)))
_cache = {}


def norm(name):
    return name.lower().replace(' ', '_')


def lib(file):
    if file not in _cache:
        root = ET.parse(os.path.join(ST_DIR, 'pid_' + file + '.xml')).getroot()
        _cache[file] = {norm(s.get('name')): s for s in root.iter('shape')}
    return _cache[file]


def stencil(style_shape):
    """'mxgraph.pid.vessels.tank_(covered)' -> shape element"""
    parts = style_shape.split('.')
    file = parts[2]; name = '.'.join(parts[3:])
    return lib(file)[name]


def f(v):
    return f'{v:.2f}'


def render_stencil(sh, x, y, w, h, sw=1.0, stroke='#000000', fill='#ffffff', flipH=False):
    """Return SVG elements for stencil sh placed at (x,y,w,h). aspect variable: sx=w/W, sy=h/H."""
    W = float(sh.get('w')); H = float(sh.get('h'))
    sx = w / W; sy = h / H
    if sh.get('aspect') == 'fixed':
        s = min(sx, sy); dx = (w - W * s) / 2; dy = (h - H * s) / 2; sx = sy = s
    else:
        dx = dy = 0

    def X(v):
        v = float(v)
        if flipH: v = W - v
        return x + dx + v * sx

    def Y(v): return y + dy + float(v) * sy
    out = []
    state = {'stroke': stroke, 'fill': fill, 'sw': sw, 'dash': False}
    stack = []
    cur = None  # current geometry (svg element without paint)

    def paint(kind):
        if cur is None: return
        st = state
        fl = st['fill'] if kind in ('fill', 'fillstroke') else 'none'
        sk = st['stroke'] if kind in ('stroke', 'fillstroke') else 'none'
        dash = ' stroke-dasharray="3,3"' if st['dash'] else ''
        out.append(cur.replace('/>', f' fill="{fl}" stroke="{sk}" stroke-width="{f(st["sw"])}"{dash} stroke-linejoin="round"/>'))

    def walk(node):
        nonlocal cur
        for el in node:
            t = el.tag
            if t == 'path':
                d = []
                for op in el:
                    a = {'x': '0', 'y': '0'}; a.update(op.attrib)
                    if op.tag == 'move': d.append(f'M{f(X(a["x"]))},{f(Y(a["y"]))}')
                    elif op.tag == 'line': d.append(f'L{f(X(a["x"]))},{f(Y(a["y"]))}')
                    elif op.tag == 'quad': d.append(f'Q{f(X(a["x1"]))},{f(Y(a["y1"]))} {f(X(a["x2"]))},{f(Y(a["y2"]))}')
                    elif op.tag == 'curve': d.append(f'C{f(X(a["x1"]))},{f(Y(a["y1"]))} {f(X(a["x2"]))},{f(Y(a["y2"]))} {f(X(a["x3"]))},{f(Y(a["y3"]))}')
                    elif op.tag == 'arc':
                        sweep = int(float(a['sweep-flag']))
                        if flipH: sweep = 1 - sweep
                        d.append(f'A{f(float(a["rx"]) * sx)},{f(float(a["ry"]) * sy)} {a["x-axis-rotation"]} {int(float(a["large-arc-flag"]))} {sweep} {f(X(a["x"]))},{f(Y(a["y"]))}')
                    elif op.tag == 'close': d.append('Z')
                cur = f'<path d="{" ".join(d)}"/>'
            elif t == 'rect':
                a = dict(x='0', y='0', w='0', h='0'); a.update(el.attrib); x0 = X(a['x']); x1 = X(float(a['x']) + float(a['w']))
                cur = f'<rect x="{f(min(x0, x1))}" y="{f(Y(a["y"]))}" width="{f(abs(x1 - x0))}" height="{f(float(a["h"]) * sy)}"/>'
            elif t == 'roundrect':
                a = dict(x='0', y='0', w='0', h='0'); a.update(el.attrib); x0 = X(a['x']); x1 = X(float(a['x']) + float(a['w']))
                r = float(a.get('arcsize', 10)) / 100 * min(float(a['w']) * sx, float(a['h']) * sy) / 2
                cur = f'<rect x="{f(min(x0, x1))}" y="{f(Y(a["y"]))}" width="{f(abs(x1 - x0))}" height="{f(float(a["h"]) * sy)}" rx="{f(r)}"/>'
            elif t == 'ellipse':
                a = dict(x='0', y='0', w='0', h='0'); a.update(el.attrib); x0 = X(a['x']); x1 = X(float(a['x']) + float(a['w']))
                rx = abs(x1 - x0) / 2; ry = float(a['h']) * sy / 2
                cur = f'<ellipse cx="{f((x0 + x1) / 2)}" cy="{f(Y(a["y"]) + ry)}" rx="{f(rx)}" ry="{f(ry)}"/>'
            elif t in ('fill', 'stroke', 'fillstroke'):
                paint(t)
            elif t == 'fillcolor':
                c = el.get('color'); state['fill'] = stroke if c == 'stroke' else ('none' if c == 'none' else c)
            elif t == 'strokecolor':
                c = el.get('color'); state['stroke'] = c
            elif t == 'strokewidth':
                v = el.get('width'); state['sw'] = sw * float(v) if v not in (None, 'inherit') else sw
            elif t == 'dashed':
                state['dash'] = el.get('dashed') == '1'
            elif t == 'save':
                stack.append(dict(state))
            elif t == 'restore':
                if stack: state.update(stack.pop())
    bg = sh.find('background'); fg = sh.find('foreground')
    if bg is not None: walk(bg)
    if fg is not None: walk(fg)
    return out


def render_column(x, y, w, h, ctype='common', sw=1.0, maxrows=1e9):
    o = []
    h = max(h, 30)
    d = (f'M{f(x)},{f(y + 15)} A{f(w / 2)},15 0 0 1 {f(x + w)},{f(y + 15)} L{f(x + w)},{f(y + h - 15)} '
         f'A{f(w / 2)},15 0 0 1 {f(x)},{f(y + h - 15)} Z')
    o.append(f'<path d="{d}" fill="#ffffff" stroke="#000000" stroke-width="{f(sw)}"/>')
    if ctype == 'tray':
        step = w * 0.2; rng = h - 50; off = (rng % step) * 0.5 + 25
        dd = []; i = 0.0; n = 0
        while i <= rng and n < maxrows:
            dd.append(f'M{f(x)},{f(y + i + off)} L{f(x + w)},{f(y + i + off)}'); i += step; n += 1
        o.append(f'<path d="{" ".join(dd)}" fill="none" stroke="#000000" stroke-width="{f(sw)}" stroke-dasharray="3,3"/>')
    return o


if __name__ == '__main__':
    import sys
    names = sys.argv[1:]
    cols = 6; cw = 170; chh = 190
    rows = (len(names) + cols - 1) // cols
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{cols * cw}" height="{rows * chh}" font-family="Arial" font-size="9">',
         f'<rect width="100%" height="100%" fill="white"/>']
    for k, n in enumerate(names):
        cx = (k % cols) * cw; cy = (k // cols) * chh
        sh = stencil(n); W = float(sh.get('w')); H = float(sh.get('h'))
        s = min(120 / W, 140 / H)
        o += render_stencil(sh, cx + 20, cy + 10, W * s, H * s)
        o.append(f'<text x="{cx + 5}" y="{cy + chh - 15}">{n.split(".", 2)[2][:34]}</text>')
    o.append('</svg>')
    open('sheet.svg', 'w').write('\n'.join(o))

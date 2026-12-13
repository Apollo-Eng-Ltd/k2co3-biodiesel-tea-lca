"""Decode draw.io's packed stencils (js/stencils.min.js) into stencil XML files.
Port of decode() in stencils.min.js. Usage: python3 decode_stencils.py <stencils.min.js> <outdir> [prefix]"""
import re, sys, os, base64, zlib, struct
from xml.sax.saxutils import quoteattr

DRAW = {'move', 'line', 'quad', 'curve', 'arc', 'rect', 'roundrect', 'ellipse', 'text', 'image', 'include-shape'}
XS = {'x', 'x1', 'x2', 'x3'}
YS = {'y', 'y1', 'y2', 'y3'}


class Node:
    def __init__(self, name, parent):
        self.name = name; self.parent = parent; self.children = []; self.attrs = {}


def decode(t):
    d = zlib.decompress(base64.b64decode(t), -15)
    lens = struct.unpack('>5I', d[:20])
    s = []; o = 20
    for n in lens:
        s.append(d[o:o + n]); o += n
    ops = s[0]; strs = s[4].decode('utf8').split('\0')
    p = [0, 0, 0, 0]; si = 0; names = []; attr_names = []
    root = Node(None, None); parent = root
    px = py = 0; pn = {}

    def read(k):
        nonlocal p
        b = s[k]; n = 0; m = 1
        while True:
            c = b[p[k]]; p[k] += 1
            n += (c & 127) * m; m *= 128
            if not (c & 128): break
        return -(n + 1) // 2 if n % 2 == 1 else n // 2

    def fmt(n):
        v = n / 1000
        return ('%d' % v) if v == int(v) else repr(v)

    i = 0
    while i < len(ops):
        op = ops[i]; i += 1
        if op == 255:
            parent = parent.parent
            continue
        if (op >> 1) == len(names):
            names.append(strs[si]); si += 1
        name = names[op >> 1]
        node = Node(name, parent); parent.children.append(node)
        count = ops[i]; i += 1
        coords = name in DRAW
        if name == 'shape':
            px = py = 0; pn = {}
        for _ in range(count):
            aid = ops[i]; i += 1
            if aid == len(attr_names):
                attr_names.append(strs[si]); si += 1
            attr = attr_names[aid]
            kind = ops[i]; i += 1
            if kind == 0:
                node.attrs[attr] = strs[si]; si += 1
            elif coords and attr in XS:
                px += read(1); node.attrs[attr] = fmt(px)
            elif coords and attr in YS:
                py += read(2); node.attrs[attr] = fmt(py)
            else:
                key = name + ' ' + attr
                pn[key] = pn.get(key, 0) + read(3)
                node.attrs[attr] = fmt(pn[key])
        if not (op & 1):
            parent = node
    return root.children[0]


def to_xml(n, ind=0):
    a = ''.join(f' {k}={quoteattr(v)}' for k, v in n.attrs.items())
    if not n.children:
        return ' ' * ind + f'<{n.name}{a}/>\n'
    return ' ' * ind + f'<{n.name}{a}>\n' + ''.join(to_xml(c, ind + 1) for c in n.children) + ' ' * ind + f'</{n.name}>\n'


if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    pre = sys.argv[3] if len(sys.argv) > 3 else 'pid/'
    os.makedirs(out, exist_ok=True)
    txt = open(src).read()
    for k, v in re.findall(r"f\['([^']+)'\] = '([^']*)'", txt):
        if k.startswith(pre):
            open(os.path.join(out, k.replace('/', '_')), 'w').write(to_xml(decode(v)))
            print(k)

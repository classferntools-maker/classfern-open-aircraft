#!/usr/bin/env python3
"""Small AC3D (.ac) reader for the Classfern open aircraft converter. Written for Classfern (our own code, GPL v2 or later
when shipped in the open-aircraft repo). Reads objects, their names, textures, materials, vertices and triangles
(polygons are fan-triangulated), with each object's loc/rot applied down the tree (world coordinates, AC axes:
x = aft, y = up, z = left for FlightGear models)."""
import re, shlex
import numpy as np

class Obj:
    def __init__(s):
        s.name = ''; s.kind = ''; s.texture = None; s.texrep = (1.0, 1.0); s.texoff = (0.0, 0.0); s.rot = np.eye(3); s.loc = np.zeros(3)
        s.verts = np.zeros((0, 3)); s.tris = []; s.kids = []; s.parent = None; s.crease = None; s.path = ''

def parse(path):
    lines = open(path, encoding='latin-1').read().split('\n'); i = 0
    mats = []
    def nxt():
        nonlocal i
        while i < len(lines):
            l = lines[i].strip(); i += 1
            if l: return l
        return None
    head = nxt(); assert head.startswith('AC3D'), head
    def read_obj(kind):
        o = Obj(); o.kind = kind
        while True:
            l = nxt(); tok = l.split(None, 1); k = tok[0]
            if k == 'name': o.name = shlex.split(tok[1])[0] if len(tok) > 1 else ''
            elif k == 'data':
                n = int(tok[1]); s = ''
                while len(s) < n:
                    s += lines[i] + '\n'; i_inc()
            elif k == 'shader': pass
            elif k == 'texture': o.texture = shlex.split(tok[1])[0]
            elif k == 'texrep': a = tok[1].split(); o.texrep = (float(a[0]), float(a[1]))
            elif k == 'texoff': a = tok[1].split(); o.texoff = (float(a[0]), float(a[1]))
            elif k == 'rot': o.rot = np.array([float(x) for x in tok[1].split()]).reshape(3, 3)
            elif k == 'loc': o.loc = np.array([float(x) for x in tok[1].split()])
            elif k == 'crease': o.crease = float(tok[1])
            elif k in ('url', 'hidden', 'locked', 'folded', 'subdiv'): pass
            elif k == 'numvert':
                n = int(tok[1]); v = np.zeros((n, 3))
                for j in range(n): v[j] = [float(x) for x in nxt().split()[:3]]
                o.verts = v
            elif k == 'numsurf':
                n = int(tok[1])
                for j in range(n):
                    sf = nxt().split(); flags = int(sf[1], 0)
                    l2 = nxt().split(); mat = int(l2[1]) if l2[0] == 'mat' else 0
                    if l2[0] != 'mat': refs = int(l2[1])
                    else: refs = int(nxt().split()[1])
                    rr = []
                    for r in range(refs):
                        a = nxt().split(); rr.append((int(a[0]), float(a[1]), float(a[2])))
                    if (flags & 0xF) == 0 and refs >= 3:
                        for t in range(1, refs - 1): o.tris.append((mat, flags, rr[0], rr[t], rr[t + 1]))
            elif k == 'kids':
                for j in range(int(tok[1])):
                    l3 = nxt(); assert l3.startswith('OBJECT'), l3
                    c = read_obj(l3.split()[1]); c.parent = o; o.kids.append(c)
                return o
            else: raise ValueError('unknown line %r at %d' % (l, i))
    def i_inc():
        nonlocal i
        i += 1
    while True:
        l = nxt()
        if l is None: break
        if l.startswith('MATERIAL'):
            name = shlex.split(l)[1]; a = l.split()
            def grab(key, n):
                j = a.index(key); return [float(x) for x in a[j + 1:j + 1 + n]]
            mats.append({'name': name, 'rgb': grab('rgb', 3), 'amb': grab('amb', 3), 'emis': grab('emis', 3), 'spec': grab('spec', 3), 'shi': grab('shi', 1)[0], 'trans': grab('trans', 1)[0]})
        elif l.startswith('OBJECT'):
            root = read_obj(l.split()[1])
    # world transforms: AC applies rot then loc, children are in the parent's frame
    def walk(o, R, T, path):
        R2 = R @ o.rot.T if False else R @ o.rot
        T2 = T + R @ o.loc
        o.R = R2; o.T = T2; o.path = path + '/' + o.name
        o.wverts = (o.verts @ R2.T) + T2 if len(o.verts) else o.verts
        for c in o.kids: walk(c, R2, T2, o.path)
    walk(root, np.eye(3), np.zeros(3), '')
    return mats, root

def all_objs(o):
    yield o
    for c in o.kids: yield from all_objs(c)

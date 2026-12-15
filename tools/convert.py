#!/usr/bin/env python3
"""Classfern open-aircraft converter: FlightGear aircraft (AC3D meshes + model XML) -> one glTF for the Classfern flight simulator.

Our own script (Classfern Ltd), shipped in the public open-aircraft repo under the GPL v2 or later together with the aircraft it converts.
What it does, for one aircraft spec (see specs.py):
  1. reads the .ac files named in the spec, with the FlightGear <offsets> of each,
  2. decides which objects are shown, by evaluating the model XML's <select> conditions with a fixed set of property values
     (normal aircraft: no damage, no ground equipment, no skis/floats, doors shut), then drops interior-only and invisible
     "hot spot" objects by name (the simulator's cockpit view shows our own instruments, not a 3D cabin),
  3. reads the control-surface, propeller and wheel animations from the XML (axis, centre, deflection table),
  4. writes a glTF 2.0 file: axes x = left, y = up, z = forward, metres; origin = the ground point under the main wheels with the
     aircraft standing level (pitch 0). Each moving part is its own node, placed at its hinge with the hinge (or spin) axis as the
     node's local X axis, so the simulator only ever turns a node about its own X axis,
  5. writes <name>.parts.json: the moving parts (node, channel, deflection table) and the ground attitude. This file is DATA taken
     from the GPL aircraft and is shipped (GPL) next to the model; the simulator reads it at run time.
Run: python3 -I convert.py <spec name> <out folder>    (then compress.sh makes the GLB)"""
import json, math, os, re, struct, sys
import xml.etree.ElementTree as ET
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ac3d, specs

# ---------------- FlightGear <select> conditions ----------------
class Cond:
    def __init__(s, props, params): s.props = props; s.params = params
    def prop(s, e):
        a = e.get('alias')
        if a:   # alias="/params/engine/rpm" -> the <params> block of the same file gives the real property path
            k = a.strip('/').split('/')[1:]; node = s.params
            for x in k:
                node = node.find(x) if node is not None else None
            path = (node.findtext('property') if node is not None and node.find('property') is not None else (node.text if node is not None else '')) or ''
        else:
            path = (e.text or '').strip()
        return s.props.get(path.strip().lstrip('/'), 0)
    def val(s, e):
        if e.tag == 'property': return s.prop(e)
        if e.tag == 'value':
            t = (e.text or '').strip()
            try: return float(t)
            except ValueError: return 1 if t.lower() == 'true' else 0 if t.lower() == 'false' else t
        return s.ev(e)
    def ev(s, e):
        t = e.tag; k = [c for c in e if isinstance(c.tag, str)]
        if t in ('condition', 'and'): return all(s.ev(c) for c in k)
        if t == 'or': return any(s.ev(c) for c in k)
        if t == 'not': return not s.ev(k[0])
        if t == 'property': v = s.prop(e); return bool(v) and v != '0'
        if t in ('equals', 'not-equals', 'less-than', 'greater-than', 'less-than-equals', 'greater-than-equals'):
            a, b = s.val(k[0]), s.val(k[1]) if len(k) > 1 else 0
            try: a, b = float(a), float(b)
            except (TypeError, ValueError): a, b = str(a), str(b)
            return {'equals': a == b, 'not-equals': a != b, 'less-than': a < b, 'greater-than': a > b, 'less-than-equals': a <= b, 'greater-than-equals': a >= b}[t]
        if t == 'value': return bool(s.val(e))
        raise ValueError('condition tag ' + t)

def xml_info(path, props):
    t = ET.parse(path).getroot(); params = t.find('params'); C = Cond(props, params if params is not None else ET.Element('params'))
    hidden, shown, anims = set(), set(), []
    for a in t.iter('animation'):
        ty = (a.findtext('type') or '').strip(); names = [o.text.strip() for o in a.findall('object-name') if o.text]
        if ty == 'select':
            c = a.find('condition'); vis = C.ev(c) if c is not None else True
            for n in names: (shown if vis else hidden).add(n)
        elif ty in ('rotate', 'spin', 'translate'):
            anims.append((ty, names, a))
    off = t.find('offsets'); offs = {c.tag: float(c.text) for c in off} if off is not None else {}
    return hidden - shown, shown, anims, offs

def num(t):
    m = re.match(r'\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)', t or '0'); return float(m.group(1)) if m else 0.0

def vec(e, keys):
    return np.array([num(e.findtext(k)) for k in keys]) if e is not None else None

def anim_of(ty, a):
    """axis direction, centre (FlightGear model axes: x aft, y right, z up), and a deflection table [(input, value)] or factor."""
    ax = a.find('axis'); ce = a.find('center')
    if ax is None: return None
    if ax is not None and ax.find('x1-m') is not None:
        p1 = vec(ax, ['x1-m', 'y1-m', 'z1-m']); p2 = vec(ax, ['x2-m', 'y2-m', 'z2-m']); d = p2 - p1; c = (p1 + p2) / 2
    else:
        d = vec(ax, ['x', 'y', 'z']); c = vec(ce, ['x-m', 'y-m', 'z-m']) if ce is not None else np.zeros(3)
    d = d / np.linalg.norm(d)
    tab = [(num(e.findtext('ind')), num(e.findtext('dep'))) for e in a.findall('interpolation/entry')]
    fac = num(a.findtext('factor') or '1'); off = num(a.findtext('offset-deg') or a.findtext('offset-m') or '0')
    return d, c, tab, fac, off, (a.findtext('property') or '').strip()

FG2AC = lambda p: np.array([p[0], p[2], -p[1]])          # FlightGear model axes (x aft, y right, z up) -> AC file axes (x aft, y up, z left)
AC2GL = lambda p: np.array([p[2], p[1], -p[0]])          # AC axes -> glTF axes here (x left, y up, z forward)

def rot_x_to(d):
    """Rotation matrix whose first column is the unit vector d (so local X = d)."""
    d = d / np.linalg.norm(d); h = np.array([0, 1, 0]) if abs(d[1]) < 0.9 else np.array([0, 0, 1])
    y = np.cross(h, d); y /= np.linalg.norm(y); z = np.cross(d, y); return np.stack([d, y, z], 1)

def quat(R):
    t = np.trace(R)
    if t > 0: s = math.sqrt(t + 1) * 2; return [(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, s / 4]
    i = int(np.argmax([R[0, 0], R[1, 1], R[2, 2]])); j, k = (i + 1) % 3, (i + 2) % 3
    s = math.sqrt(1 + R[i, i] - R[j, j] - R[k, k]) * 2; q = [0, 0, 0, 0]
    q[i] = s / 4; q[j] = (R[j, i] + R[i, j]) / s; q[k] = (R[k, i] + R[i, k]) / s; q[3] = (R[k, j] - R[j, k]) / s; return q

def build(name, outdir):
    S = specs.SPECS[name]; src = S['src']; os.makedirs(outdir, exist_ok=True)
    objs, hidden, shown, anims, mats_all = [], set(), set(), [], []
    for part in S['parts']:
        mats, root = ac3d.parse(os.path.join(src, part['ac'])); base = len(mats_all); mats_all += mats
        h, sh, an, offs = xml_info(os.path.join(src, part['xml']), S['props'])
        hidden |= h; shown |= sh; anims += an
        offs.update(part.get('offsets', {}))
        th = -math.radians(offs.get('pitch-deg', 0))     # FlightGear pitch-deg + = nose up; in AC axes a nose-up turn is negative about z
        Rp = np.array([[math.cos(th), -math.sin(th), 0], [math.sin(th), math.cos(th), 0], [0, 0, 1]])
        T = FG2AC(np.array([offs.get('x-m', 0), offs.get('y-m', 0), offs.get('z-m', 0)]))
        bake = S.get('bake_move', {})   # a fixed shift (FlightGear axes, metres) for some objects, e.g. the nose leg as it is compressed on the ground
        for o in ac3d.all_objs(root):
            if o.tris:
                d_fg = np.array(bake['m']) if o.name in bake.get('objects', []) else np.zeros(3)
                o.mbase = base; o.Rp = Rp; o.Tp = T + Rp @ FG2AC(d_fg); o.P = (o.wverts @ Rp.T) + o.Tp; objs.append(o)
    drop = re.compile(S['drop'], re.I); keep_always = set(S.get('force_show', [])); force_hide = set(S.get('force_hide', []))
    kept, why = [], {}
    for o in objs:
        n = o.name
        if n in force_hide: why[n] = 'spec'; continue
        if n not in keep_always:
            if n in hidden: why[n] = 'select'; continue
            if drop.search(n): why[n] = 'name'; continue
        kept.append(o)
    # moving parts: first matching animation wins for each object
    chan = S['channels']; motion = {}
    for ty, names, a in anims:
        r = anim_of(ty, a)
        if r is None: continue
        d, c, tab, fac, off, prop = r
        ch = None
        for rx, cname in chan:
            if re.search(rx, prop + ' ' + ty + ' ' + ' '.join(names), re.I): ch = cname; break
        if not ch: continue
        for n in names:
            if n in motion: continue
            motion[n] = {'type': ty, 'axis': d, 'center': c, 'table': tab, 'factor': fac, 'offset': off, 'channel': ch}
    # placement: everything to glTF axes, then the ground point under the main wheels to the origin
    for o in kept: o.G = np.array([AC2GL(p) for p in o.P])
    mw = [o for o in kept if o.name in S['main_wheels']]; assert len(mw) == 2, [o.name for o in mw]
    allmw = np.concatenate([o.G for o in mw]); origin = np.array([0.0, allmw[:, 1].min(), allmw[:, 2].mean()])
    third = [o for o in kept if o.name in S['third_wheel']]; assert third, S['third_wheel']
    tp = np.concatenate([o.G for o in third]); low = tp[np.argmin(tp[:, 1])] - origin
    ground_pitch = math.degrees(math.atan(-low[1] / low[2]))   # nose-up angle at which the third wheel touches the ground too
    for o in kept: o.G = o.G - origin
    # nodes and meshes
    nodes_out, prims_by_node, motion_out = [], {}, []
    def node_for(o):
        m = motion.get(o.name)
        if not m: return None
        key = o.name
        if key not in prims_by_node:
            # the pivot and axis in FlightGear axes -> AC -> (offset) -> glTF, then origin shift
            c_ac = o.Rp @ FG2AC(m['center']) + o.Tp; d_ac = o.Rp @ FG2AC(m['axis'])
            c_gl = AC2GL(c_ac) - origin; d_gl = AC2GL(d_ac)
            R = rot_x_to(d_gl)
            prims_by_node[key] = {'name': key, 'R': R, 'c': c_gl, 'groups': {}, 'motion': m}
        return prims_by_node[key]
    static = {'name': S['root_name'], 'R': np.eye(3), 'c': np.zeros(3), 'groups': {}, 'motion': None}
    for o in kept:
        tgt = node_for(o) or static
        tex = o.texture
        for (mi, flags, a, b, c) in o.tris:
            mat = mats_all[o.mbase + mi] if o.mbase + mi < len(mats_all) else mats_all[o.mbase]
            two = bool(flags & 0x20); smooth = bool(flags & 0x10)
            key = (tex, o.mbase + mi, two)
            tgt['groups'].setdefault(key, {'obj': [], 'tex': tex, 'mat': mat, 'two': two}).setdefault('obj', []).append((o, smooth, a, b, c))
    # geometry with normals (crease angle per object)
    def prim_arrays(items, R, c):
        P, N, U, I = [], [], [], []; cache = {}
        byobj = {}
        for (o, sm, a, b, cc) in items: byobj.setdefault(id(o), (o, []))[1].append((sm, a, b, cc))
        for o, faces in byobj.values():
            G = o.G; fn = []; inc = {}
            for fi, (sm, a, b, cc) in enumerate(faces):
                p0, p1, p2 = G[a[0]], G[b[0]], G[cc[0]]
                # AC winding is counter-clockwise in AC axes; our axis swap (z, y, -x) keeps handedness (det +1), so the winding stays
                n = np.cross(p1 - p0, p2 - p0); l = np.linalg.norm(n); n = n / l if l > 1e-12 else np.array([0, 1, 0.0]); fn.append(n)
                for r in (a, b, cc): inc.setdefault(r[0], []).append(fi)
            cr = math.cos(math.radians(o.crease if o.crease is not None else 61))
            for fi, (sm, a, b, cc) in enumerate(faces):
                for r in (a, b, cc):
                    if sm:
                        acc = np.zeros(3)
                        for fj in inc[r[0]]:
                            if np.dot(fn[fj], fn[fi]) >= cr: acc += fn[fj]
                        n = acc / (np.linalg.norm(acc) or 1)
                    else: n = fn[fi]
                    u = r[1] * o.texrep[0] + o.texoff[0]; v = 1 - (r[2] * o.texrep[1] + o.texoff[1])
                    pl = R.T @ (G[r[0]] - c); nl = R.T @ n
                    k = (round(pl[0], 5), round(pl[1], 5), round(pl[2], 5), round(nl[0], 3), round(nl[1], 3), round(nl[2], 3), round(u, 5), round(v, 5))
                    idx = cache.get(k)
                    if idx is None: idx = len(P); cache[k] = idx; P.append(pl); N.append(nl); U.append((u, v))
                    I.append(idx)
        return np.array(P, 'f4'), np.array(N, 'f4'), np.array(U, 'f4'), np.array(I, 'u4')
    gl = {'asset': {'version': '2.0', 'generator': 'Classfern open-aircraft converter (convert.py)', 'copyright': S['copyright']},
          'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [], 'meshes': [], 'materials': [], 'textures': [], 'images': [], 'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}],
          'accessors': [], 'bufferViews': [], 'buffers': []}
    blob = bytearray(); mat_idx = {}; img_idx = {}
    def add_view(arr, target):
        while len(blob) % 4: blob.append(0)
        off = len(blob); blob.extend(arr.tobytes()); gl['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': arr.nbytes, 'target': target}); return len(gl['bufferViews']) - 1
    def add_acc(arr, typ, comp, target, mm=False):
        v = add_view(arr, target); a = {'bufferView': v, 'componentType': comp, 'count': len(arr), 'type': typ}
        if mm: a['min'] = [float(x) for x in arr.min(0)]; a['max'] = [float(x) for x in arr.max(0)]
        gl['accessors'].append(a); return len(gl['accessors']) - 1
    def material(g):
        tex = g['tex']; m = g['mat']; key = (tex, m['name'], tuple(m['rgb']), m['trans'], g['two'])
        if key in mat_idx: return mat_idx[key]
        tex_file = S['textures'].get(tex, tex) if tex else None
        rgb = m['rgb'] if not tex else [1, 1, 1] if S.get('white_textured', True) and min(m['rgb']) > 0.6 else m['rgb']
        alpha = 1 - m['trans']; mm = {'name': (m['name'] or 'mat') + ('-' + os.path.basename(tex) if tex else ''), 'pbrMetallicRoughness': {'baseColorFactor': [rgb[0], rgb[1], rgb[2], alpha], 'metallicFactor': 0.0, 'roughnessFactor': 0.55}}
        if g['two']: mm['doubleSided'] = True
        if alpha < 0.99: mm['alphaMode'] = 'BLEND'; mm['pbrMetallicRoughness']['roughnessFactor'] = 0.1
        if tex_file:
            if tex_file not in img_idx:
                gl['images'].append({'uri': tex_file}); gl['textures'].append({'source': len(gl['images']) - 1, 'sampler': 0}); img_idx[tex_file] = len(gl['textures']) - 1
            mm['pbrMetallicRoughness']['baseColorTexture'] = {'index': img_idx[tex_file]}
            if tex_file in S.get('alpha_textures', []): mm['alphaMode'] = 'BLEND'
            elif tex_file in S.get('mask_textures', []): mm['alphaMode'] = 'MASK'; mm['alphaCutoff'] = 0.5
        gl['materials'].append(mm); mat_idx[key] = len(gl['materials']) - 1; return mat_idx[key]
    def mesh_of(entry):
        prims = []
        for key, g in sorted(entry['groups'].items(), key=lambda kv: str(kv[0])):
            P, N, U, I = prim_arrays(g['obj'], entry['R'], entry['c'])
            if not len(I): continue
            pr = {'attributes': {'POSITION': add_acc(P, 'VEC3', 5126, 34962, True), 'NORMAL': add_acc(N, 'VEC3', 5126, 34962)}, 'indices': add_acc(I, 'SCALAR', 5125, 34963), 'material': material(g)}
            if g['tex']: pr['attributes']['TEXCOORD_0'] = add_acc(U, 'VEC2', 5126, 34962)
            prims.append(pr)
        gl['meshes'].append({'name': entry['name'], 'primitives': prims}); return len(gl['meshes']) - 1
    root_node = {'name': S['root_name'], 'mesh': mesh_of(static), 'children': []}; gl['nodes'].append(root_node)
    for key, e in sorted(prims_by_node.items()):
        m = e['motion']; ni = len(gl['nodes'])
        gl['nodes'].append({'name': key, 'mesh': mesh_of(e), 'translation': [float(x) for x in e['c']], 'rotation': [float(x) for x in quat(e['R'])]})
        root_node['children'].append(ni)
        tab = m['table'] if m['table'] else None
        part = {'node': key, 'channel': m['channel'], 'kind': m['type']}
        if m['channel'] == 'wheel':   # rolling radius and the turn that rolls the wheel forward
            P = np.concatenate([o.G for o in kept if o.name == key]) - e['c']; L = P @ e['R']
            part['radius'] = round(float(np.sqrt(L[:, 1] ** 2 + L[:, 2] ** 2).max()), 3); part['rollSign'] = 1 if e['R'][0, 0] > 0 else -1
        if m['type'] == 'rotate' and m['channel'] in ('ail', 'elevfg', 'rud', 'flap'):
            # check the way it moves at input +1 against the real aircraft, and flip it if the source's property has the other sign:
            # roll right = left aileron trailing edge down, right one up; elevfg +1 (stick forward) = down; rudder right = to the right; flaps = down
            P = np.concatenate([o.G for o in kept if o.name == key]) - e['c']; L = P @ e['R']; W = P[:, 2]; te = L[W <= W.min() + 0.25 * (W.max() - W.min())]
            def at(x):
                t = m['table']
                if t:
                    t = sorted(t)
                    if x <= t[0][0]: return t[0][1]
                    for i in range(1, len(t)):
                        if x <= t[i][0]: return t[i - 1][1] + (t[i][1] - t[i - 1][1]) * (x - t[i - 1][0]) / (t[i][0] - t[i - 1][0])
                    return t[-1][1]
                return m['factor'] * x + m['offset']
            a_ = math.radians(at(1.0) - at(0.0)); Rx = np.array([[1, 0, 0], [0, math.cos(a_), -math.sin(a_)], [0, math.sin(a_), math.cos(a_)]])
            dlt = ((te @ Rx.T) @ e['R'].T - te @ e['R'].T).mean(0)   # glTF axes: x left, y up
            ch = m['channel']; want_down = ch in ('elevfg', 'flap') or (ch == 'ail' and e['c'][0] > 0)
            good = (dlt[0] < 0) if ch == 'rud' else ((dlt[1] < 0) if want_down else (dlt[1] > 0))
            part['sign'] = 1 if good else -1
        if m['type'] == 'translate': part['move'] = [float(x) for x in (e['R'].T @ AC2GL(FG2AC(m['axis'])))]; part['factor'] = m['factor']
        elif tab: part['table'] = tab
        else: part['factor'] = m['factor']; part['offset'] = m['offset']
        motion_out.append(part)
    gl['buffers'].append({'byteLength': len(blob), 'uri': name + '.bin'})
    open(os.path.join(outdir, name + '.bin'), 'wb').write(blob)
    json.dump(gl, open(os.path.join(outdir, name + '.gltf'), 'w'))
    allP = np.concatenate([o.G for o in kept]); ntri = sum(len(o.tris) for o in kept)
    info = {'aircraft': S['title'], 'model': S['model_credit'], 'licence': S['licence'], 'source': S['source_url'], 'source_commit': S['commit'],
            'axes': 'x left, y up, z forward; metres; origin on the ground under the main wheels', 'groundPitchDeg': round(ground_pitch, 2),
            'size_m': {'span': round(float(allP[:, 0].max() - allP[:, 0].min()), 2), 'length': round(float(allP[:, 2].max() - allP[:, 2].min()), 2), 'height': round(float(allP[:, 1].max() - allP[:, 1].min()), 2)},
            'triangles': ntri, 'parts': motion_out}
    json.dump(info, open(os.path.join(outdir, name + '.parts.json'), 'w'), indent=1)
    rep = {'kept': sorted(o.name for o in kept), 'dropped': why, 'moving': {k: v['channel'] for k, v in motion.items() if k in prims_by_node}}
    json.dump(rep, open(os.path.join(outdir, name + '.report.json'), 'w'), indent=1)
    print(name, 'objects kept', len(kept), 'of', len(objs), 'triangles', ntri, 'moving', len(prims_by_node), 'ground pitch %.2f' % ground_pitch, info['size_m'])
    return info

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])

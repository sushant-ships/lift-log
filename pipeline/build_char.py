"""Build the character from MakeHuman CC0 data: mesh + targets + skeleton + weights + muscle masks.
Outputs char.npz (for python kinematics/collision) and web files (char.json + char.bin)."""
import json, gzip, os, sys, struct
import numpy as np

D = os.environ.get('MPFB_DATA') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mpfb2/src/mpfb/data')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
os.makedirs(OUT, exist_ok=True)

# ---------- mesh ----------
verts = []; faces = []; fgroup = []; g = None
for line in open(f'{D}/3dobjs/base.obj'):
    if line.startswith('v '):
        verts.append([float(x) for x in line.split()[1:4]])
    elif line.startswith('g '):
        g = line.split()[1]
    elif line.startswith('f '):
        faces.append([int(t.split('/')[0])-1 for t in line.split()[1:]]); fgroup.append(g)
V = np.array(verts)
print('verts', V.shape, 'faces', len(faces))

def load_target(rel, w):
    p = f'{D}/targets/{rel}.target.gz'
    n = 0
    with gzip.open(p, 'rt') as f:
        for line in f:
            if not line.strip() or line.startswith('#'): continue
            a = line.split(); i = int(a[0])
            V[i] += w*np.array([float(a[1]), float(a[2]), float(a[3])]); n += 1
    return n

# athletic young male
load_target('macrodetails/universal-male-young-maxmuscle-averageweight', 0.62)
load_target('macrodetails/universal-male-young-averagemuscle-averageweight', 0.38)
for r in ('caucasian', 'asian', 'african'):
    load_target(f'macrodetails/{r}-male-young', 1/3)

# MH: x = character's left, y = up, z = front; units dm  ->  mine: x fwd, y left, z up; metres
P = np.stack([V[:, 2], V[:, 0], V[:, 1]], 1)*0.1
groups = json.load(open(f'{D}/mesh_metadata/basemesh_vertex_groups.json'))
def gidx(name):
    return np.concatenate([np.arange(a, b+1) for a, b in groups[name]])
def cube(name): return P[gidx(name)].mean(0)
ground = cube('joint-ground')
P[:, 2] -= ground[2]
hipmid = (cube('joint-l-upper-leg')+cube('joint-r-upper-leg'))/2
P[:, 0] -= hipmid[0]

# ---------- skeleton ----------
rig = json.load(open(f'{D}/rigs/standard/rig.default.json'))
def jpos(spec):
    s = spec['strategy']
    if s == 'CUBE': return cube(spec['cube_name'])
    if s == 'VERTEX': return P[spec['vertex_index']]
    if s == 'MEAN': return P[spec['vertex_indices']].mean(0)
    raise ValueError(s)
mh_head = {n: jpos(b['head']) for n, b in rig.items()}
mh_tail = {n: jpos(b['tail']) for n, b in rig.items()}
mh_parent = {n: b['parent'] for n, b in rig.items()}

KEEP = ['pelvis', 'spine05', 'spine04', 'spine03', 'spine02', 'spine01', 'neck01', 'neck02', 'neck03', 'head']
for s in 'LR':
    KEEP += [f'clavicle.{s}', f'shoulder01.{s}', f'upperarm01.{s}', f'upperarm02.{s}', f'lowerarm01.{s}', f'lowerarm02.{s}', f'wrist.{s}']
    KEEP += [f'metacarpal{i}.{s}' for i in range(1, 5)]
    KEEP += [f'finger{i}-{j}.{s}' for i in range(1, 6) for j in range(1, 4)]
    KEEP += [f'upperleg01.{s}', f'upperleg02.{s}', f'lowerleg01.{s}', f'lowerleg02.{s}', f'foot.{s}', f'toes.{s}']
BI = {n: i for i, n in enumerate(KEEP)}

def map_bone(n):
    """MH bone -> kept bone"""
    if n in ('root', 'pelvis.L', 'pelvis.R'): return 'pelvis'
    if n.startswith('toe'): return 'toes.'+n[-1]
    while n and n not in BI:
        n = mh_parent[n]
        if n in ('root', 'pelvis.L', 'pelvis.R'): return 'pelvis'
    return n or 'pelvis'

head = np.zeros((len(KEEP), 3)); tail = np.zeros((len(KEEP), 3)); parent = [-1]*len(KEEP)
for n in KEEP:
    i = BI[n]
    if n == 'pelvis':
        head[i] = (cube('joint-l-upper-leg')+cube('joint-r-upper-leg'))/2; tail[i] = mh_head['spine05']; continue
    if n.startswith('toes'):
        s = n[-1]; head[i] = mh_head[f'toe1-1.{s}']*0.5+mh_head[f'toe4-1.{s}']*0.5
        tail[i] = mh_tail[f'toe2-2.{s}']; parent[i] = BI[f'foot.{s}']; continue
    head[i] = mh_head[n]; tail[i] = mh_tail[n]
    p = mh_parent[n]
    parent[i] = BI[map_bone(p)] if p else -1
parent[BI['spine05']] = BI['pelvis']
for s in 'LR':
    parent[BI[f'upperleg01.{s}']] = BI['pelvis']

# ---------- weights ----------
wj = json.load(open(f'{D}/rigs/standard/weights.default.json'))['weights']
NV = 13380
EYE = np.concatenate([gidx('helper-l-eye'), gidx('helper-r-eye')])
W = np.zeros((len(V), len(KEEP)))
for bn, lst in wj.items():
    k = BI[map_bone(bn)]
    for vi, w in lst:
        W[vi, k] += w
W[EYE] = 0; W[EYE, BI['head']] = 1
use = np.zeros(len(V), bool); use[:NV] = True; use[EYE] = True
zero = use & (W.sum(1) < 1e-6)
print('unweighted verts', zero.sum())
W[zero, BI['head']] = 1
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)

# ---------- faces (body + eyes), triangulate, compact ----------
keepf = [f for f, gg in zip(faces, fgroup) if gg in ('body', 'helper-l-eye', 'helper-r-eye')]
remap = -np.ones(len(V), int); order = np.where(use)[0]; remap[order] = np.arange(len(order))
tris = []
for f in keepf:
    f = [remap[i] for i in f]
    if min(f) < 0: continue
    for k in range(1, len(f)-1): tris.append([f[0], f[k], f[k+1]])
tris = np.array(tris)
Pm = P[order]; Wm = W[order]
iseye = np.isin(order, EYE)
print('mesh verts', len(Pm), 'tris', len(tris), 'height', Pm[:, 2].max())

# check face winding: normals should point outward (use torso centroid test)
def vnormals(Pv, T):
    n = np.zeros_like(Pv)
    fn = np.cross(Pv[T[:, 1]]-Pv[T[:, 0]], Pv[T[:, 2]]-Pv[T[:, 0]])
    for k in range(3): np.add.at(n, T[:, k], fn)
    return n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
N = vnormals(Pm, tris)
c = Pm.mean(0); out = ((Pm-c)*N).sum(1).mean()
print('outward test', out)
if out < 0:
    tris = tris[:, ::-1].copy(); N = vnormals(Pm, tris)

# top-4 weights
idx4 = np.argsort(-Wm, 1)[:, :4]; w4 = np.take_along_axis(Wm, idx4, 1); w4 /= w4.sum(1, keepdims=True)

# ---------- muscle masks (soft, per vertex) ----------
MUS = ['chest', 'front_delt', 'side_delt', 'rear_delt', 'biceps', 'triceps', 'forearms', 'abs', 'obliques', 'lats', 'upper_back', 'traps', 'lower_back', 'glutes', 'quads', 'hamstrings', 'adductors', 'calves']
MI = {m: i for i, m in enumerate(MUS)}
M = np.zeros((len(Pm), len(MUS)))
def bw(*names):
    return sum(Wm[:, BI[n]] for n in names)
def ss(x, a, b):
    t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def band(x, a, b, soft):
    return ss(x, a-soft, a+soft)*(1-ss(x, b-soft, b+soft))

hipz = head[BI['pelvis']][2]; shz = (head[BI['upperarm01.L']][2]+head[BI['upperarm01.R']][2])/2
h = (Pm[:, 2]-hipz)/(shz-hipz)        # 0 at hips, 1 at shoulders
x, y, z = Pm[:, 0], Pm[:, 1], Pm[:, 2]
ay = np.abs(y)
torso = bw('pelvis', 'spine05', 'spine04', 'spine03', 'spine02', 'spine01', 'clavicle.L', 'clavicle.R', 'shoulder01.L', 'shoulder01.R')
torso = np.clip(torso, 0, 1)
front = ss(N[:, 0], -0.15, 0.35); back = ss(-N[:, 0], -0.15, 0.35)
shw = abs(head[BI['upperarm01.L']][1])
# torso depth reference: front/back relative to spine line
M[:, MI['chest']] = torso*front*band(h, 0.60, 0.92, 0.05)*(1-ss(ay, shw*0.86, shw*1.02))*ss(ay, 0.004, 0.02)
M[:, MI['abs']] = torso*front*band(h, 0.06, 0.60, 0.05)*(1-ss(ay, 0.075, 0.105))
M[:, MI['obliques']] = torso*band(h, 0.08, 0.56, 0.05)*ss(ay, 0.085, 0.115)*ss(N[:, 0], -0.55, 0.0)
M[:, MI['lats']] = torso*band(h, 0.34, 0.80, 0.06)*ss(ay, 0.05, 0.09)*ss(-N[:, 0], -0.25, 0.25)*(1-ss(ay, shw*0.98, shw*1.1))
M[:, MI['upper_back']] = torso*back*band(h, 0.62, 0.98, 0.05)*(1-ss(ay, shw*0.80, shw*0.98))
M[:, MI['traps']] = np.clip(bw('spine01', 'neck01', 'clavicle.L', 'clavicle.R', 'shoulder01.L', 'shoulder01.R'), 0, 1)*ss(h, 0.96, 1.04)*ss(-N[:, 0], -0.5, 0.2)*ss(N[:, 2], 0.1, 0.6)*(1-ss(ay, shw*0.75, shw*0.95))
M[:, MI['lower_back']] = torso*back*band(h, 0.10, 0.40, 0.05)*(1-ss(ay, 0.07, 0.11))
M[:, MI['glutes']] = np.clip(bw('pelvis', 'upperleg01.L', 'upperleg01.R', 'spine05'), 0, 1)*back*band(h, -0.22, 0.10, 0.04)*(1-ss(ay, 0.19, 0.24))

def limb(side, a_name, b_joint_pos, names):
    """returns (weight, t along, local dir components) for a limb segment"""
    a = head[BI[a_name]]; b = b_joint_pos
    ax = (b-a); L = np.linalg.norm(ax); ax /= L
    rel = Pm-a; t = (rel@ax)/L
    return np.clip(bw(*names), 0, 1), t, ax

for s, sg in (('L', 1), ('R', -1)):
    # --- upper arm: delts near the top, biceps front, triceps back
    elbow = head[BI[f'lowerarm01.{s}']]; wrist = head[BI[f'wrist.{s}']]
    w, t, ax = limb(s, f'upperarm01.{s}', elbow, [f'upperarm01.{s}', f'upperarm02.{s}'])
    wsh = np.clip(bw(f'shoulder01.{s}', f'upperarm01.{s}', f'clavicle.{s}'), 0, 1)
    lat = ss(sg*y, shw*0.80, shw*0.98)
    cap = np.clip(wsh*lat*(1-ss(t, 0.30, 0.48)), 0, 1)             # deltoid cap
    fwd = N[:, 0]                                                 # rest pose: arm hangs out/down, front = +x
    M[:, MI['front_delt']] = np.maximum(M[:, MI['front_delt']], cap*ss(fwd, 0.25, 0.65))
    M[:, MI['rear_delt']] = np.maximum(M[:, MI['rear_delt']], cap*ss(-fwd, 0.25, 0.65))
    M[:, MI['side_delt']] = np.maximum(M[:, MI['side_delt']], cap*band(fwd, -0.45, 0.45, 0.2))
    arm = w*band(t, 0.34, 0.98, 0.07)
    M[:, MI['biceps']] = np.maximum(M[:, MI['biceps']], arm*ss(fwd, -0.05, 0.4))
    M[:, MI['triceps']] = np.maximum(M[:, MI['triceps']], arm*ss(-fwd, -0.05, 0.4))
    w, t, ax = limb(s, f'lowerarm01.{s}', wrist, [f'lowerarm01.{s}', f'lowerarm02.{s}'])
    M[:, MI['forearms']] = np.maximum(M[:, MI['forearms']], w*band(t, 0.02, 0.92, 0.06))
    # --- thigh
    knee = head[BI[f'lowerleg01.{s}']]; ankle = head[BI[f'foot.{s}']]
    w, t, ax = limb(s, f'upperleg01.{s}', knee, [f'upperleg01.{s}', f'upperleg02.{s}'])
    hipy = head[BI[f'upperleg01.{s}']][1]
    med = ss(-sg*(y-hipy), 0.0, 0.035)*ss(-sg*N[:, 1], 0.2, 0.6)        # inner thigh
    th = w*band(t, 0.10, 0.93, 0.07)
    M[:, MI['adductors']] = np.maximum(M[:, MI['adductors']], w*band(t, 0.04, 0.6, 0.07)*med)
    M[:, MI['quads']] = np.maximum(M[:, MI['quads']], th*ss(N[:, 0], -0.2, 0.3)*(1-0.8*med))
    M[:, MI['hamstrings']] = np.maximum(M[:, MI['hamstrings']], th*ss(-N[:, 0], 0.05, 0.45)*(1-0.8*med))
    w, t, ax = limb(s, f'lowerleg01.{s}', ankle, [f'lowerleg01.{s}', f'lowerleg02.{s}'])
    M[:, MI['calves']] = np.maximum(M[:, MI['calves']], w*band(t, 0.06, 0.62, 0.07)*ss(-N[:, 0], -0.1, 0.4))

# shorts mask (painted on): pelvis to upper thigh
shorts = np.zeros(len(Pm))
for s in 'LR':
    knee = head[BI[f'lowerleg01.{s}']]
    w, t, ax = limb(s, f'upperleg01.{s}', knee, [f'upperleg01.{s}', f'upperleg02.{s}'])
    shorts = np.maximum(shorts, w*(t < 0.30))
shorts = np.maximum(shorts, (np.clip(bw('pelvis', 'spine05', 'upperleg01.L', 'upperleg01.R'), 0, 1) > 0.5)*(h < 0.115)*(h > -0.6))
shorts = (shorts > 0.5).astype(float)

# smooth masks over mesh adjacency
import scipy.sparse as sp
E = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
A = sp.coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(len(Pm),)*2).tocsr(); A = A+A.T
A.data[:] = 1; deg = np.asarray(A.sum(1)).ravel(); Dinv = sp.diags(1/np.maximum(deg, 1))
for _ in range(3):
    M = 0.5*M+0.5*(Dinv@(A@M))
M = np.clip(M*1.25, 0, 1)
M[iseye] = 0
M *= (1-shorts)[:, None]*1.0 + shorts[:, None]*0.0 if False else 1.0   # keep masks under shorts for heat-map view
print('mask coverage', {m: int((M[:, i] > 0.5).sum()) for m, i in MI.items()})

np.savez(f'{OUT}/char.npz', P=Pm, N=N, tris=tris, W=Wm, idx4=idx4, w4=w4, head=head, tail=tail, parent=np.array(parent), M=M, shorts=shorts, iseye=iseye)
json.dump({'bones': KEEP, 'muscles': MUS}, open(f'{OUT}/char_names.json', 'w'))

# ---------- web export ----------
buf = bytearray(); views = {}
def put(name, arr):
    while len(buf) % 4: buf.append(0)
    b = arr.tobytes(); views[name] = [len(buf), len(b), str(arr.dtype), list(arr.shape)]; buf.extend(b)
put('pos', Pm[:, [1, 2, 0]].astype('<f4')); put('idx', tris.astype('<u2' if len(Pm) < 65536 else '<u4'))
put('skinIndex', idx4.astype('<u1')); put('skinWeight', np.round(w4*255).astype('<u1'))
put('muscle', np.round(M*255).astype('<u1')); put('shorts', np.round(shorts*255).astype('<u1')); put('eye', iseye.astype('<u1'))
open(f'{OUT}/char.bin', 'wb').write(buf)
json.dump({'bones': KEEP, 'parent': parent, 'head': np.round(head[:, [1, 2, 0]], 5).tolist(), 'muscles': MUS, 'views': views}, open(f'{OUT}/char.json', 'w'))
print('char.bin', len(buf)//1024, 'KB')

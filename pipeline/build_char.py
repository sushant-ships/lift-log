"""Build the character from MakeHuman CC0 data: mesh + targets + skeleton + weights + muscle masks.
Outputs char.npz (for python kinematics/collision) and web files (char.json + char.bin)."""
import json, gzip, os, sys, struct
import numpy as np
from scipy.interpolate import CubicSpline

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
MUSC = float(os.environ.get('LL_MUSC', 0.9)); LEAN = float(os.environ.get('LL_LEAN', 0.0))
load_target('macrodetails/universal-male-young-maxmuscle-averageweight', MUSC*(1-LEAN))
if LEAN: load_target('macrodetails/universal-male-young-maxmuscle-minweight', MUSC*LEAN)
if MUSC < 1: load_target('macrodetails/universal-male-young-averagemuscle-averageweight', 1-MUSC)
ARMK = float(os.environ.get('LL_ARMK', 0.7)); LEGK = float(os.environ.get('LL_LEGK', 0.4))
DET = float(os.environ.get('LL_DET', 0.7))      # extra muscle shape on chest, back, arms and legs
if DET:
    for t_ in ('torso/torso-muscle-pectoral-incr', 'torso/torso-muscle-dorsi-incr', 'stomach/stomach-tone-incr'): load_target(t_, DET)
    load_target('torso/torso-vshape-incr', DET*0.5)
    for s_ in 'lr':
        for t_ in ('arms/%s-upperarm-muscle-incr', 'arms/%s-upperarm-shoulder-muscle-incr', 'arms/%s-lowerarm-muscle-incr'): load_target(t_ % s_, DET*ARMK)
        for t_ in ('legs/%s-upperleg-muscle-incr', 'legs/%s-lowerleg-muscle-incr'): load_target(t_ % s_, DET*LEGK)
for r in ('caucasian', 'asian', 'african'):
    load_target(f'macrodetails/{r}-male-young', 1/3)
# face: smaller, neater nose; firmer jaw, chin and cheekbones
FACE = float(os.environ.get('LL_FACE', 1.0))
for t_, w_ in (('nose/nose-scale-horiz-decr', 0.55), ('nose/nose-scale-depth-decr', 0.35), ('nose/nose-volume-decr', 0.5), ('nose/nose-nostrils-width-decr', 0.5), ('nose/nose-point-up', 0.25),
               ('chin/chin-bones-incr', 0.5), ('chin/chin-prominent-incr', 0.3), ('head/head-square', 0.3), ('cheek/l-cheek-bones-incr', 0.4), ('cheek/r-cheek-bones-incr', 0.4),
               ('cheek/l-cheek-volume-decr', 0.4), ('cheek/r-cheek-volume-decr', 0.4),
               ('eyes/l-eye-height2-incr', 0.7), ('eyes/r-eye-height2-incr', 0.7), ('eyes/l-eye-scale-incr', 0.3), ('eyes/r-eye-scale-incr', 0.3)):
    load_target(t_, w_*FACE)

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
# ---------- drawn muscle lines ----------
# Each line is the zero level of a smooth field F over the rest-pose body, shown only where its weight Wt > 0.
# The viewer inks |F| < a pixel or two, so lines stay crisp at any zoom. Lines that come near each other use different channels.
LN = []
def line(ch, F, Wt):
    F = np.nan_to_num(np.asarray(F, float)); Wt = np.nan_to_num(Wt); dF = np.abs(F[E[:, 0]]-F[E[:, 1]])/np.maximum(np.linalg.norm(Pm[E[:, 0]]-Pm[E[:, 1]], axis=1), 1e-6)
    g = np.zeros(len(Pm)); np.maximum.at(g, E[:, 0], dF); np.maximum.at(g, E[:, 1], dF)
    dist = np.abs(F)/np.maximum(g, 1e-6)                       # metres from the line; the weight only lives in a thin tube around it
    LN.append((ch, F, np.clip(Wt, 0, 1)*(1-ss(dist, 0.022, 0.036))))
def frame(a_name, bpos, names, sg):
    a = head[BI[a_name]]; ax = bpos-a; L = np.linalg.norm(ax); ax = ax/L
    rel = Pm-a; t = (rel@ax)/L; r = rel-np.outer(rel@ax, ax)
    f = np.array([1., 0, 0]); f -= (f@ax)*ax; f /= np.linalg.norm(f)
    o = np.cross(ax, f); o = o if o[1]*sg > 0 else -o
    return np.clip(bw(*names), 0, 1), t, np.arctan2(r@o, r@f)      # angle: 0 = front, +90 deg = outer side
R = np.pi/180
def near(th, th0, half): return ss(np.cos(th-th0*R), np.cos(half*R), np.cos(half*R*0.55))
tf = torso*front; tb = torso*back; sw_ = shw
# torso, front
u = np.clip(ay/(sw_*0.9), 0, 1)
line(0, y, tf*band(h, 0.14, 0.86, 0.04))                                                                     # sternum and midline of the abs
line(1, h-(0.645-0.03*np.sin(np.pi*u)+0.21*u**3), tf*band(ay, 0.015, sw_*0.84, 0.012)*band(h, 0.55, 0.90, 0.03))   # lower edge of the pecs
for hi in (0.50, 0.385, 0.27):
    line(3, h-(hi-0.25*ay), tf*band(h, hi-0.05, hi+0.04, 0.012)*band(ay, 0.012, 0.064, 0.008))               # abs: three cross lines
line(2, ay-(0.068+0.016*np.sin(np.pi*np.clip((h-0.13)/0.47, 0, 1))), tf*band(h, 0.13, 0.60, 0.03))           # outer edge of the abs
line(0, h-(0.985+0.06*ay/sw_), tf*band(ay, 0.03, sw_*0.78, 0.02)*band(h, 0.93, 1.1, 0.02))                   # collar bone
line(2, ay-(sw_*0.80+0.22*(h-0.86)), tf*band(h, 0.74, 0.95, 0.03))                                           # groove between pec and shoulder
line(0, h-(0.115+1.15*(ay-0.062)), tf*band(ay, 0.075, 0.150, 0.012)*band(h, 0.10, 0.26, 0.02))               # hip line running down to the groin
# torso, back
line(0, y, tb*band(h, 0.06, 0.93, 0.04))                                                                     # spine
line(1, h-(0.50+0.46*ay/(sw_*0.8)), tb*band(ay, 0.012, sw_*0.72, 0.012)*band(h, 0.45, 1.0, 0.03))            # lower edge of the traps
line(2, h-(0.24+0.34*(ay/(sw_*0.95))**0.8), tb*band(ay, 0.035, sw_*0.92, 0.015)*band(h, 0.2, 0.66, 0.03))    # lower edge of the lats
line(3, ay-0.045, tb*band(h, 0.07, 0.34, 0.03))                                                              # spinal erectors
line(3, h-(0.90-0.10*ay/sw_), tb*band(ay, sw_*0.42, sw_*0.92, 0.015)*band(h, 0.76, 1.0, 0.02))               # shoulder blade / rear delt edge
for s_, sg in (('L', 1), ('R', -1)):
    elbow = head[BI[f'lowerarm01.{s_}']]; wrist = head[BI[f'wrist.{s_}']]; knee = head[BI[f'lowerleg01.{s_}']]; ankle = head[BI[f'foot.{s_}']]
    side = (sg*y > 0)
    # upper arm
    w, t, th = frame(f'upperarm01.{s_}', elbow, [f'upperarm01.{s_}', f'upperarm02.{s_}', f'shoulder01.{s_}'], sg)
    w = w*side
    line(0, t-(0.47-0.20*np.abs(np.sin((th-80*R)/2))**1.2), w*near(th, 80, 80)*band(t, 0.15, 0.6, 0.04))           # deltoid edge, V on the outer arm
    line(1, np.sin(th-(80+12*np.sin(np.pi*t))*R), w*near(th, 85, 45)*band(t, 0.52, 0.93, 0.04))                    # biceps / triceps split, outer
    line(1, np.sin(th+(95+10*np.sin(np.pi*t))*R), w*near(th, -100, 45)*band(t, 0.32, 0.90, 0.04))                  # biceps / triceps split, inner
    line(2, t-(0.60+0.16*np.abs(np.sin(th-180*R))), w*near(th, 180, 42)*band(t, 0.5, 0.86, 0.03))                  # triceps horseshoe
    line(3, t-(0.90-0.05*np.cos(th)), w*near(th, 0, 50)*band(t, 0.78, 1.0, 0.03))                                  # lower end of the biceps
    # forearm
    w, t, th = frame(f'lowerarm01.{s_}', wrist, [f'lowerarm01.{s_}', f'lowerarm02.{s_}'], sg); w = w*side
    line(0, np.sin(th-(55-25*t)*R), w*near(th, 45, 45)*band(t, 0.04, 0.60, 0.05))                                  # brachioradialis
    line(1, np.sin(th+(110-20*t)*R), w*near(th, -100, 45)*band(t, 0.08, 0.66, 0.05))                               # flexors
    # thigh
    w, t, th = frame(f'upperleg01.{s_}', knee, [f'upperleg01.{s_}', f'upperleg02.{s_}'], sg); w = w*side
    line(0, np.sin(th-(44-30*np.clip(t, 0, 1)**1.5)*R), w*near(th, 30, 42)*band(t, 0.46, 0.84, 0.07))                             # rectus femoris / outer quad
    line(1, np.sin(th+(42-30*np.clip(t, 0, 1)**1.5)*R), w*near(th, -28, 42)*band(t, 0.54, 0.82, 0.06))                            # rectus femoris / inner quad
    line(2, t-(0.90-0.085*np.cos(th+55*R)), w*near(th, -20, 75)*band(t, 0.74, 1.0, 0.02))                          # teardrop and top of the knee
    line(3, np.sin(th-(100+10*np.sin(np.pi*t))*R), w*near(th, 105, 40)*band(t, 0.50, 0.88, 0.08))                  # outer thigh
    line(0, np.sin(th-(178+8*np.sin(np.pi*t))*R), w*near(th, 178, 40)*band(t, 0.46, 0.84, 0.08))                                       # hamstring split
    # lower leg
    w, t, th = frame(f'lowerleg01.{s_}', ankle, [f'lowerleg01.{s_}', f'lowerleg02.{s_}'], sg); w = w*side
    line(3, t-(0.075+0.03*np.cos(th)), w*near(th, 0, 55)*band(t, 0.0, 0.15, 0.02))                                 # under the knee cap
    line(0, np.sin(th+(18+10*np.sin(np.pi*t))*R), w*near(th, -22, 40)*band(t, 0.24, 0.66, 0.09))                   # shin
    line(1, np.sin(th-180*R), w*near(th, 180, 40)*band(t, 0.08, 0.42, 0.04))                                       # split between the calf heads
    line(2, t-(0.50-0.07*np.cos(2*(th-180*R))), w*near(th, 180, 80)*band(t, 0.36, 0.62, 0.02))                     # lower edge of the calf
    line(3, np.sin(th-95*R), w*near(th, 95, 35)*band(t, 0.20, 0.58, 0.08))                                         # outer calf
NCH = 4; lines = np.zeros((len(Pm), NCH*2)); bestw = np.zeros((len(Pm), NCH)); second = np.zeros((len(Pm), NCH)); lid = -np.ones((len(Pm), NCH), int)
for k, (ch, F, Wt) in enumerate(LN):
    Wt = Wt*(~iseye); better = Wt > bestw[:, ch]
    second[:, ch] = np.where(better, bestw[:, ch], np.maximum(second[:, ch], Wt)); lid[better, ch] = k; bestw[:, ch] = np.maximum(bestw[:, ch], Wt)
FS = np.stack([F for _, F, _ in LN], 1)
for ch in range(NCH):
    # vertices just outside a line's tube must carry that same line's field, or the surface between them shows false ink
    for _ in range(4):
        cur = lid[:, ch]; wn = np.where(cur >= 0, bestw[:, ch]+1e-3, 0.0); src = cur.copy(); bw_ = np.zeros(len(Pm))
        for a_, b_ in ((E[:, 0], E[:, 1]), (E[:, 1], E[:, 0])):
            take = (cur[a_] < 0) & (wn[b_] > bw_[a_]); idx = a_[take]; o = np.argsort(wn[b_[take]])
            src[idx[o]] = cur[b_[take]][o]; np.maximum.at(bw_, idx, wn[b_[take]])
        lid[:, ch] = src
    has = lid[:, ch] >= 0
    lines[has, ch*2] = FS[np.where(has)[0], lid[has, ch]]
    lines[:, ch*2+1] = bestw[:, ch]-second[:, ch]      # where two lines of a channel meet, both fade out instead of glitching
print('lines', len(LN), 'verts with ink weight per channel', (bestw > 0.3).sum(0))
print('mask coverage', {m: int((M[:, i] > 0.5).sum()) for m, i in MI.items()})

np.savez(f'{OUT}/char.npz', P=Pm, N=N, tris=tris, W=Wm, idx4=idx4, w4=w4, head=head, tail=tail, parent=np.array(parent), M=M, shorts=shorts, iseye=iseye)
json.dump({'bones': KEEP, 'muscles': MUS}, open(f'{OUT}/char_names.json', 'w'))

# ---------- hair: messy middle part, built from tapered tufts that follow the scalp ----------
rng = np.random.default_rng(7)
strokes = np.random.default_rng(18)
LL_BZ = float(os.environ.get('LL_BZ', 1.6445)); LL_MZ = float(os.environ.get('LL_MZ', 1.5660))
HV = Pm[(Wm[:, BI['head']] > 0.5) & ~iseye]; HC = np.array([0.058, 0.0, 1.645])
# Hair guides in mm relative to HC. Each row follows one wave from part to tip.
# Interpolate between guides around the head, then reflect across the part.
hv, hf, shine = [], [], []
def add_grid(points, side):
    rows, cols, _ = points.shape
    base = len(hv)
    hv.extend(HC + points.reshape(-1, 3) * [0.001, side * 0.001, 0.001])
    for i in range(rows-1):
        for j in range(cols):
            a = base + i*cols+j
            b = base + i*cols+(j+1)%cols
            hf.extend([[a, b, a+cols], [b, b+cols, a+cols]] if side < 0 else
                      [[a, a+cols, b], [b, a+cols, b+cols]])

# A close underlayer keeps the scalp covered between separated locks.
phi = np.arange(64)*np.pi/32
edge = np.interp(np.abs(phi-np.pi), [0, 1.1, 1.8, 2.45, np.pi], [128, 114, 91, 60, 52])
theta = np.linspace(.001, 1, 15)[:, None]*np.radians(edge)
add_grid(np.stack([108*np.sin(theta)*np.cos(phi), 82*np.sin(theta)*np.sin(phi),
                   98*np.cos(theta)], axis=-1), 1)

guides = np.array([
    [(68,3,64),(91,22,81),(107,48,62),(115,51,30),(114,50,4),(106,59,-26)],
    [(56,3,78),(85,29,97),(100,58,70),(101,66,29),(92,60,-7),(82,70,-40)],
    [(40,3,87),(64,37,110),(77,74,84),(70,92,43),(59,85,4),(39,100,-26)],
    [(17,3,91),(32,43,112),(39,82,85),(27,100,35),(19,93,-7),(2,104,-48)],
    [(-9,3,91),(-5,42,108),(-8,83,78),(-18,96,27),(-26,85,-14),(-33,94,-48)],
    [(-28,3,83),(-41,37,102),(-51,70,66),(-59,80,18),(-55,73,-38),(-66,82,-70)],
    [(-42,3,77),(-65,33,90),(-83,52,55),(-91,58,3),(-84,55,-43),(-94,64,-81)],
    [(-49,3,73),(-79,19,80),(-103,28,43),(-110,31,-4),(-100,26,-50),(-113,33,-83)],
    [(-54,3,71),(-82,3,77),(-109,4,42),(-115,4,-5),(-104,4,-48),(-118,5,-85)]
], dtype=float)

def lock(path, width, side):
    # Sweep a flattened oval along the spline. Bend the ends before tapering
    # them so the silhouette reads as individual wisps even in profile.
    t = np.linspace(0, 1, 25)
    curve = CubicSpline(np.linspace(0, 1, len(path)), path)
    p, tangent = curve(t), curve(t, 1)
    def unit(v):
        return v/np.linalg.norm(v, axis=1, keepdims=True)
    across = unit(np.cross(tangent, p))
    normal = unit(np.cross(across, tangent))
    radius = width*np.interp(t, [0,.16,.46,.67,.85,1], [.65,1,1,.78,.42,.006])
    angle = np.arange(10)*np.pi/5 + np.pi/10
    section = (across[:, None]*np.cos(angle)[:, None] +
               normal[:, None]*np.sin(angle)[:, None]*.62)
    mesh = p[:, None] + radius[:, None, None]*section
    mesh[:, :, 1] = np.maximum(mesh[:, :, 1], 0)
    # Ease the back of the hair inwards for clearance on the flat bench.
    rear = np.maximum(-mesh[:, :, 0]-110, 0)
    mesh[:, :, 0] += rear**2/(rear+16)
    # A narrow broken highlight follows the crest of selected locks.
    if width > 4 and strokes.random() < .87:
        start = len(hv) + 2
        fade = np.sin(np.pi*np.clip((t-strokes.uniform(.03,.38))/strokes.uniform(.42,.72), 0, 1))
        shine.append((start, fade**.35))
    add_grid(mesh, side)

for side in (1, -1):
    for layer, count in enumerate([23, 17, 15]):
        for u in np.linspace(0, 8, count):
            k = min(int(u), 7)
            path = guides[k] + (guides[k+1]-guides[k])*(u-k)
            path[1:] += rng.normal(size=(5,3))*[3, 3, 4]
            path[-1, 2] += rng.uniform(-8, 8)
            if layer:
                path[1:4] *= 1.08
                path[1:3, 2] += 8*np.sin(4*u+side)
                # Vary the crest and fold each wave back at the temple.
                path[1:4, 1] += np.array([-7, 8, -4])*np.sin(u*2+side)
                path[1:4, 0] += np.array([4, 13, -8])*np.cos(u*3+side)
                # Sweep the upper waves back over the ears.
                wave = np.sin(np.pi*u/8)
                path[2:, 0] -= wave*np.array([7, 24, 17, 12])
                path[4:] = path[3:5] + [[-4,-5,-14],[-23,11,-1]]
                path[-1, 2] += rng.uniform(-30, 18)
                path[-2, 1] += wave*rng.uniform(-8, 5)
                flick = max(0, 1-abs(u-3)/2)
                path[-1, 1:] += flick*np.array([24, 10])
                path[2:5, 0] += wave*np.array([15, -6, 3])
            width = rng.uniform(*[(15,20),(7,13),(1.5,4)][layer])
            lock(path, width, side)

    # Broad S bends through the outer curtains with fine trailing strands.
    for n in range(5):
        sweep = np.array([(36, 1, 84), (71, 28, 105), (92, 57, 83),
                          (103, 68, 51), (91, 82, 26), (65, 105, 21),
                          (45, 115, 34)], float)
        sweep[:, 0] -= n*10
        sweep[1:, 2] += (side*4-n*6)*np.linspace(.2, 1, 6)
        sweep[1:5, 1] += n*4
        for width in [12, 6, 2]:
            lock(sweep + strokes.normal(size=sweep.shape)*4, width, side)

    # Shorter flyaways turn out at the temples and nape.
    for x, y, z in [(67,82,38),(40,96,27),(15,98,11),(-19,94,-8),(-53,78,-32)]:
        for dz in (0, 7, 12):
            tip = [(x+14,y-17,z+46),(x,y,z),(x-12,y+6,z-23),
                   (x-27,y+17,z-30),(x-41,y+24,z-29+dz*.65)]
            lock(np.array(tip)+strokes.normal(size=(5,3))*3, 6-dz*.36, side)
    # Loose curtains fall to the outside of the eyes. The two halves differ
    # slightly in length and bend so the part stays soft and irregular.
    fringe = np.array([(69,2,66),(96,18,88),(120,46,65),
                       (123,47,34),(120,44,7),(111,53,-29)], float)
    for i, width in enumerate([10, 7, 4, 2, 1.3]):
        path = fringe + rng.normal(size=fringe.shape)*2
        path[2:, 1] += [6,0,-5,-10,12][i] - side*3
        path[-1, 1] = max(49, path[-1, 1])
        path[-1, 2] += rng.uniform(-6,12)
        lock(path, width, side)
    # One fine curl bends back inside the brow, the other sweeps out.
    if side < 0:
        curl = [(69,2,75),(102,19,82),(120,36,61),(125,35,33),
                (125,20,12),(121,12,-9),(115,15,-28)]
    else:
        curl = [(68,2,63),(101,24,76),(117,46,53),(120,39,20),
                (117,36,9),(112,47,-8),(108,50,-31)]
    for i, w in enumerate([6, 2.5, 1.3]):
        strand = np.array(curl, float)
        strand[1:, 1] += i*np.array([4, 3, -2, -3, -2, 1])
        strand[-1, 2] += 6*i
        lock(strand, w, side)

# eyebrows: thin black ribbons lying on the face
FV = HV[HV[:, 0] > 0.09]
def surf(y, z):
    m = (np.abs(FV[:, 1]-y) < 0.006) & (np.abs(FV[:, 2]-z) < 0.006); return FV[m, 0].max() if m.any() else FV[np.argmin((FV[:, 1]-y)**2+(FV[:, 2]-z)**2), 0]
def ribbon(ys, zc, hh, n=14, m=4):
    base = len(hv)
    for i in range(n+1):
        t = i/n; y = ys[0]+(ys[1]-ys[0])*t
        for j in range(m+1):
            z = zc(t)+hh(t)*(2*j/m-1); hv.append(np.array([surf(y, z)+0.0022, y, z]))
    for i in range(n):
        for j in range(m):
            a0 = base+i*(m+1)+j; b0 = a0+m+1; hf.extend([[a0, a0+1, b0+1], [a0, b0+1, b0]])
for sg in (1, -1):
    ribbon((sg*0.009, sg*0.050), lambda t: LL_BZ+0.0065*t-0.0045*max(t-0.7, 0)/0.3, lambda t: 0.0008+0.0026*np.sin(np.pi*min(t*2.2+0.25, 1)*0.5)*(1-0.75*t**2))
    # moustache removed (owner wants no facial hair)
hairP = np.array(hv); hairF = np.array(hf)
assert len(hairP) < 65535 and np.isfinite(hairP).all()
print('hair', len(hairP), 'verts', len(hairF), 'tris')

# eyes: white eyeball with a dark iris. eyef > 127 marks the iris (thresholded per pixel in the viewer)
eyef = np.zeros(len(Pm), '<u1')
for sg in (1, -1):
    m = iseye & (Pm[:, 1]*sg > 0); E = Pm[m]; c = E.mean(0); r = np.linalg.norm(E-c, axis=1).mean()
    look = np.array([1.0, sg*0.04, -0.06]); look = look/np.linalg.norm(look); ang = np.arccos(np.clip(((E-c)/np.linalg.norm(E-c, axis=1)[:, None])@look, -1, 1))
    eyef[m] = np.clip(255*(1-ang/(2*np.radians(float(os.environ.get('LL_IRIS', 23))))), 1, 255).astype('<u1')
    print('eye', sg, c.round(4), 'r', round(r, 4), 'iris verts', int((eyef[m] > 127).sum()), 'of', int(m.sum()))

# ---------- web export ----------
buf = bytearray(); views = {}
def put(name, arr):
    while len(buf) % 4: buf.append(0)
    b = arr.tobytes(); views[name] = [len(buf), len(b), str(arr.dtype), list(arr.shape)]; buf.extend(b)
put('pos', Pm[:, [1, 2, 0]].astype('<f4')); put('idx', tris.astype('<u2' if len(Pm) < 65536 else '<u4'))
put('skinIndex', idx4.astype('<u1')); put('skinWeight', np.round(w4*255).astype('<u1'))
put('muscle', np.round(M*255).astype('<u1')); put('shorts', np.round(shorts*255).astype('<u1')); put('eye', eyef); put('lines', lines.astype('<f4')); put('hairPos', hairP[:, [1, 2, 0]].astype('<f4')); put('hairIdx', hairF.astype('<u2'))
strand = np.zeros(len(hairP), dtype='u1')
for start, fade in shine:
    strand[start:start+10*len(fade):10] = np.round(255*fade)
put('hairStrand', strand)
open(f'{OUT}/char.bin', 'wb').write(buf)
json.dump({'bones': KEEP, 'parent': parent, 'head': np.round(head[:, [1, 2, 0]], 5).tolist(), 'muscles': MUS, 'views': views}, open(f'{OUT}/char.json', 'w'))
print('char.bin', len(buf)//1024, 'KB')

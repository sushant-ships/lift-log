"""Numpy scene library: vector helpers, skeleton solver for the MakeHuman character, machine primitive recorder.
Coordinates: x forward, y = character's left, z up, metres."""
import math, json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
D2R = math.pi/180

class Vector(np.ndarray):
    def __new__(cls, a=(0, 0, 0)):
        return np.asarray(a, dtype=float).reshape(3).copy().view(cls)
    x = property(lambda s: float(s[0])); y = property(lambda s: float(s[1])); z = property(lambda s: float(s[2]))
    @property
    def length(s): return float(np.linalg.norm(s))
    def normalized(s):
        n = np.linalg.norm(s); return (s/n if n > 1e-12 else s*0).view(Vector)
    def dot(s, o): return float(np.dot(s, o))
    def cross(s, o): return np.cross(s, np.asarray(o, float)).view(Vector)
    def lerp(s, o, t): return (s+(np.asarray(o, float)-s)*t).view(Vector)

def V(*a): return Vector(a)
def d(th, al, side=1):
    t, a = th*D2R, al*D2R
    return V(math.sin(t)*math.cos(a), side*math.sin(t)*math.sin(a), -math.cos(t))
def lerp(a, b, s):
    if isinstance(a, np.ndarray): return a.lerp(b, s)
    return a+(b-a)*s
def ease(s): return 0.5-0.5*math.cos(math.pi*s)
def nz(v):
    v = np.asarray(v, float); n = np.linalg.norm(v); return v/n if n > 1e-12 else v
def perp(v, u):
    v = np.asarray(v, float); return v-np.dot(v, u)*u
def rot(axis, deg):
    a = nz(axis); t = deg*D2R; c, s = math.cos(t), math.sin(t); x, y, z = a
    return np.array([[c+x*x*(1-c), x*y*(1-c)-z*s, x*z*(1-c)+y*s], [y*x*(1-c)+z*s, c+y*y*(1-c), y*z*(1-c)-x*s], [z*x*(1-c)-y*s, z*y*(1-c)+x*s, c+z*z*(1-c)]])
def frame(a, b):
    """orthonormal frame, columns (a, b_perp, a x b)"""
    a = nz(a); b = nz(perp(b, a)); return np.stack([a, b, np.cross(a, b)], 1)
def align(a0, b0, a1, b1):
    """rotation taking direction a0 -> a1 and secondary b0 -> b1 (as well as possible)"""
    return frame(a1, b1) @ frame(a0, b0).T
def minrot(a, b):
    a, b = nz(a), nz(b); ax = np.cross(a, b); n = np.linalg.norm(ax)
    if n < 1e-9: return np.eye(3) if np.dot(a, b) > 0 else rot(perp(X if abs(a[0]) < 0.9 else Y, a), 180)
    return rot(ax/n, math.atan2(n, np.dot(a, b))/D2R)
def rslerp(A, B, t):
    from scipy.spatial.transform import Rotation as Rn
    r = Rn.from_matrix(A.T @ B).as_rotvec()
    return A @ Rn.from_rotvec(r*t).as_matrix()
def sangle(a, b, axis):
    """signed angle (deg) from a to b about axis"""
    return math.atan2(np.dot(np.cross(a, b), axis), np.dot(a, b))/D2R

# ---------------- character ----------------
_c = np.load(f'{HERE}/out/char.npz')
_n = json.load(open(f'{HERE}/out/char_names.json'))
BONES = _n['bones']; MUSCLES = _n['muscles']; BI = {b: i for i, b in enumerate(BONES)}
H0 = _c['head']; PAR = _c['parent']; VP = _c['P']; VW4 = _c['w4']; VI4 = _c['idx4']
def h0(b): return H0[BI[b]]
X, Y, Z = np.eye(3)
SHMID0 = (h0('upperarm01.L')+h0('upperarm01.R'))/2
A0 = nz(SHMID0-h0('pelvis'))                       # rest torso axis
TORSO = float(np.linalg.norm(SHMID0-h0('pelvis')))
SHW = float(h0('upperarm01.L')[1]); HIPW = float(h0('upperleg01.L')[1])
UA = float(np.linalg.norm(h0('lowerarm01.L')-h0('upperarm01.L'))); FA = float(np.linalg.norm(h0('wrist.L')-h0('lowerarm01.L')))
TH = float(np.linalg.norm(h0('lowerleg01.L')-h0('upperleg01.L'))); SH = float(np.linalg.norm(h0('foot.L')-h0('lowerleg01.L')))
FOOT = 0.19; SOLE = float(h0('foot.L')[2])          # ankle height above the sole
NECK, HEADR = 0.07, 0.105
SPINE = ['spine05', 'spine04', 'spine03', 'spine02', 'spine01']
CHILD = {}
for i, p in enumerate(PAR):
    CHILD.setdefault(int(p), []).append(i)

REST = {}
for s in 'LR':
    sh, el, wr = h0(f'upperarm01.{s}'), h0(f'lowerarm01.{s}'), h0(f'wrist.{s}')
    u0, v0 = nz(el-sh), nz(wr-el)
    hh0 = nz(np.cross(u0, v0))
    mc = h0(f'finger3-1.{s}'); d0 = nz(mc-wr)
    k0 = nz(h0(f'finger5-1.{s}')-h0(f'finger2-1.{s}'))          # knuckle line index -> pinky
    n0 = nz(np.cross(d0, k0));
    if n0[2] > 0: n0 = -n0                                       # palm faces down in the rest pose
    grip0 = (wr+0.80*(mc-wr)+n0*0.024)-wr                        # palm grip point relative to wrist
    hip, kn, an = h0(f'upperleg01.{s}'), h0(f'lowerleg01.{s}'), h0(f'foot.{s}')
    REST[s] = dict(u0=u0, v0=v0, h0=hh0, d0=d0, k0=k0, n0=n0, grip0=grip0, fax=nz(np.cross(d0, n0)),
                   tu0=nz(kn-hip), tf0=nz(perp(X, nz(kn-hip))), su0=nz(an-kn), sf0=nz(perp(X, nz(an-kn))),
                   t0=nz(h0(f'finger1-2.{s}')-h0(f'finger1-1.{s}')))

def ik(root, target, la, lb, pole):
    root = np.asarray(root, float); v = np.asarray(target, float)-root; dist = np.linalg.norm(v)
    dist = max(min(dist, la+lb-1e-4), abs(la-lb)+1e-4)
    u = nz(v)
    ca = (la*la+dist*dist-lb*lb)/(2*la*dist); ca = max(-1, min(1, ca)); sa = math.sqrt(1-ca*ca)
    p = perp(pole, u)
    if np.linalg.norm(p) < 1e-6: p = perp(Z, u)
    p = nz(p)
    mid = root+la*(ca*u+sa*p)
    return mid, mid+nz(root+u*dist-mid)*lb

def fk(R, P):
    """bone head world positions from world rotations"""
    pos = np.zeros((len(BONES), 3)); pos[0] = P
    for i in range(1, len(BONES)):
        p = PAR[i]; pos[i] = pos[p]+R[p] @ (H0[i]-H0[p])
    return pos

def solve(pose):
    """pose keys: P (hip centre), t=(th,al) torso direction, yaw, curl (spine flexion deg), nod,
    hands: lh/rh palm grip targets + lep/rep elbow poles, or ua/fa (lua..) angle pairs,
    grip axis g/lg/rg (bar direction through the palm), gflip/lgflip/rgflip, fist (0..1 finger curl), wrist twist tw,
    feet: lf/rf ankle targets + lkp/rkp knee poles, or lkn/lan explicit, or th/sh_ angles; ft/lft/rft sole direction."""
    P = np.asarray(pose['P'], float)
    th, al = pose.get('t', (180, 0)); dt = np.asarray(d(th, al))
    Lp = nz(perp(Y, dt))
    Rp = align(A0, Y, dt, Lp)
    yaw, curl = pose.get('yaw', 0), pose.get('curl', 0)
    R = np.zeros((len(BONES), 3, 3)); R[:] = Rp
    for i, b in enumerate(SPINE):
        w = (i+1)/5
        R[BI[b]] = rot(dt, yaw*w) @ rot(Lp, curl*w) @ Rp
    Rc = R[BI['spine01']]
    cdt, cL = Rc @ A0, Rc @ Y; cf = np.cross(cL, cdt)
    Rh = rot(cL, pose.get('nod', 0)) @ Rc
    for b in ('neck01', 'neck02', 'neck03'): R[BI[b]] = rslerp(Rc, Rh, 0.5)
    R[BI['head']] = Rh
    pos = fk(R, P)
    J = {'P': Vector(P), 'dt': Vector(cdt), 'L': Vector(cL), 'f': Vector(cf)}
    J['S'] = Vector((pos[BI['upperarm01.L']]+pos[BI['upperarm01.R']])/2)
    J['head'] = Vector(pos[BI['head']]+Rh @ (Z*0.09))
    for side, k, s in ((1, 'l', 'L'), (-1, 'r', 'R')):
        r = REST[s]
        g = pose.get(k+'g', pose.get('g')); fist = pose.get(k+'fist', pose.get('fist', 0.25 if g is None else 1.0))
        tw_extra = pose.get(k+'tw', pose.get('tw', 0))
        clav = [BI[f'clavicle.{s}'], BI[f'shoulder01.{s}']]
        chain = [BI[f'upperarm01.{s}'], BI[f'upperarm02.{s}'], BI[f'lowerarm01.{s}'], BI[f'lowerarm02.{s}'], BI[f'wrist.{s}']]
        Rcl = Rc; vhat = None; Rhand = None
        for it in range(4):
            for b in clav: R[b] = Rcl
            pos = fk(R, P); sh = pos[chain[0]]
            if k+'h' in pose:
                tgt = np.asarray(pose[k+'h'], float); pole = np.asarray(pose.get(k+'ep', (0, 0, -1)), float)
                off = (Rhand @ r['grip0']) if Rhand is not None else nz(tgt-sh)*0.08
                el, wr = ik(sh, tgt-off, UA, FA, pole)
                afb = -perp(pole, nz(el-sh))
            else:
                ua = pose.get(k+'ua', pose.get('ua', (0, 0))); fa = pose.get(k+'fa', pose.get('fa', (0, 0)))
                el = sh+np.asarray(d(*ua, side))*UA; wr = el+np.asarray(d(*fa, side))*FA
                afb = perp(cf, nz(el-sh))
            u, v = nz(el-sh), nz(wr-el)
            hfb = nz(np.cross(u, afb)) if np.linalg.norm(afb) > 1e-6 else r['h0']
            hh = nz(np.cross(u, v)+0.06*hfb)
            Rua = align(r['u0'], r['h0'], u, hh)
            Rfa = align(r['v0'], r['h0'], v, hh)
            phi = 0.0
            if g is not None:
                gp = perp(np.asarray(g, float), v)
                if np.linalg.norm(gp) > 1e-3:
                    gp = nz(gp); kb = nz(perp(Rfa @ r['k0'], v))
                    c1, c2 = sangle(kb, gp, v), sangle(kb, -gp, v)
                    phi = c1 if abs(c1) <= abs(c2) else c2
                    pn = pose.get(k+'pn', pose.get('pn'))
                    if pn is not None:
                        n1 = rot(v, c1) @ Rfa @ r['n0']; n2 = rot(v, c2) @ Rfa @ r['n0']
                        phi = c1 if np.dot(n1, pn) >= np.dot(n2, pn) else c2
            phi += tw_extra*side
            Rhand = rot(v, phi) @ Rfa
            # clavicle follows arm elevation
            elev = math.asin(max(-1, min(1, float(np.dot(u, cdt)))))/D2R
            shrug = max(0.0, min(1.0, (elev+25)/115))*26
            Rcl = rot(cf, side*shrug) @ Rc
        swing = minrot(Rcl @ r['u0'], u) @ Rcl
        R[chain[0]] = rslerp(swing, Rua, 0.5); R[chain[1]] = Rua
        R[chain[2]] = rot(v, 0.25*phi) @ Rfa; R[chain[3]] = rot(v, 0.7*phi) @ Rfa; R[chain[4]] = Rhand
        for i in range(1, 5): R[BI[f'metacarpal{i}.{s}']] = Rhand
        cur = (62*fist, 78*fist, 45*fist)
        for fi in range(2, 6):
            a = 0
            for j in range(1, 4):
                a += cur[j-1]; R[BI[f'finger{fi}-{j}.{s}']] = Rhand @ rot(r['fax'], a)
        tax = nz(np.cross(r['t0'], r['n0']))
        for j, a in ((1, 22*fist), (2, 40*fist), (3, 62*fist)):
            R[BI[f'finger1-{j}.{s}']] = Rhand @ rot(tax, a)
        J[k+'sh'], J[k+'el'], J[k+'wr'] = Vector(sh), Vector(el), Vector(wr)
        J[k+'hand'] = Vector(wr+Rhand @ r['grip0']); J[k+'palm'] = Vector(Rhand @ r['n0'])
        # ---- legs
        hp = pos[BI[f'upperleg01.{s}']]
        fwp = np.asarray(pose.get(k+'kp', (1, 0, 0.3)), float)
        if k+'f' in pose:
            kn, an = ik(hp, pose[k+'f'], TH, SH, fwp)
        elif k+'kn' in pose:
            kn0 = np.asarray(pose[k+'kn'], float); an0 = np.asarray(pose[k+'an'], float)
            kn = hp+nz(kn0-hp)*TH; an = kn+nz(an0-kn0)*SH
            fwp = np.asarray(pose[k+'kp'], float) if k+'kp' in pose else Rp @ X
        else:
            tth = pose.get(k+'th', pose.get('th', (0, 0))); ssh = pose.get(k+'sh_', pose.get('sh_', (0, 0)))
            kn = hp+np.asarray(d(*tth, side))*TH; an = kn+np.asarray(d(*ssh, side))*SH
            fwp = Rp @ X
        u, v = nz(kn-hp), nz(an-kn)
        hfb = nz(np.cross(perp(fwp, u), u)) if np.linalg.norm(perp(fwp, u)) > 1e-6 else Y
        hh = nz(np.cross(u, v)+0.06*hfb)
        Rth = align(r['tu0'], r['tf0'], u, np.cross(u, hh)); Rsk = align(r['su0'], r['sf0'], v, np.cross(v, hh))
        swing = minrot(Rp @ r['tu0'], u) @ Rp
        R[BI[f'upperleg01.{s}']] = rslerp(swing, Rth, 0.5); R[BI[f'upperleg02.{s}']] = Rth
        R[BI[f'lowerleg01.{s}']] = Rsk; R[BI[f'lowerleg02.{s}']] = Rsk
        fd = pose.get(k+'ft', pose.get('ft', None)); fv = nz(fd) if fd is not None else X
        Rft = align(X, Y, fv, Y if abs(fv[1]) < 0.95 else hh)
        R[BI[f'foot.{s}']] = Rft; R[BI[f'toes.{s}']] = Rft
        J[k+'hip'], J[k+'kn'], J[k+'an'] = Vector(hp), Vector(kn), Vector(an)
        J[k+'toe'] = Vector(an+fv*FOOT); J[k+'sole'] = Vector(Rft @ (-Z))      # unit vector out of the sole
    J['_R'] = R; J['_pos'] = fk(R, P)
    return J

def skin(J):
    R, pos = J['_R'], J['_pos']
    out = np.zeros_like(VP)
    for k in range(4):
        b = VI4[:, k]
        out += VW4[:, k:k+1]*(np.einsum('nij,nj->ni', R[b], VP-H0[b])+pos[b])
    return out

# ---------------- machine primitives (recorded) ----------------
class Rec:
    def __init__(self): self.items = []
    def add(self, kind, mat, **kw): self.items.append(dict(kind=kind, mat=mat, **kw))
CUR = Rec()
def reset():
    global CUR
    CUR = Rec(); return CUR

def _seg(a, b, r):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return dict(a=a, b=b, r=float(r))
def tube(a, b, r, m='frame', verts=24): CUR.add('cyl', m, **_seg(a, b, r))
def box(c, size, m='frame', axes=((1, 0, 0), (0, 1, 0), (0, 0, 1)), bevel=0.15):
    ax = np.stack([nz(a) for a in axes], 1)
    CUR.add('box', m, c=np.asarray(c, float), ax=ax, size=np.asarray(size, float), bevel=bevel)
def disk(c, axis, r, w, m='plate'):
    c = np.asarray(c, float); a = nz(axis); CUR.add('cyl', m, **_seg(c-a*w/2, c+a*w/2, r))
def sphere(c, r, m='frame'): CUR.add('sph', m, c=np.asarray(c, float), r=float(r))

class Dyn:
    """moving parts: same calls every sample, keyed by name"""
    def __init__(self): self.o = {}
    def tube(self, k, a, b, r, m='frame'): self.o[k] = dict(kind='cyl', mat=m, **_seg(a, b, r))
    def box(self, k, c, axes, size, m='frame', bevel=0.15):
        self.o[k] = dict(kind='box', mat=m, c=np.asarray(c, float), ax=np.stack([nz(a) for a in axes], 1), size=np.asarray(size, float), bevel=bevel)
    def disk(self, k, c, axis, r, w, m='plate'):
        a = nz(axis); c = np.asarray(c, float); self.o[k] = dict(kind='cyl', mat=m, **_seg(c-a*w/2, c+a*w/2, r))
    def sph(self, k, c, r, m='frame'): self.o[k] = dict(kind='sph', mat=m, c=np.asarray(c, float), r=float(r))
    def barbell(self, k, hl, hr, half=1.0, plate_at=0.78, pr=0.225, plates=1):
        mid = (hl+hr)/2; ax = (hl-hr).normalized()
        self.tube(k+'bar', mid-ax*half, mid+ax*half, 0.014, 'steel')
        for sgn in (1, -1):
            for i in range(plates):
                self.disk(f'{k}p{sgn}{i}', mid+ax*sgn*(plate_at+i*0.05), ax, pr-i*0.04, 0.045)
            self.disk(f'{k}c{sgn}', mid+ax*sgn*(plate_at-0.045), ax, 0.035, 0.03, 'steel')
def DY(): return Dyn()

def prim_xform(p):
    """-> (pos, 3x3 rot, scale) for unit shapes: cyl radius 1 height 1 along local z; unit cube; unit sphere"""
    if p['kind'] == 'cyl':
        v = p['b']-p['a']; L = np.linalg.norm(v); z = v/L if L > 1e-9 else Z
        x = nz(perp(X if abs(z[0]) < 0.9 else Y, z)); Rm = np.stack([x, np.cross(z, x), z], 1)
        return (p['a']+p['b'])/2, Rm, np.array([p['r'], p['r'], max(L, 1e-4)])
    if p['kind'] == 'box':
        ax = p['ax'].copy(); ax[:, 0] = nz(ax[:, 0]); ax[:, 1] = nz(perp(ax[:, 1], ax[:, 0])); z = np.cross(ax[:, 0], ax[:, 1])
        if np.dot(z, p['ax'][:, 2]) < 0: z = -z; ax[:, 1] = -ax[:, 1]
        ax[:, 2] = z
        return p['c'], ax, p['size']
    return p['c'], np.eye(3), np.array([p['r']]*3)

def penetration(p, pts):
    """depth (m, >0 inside) of points inside primitive p"""
    c, Rm, sc = prim_xform(p)
    loc = (pts-c) @ Rm
    if p['kind'] == 'cyl':
        rad = np.linalg.norm(loc[:, :2], axis=1)
        return np.minimum(sc[0]-rad, sc[2]/2-np.abs(loc[:, 2]))
    if p['kind'] == 'box':
        return (sc/2-np.abs(loc)).min(1)
    return sc[0]-np.linalg.norm(loc, axis=1)

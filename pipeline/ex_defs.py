"""All 23 exercises: machine geometry + body pose as a function of s (0 = start/stretched, 1 = contracted)."""
import math
from scene import *

SEAT_DROP = 0.078          # seat top below the hip joint
FZ = SOLE+0.002            # ankle height with the foot flat on the floor

def seat(P, w=0.40, l=0.42, x=None):
    top = P[2]-SEAT_DROP; cx = P[0]+0.06 if x is None else x
    box((cx, 0, top-0.035), (l, w, 0.07), 'pad', bevel=0.5)
    tube((cx, 0, top-0.07), (cx, 0, 0.04), 0.035)
    box((cx, 0, 0.02), (0.55, 0.45, 0.04), 'frame', bevel=0.3)

def backpad(P, th, al=0, off=0.145, length=0.62, start=0.06, w=0.34):
    dt = d(th, al); L = V(0, 1, 0); f = L.cross(dt).normalized()
    c = Vector(P)+dt*(start+length/2)-f*off
    box(c, (0.075, w, length), 'pad', axes=(f, L, dt), bevel=0.5)
    b = Vector(P)+dt*(start+length*0.4)-f*(off+0.08)
    tube(b, (b.x-0.05, 0, 0.05), 0.03)

def side_handles(P, x=0.10, y=0.30, dz=0.0):
    for sg in (1, -1):
        tube((x, sg*y, P[2]-0.10+dz), (x, sg*y, P[2]-0.03+dz), 0.016, 'steel')
        tube((x-0.06, sg*y, P[2]-0.03+dz), (x+0.06, sg*y, P[2]-0.03+dz), 0.017, 'pad')
def hold_handles(pz, P, x=0.10, y=0.30, dz=0.0):
    for side, k in ((1, 'l'), (-1, 'r')):
        pz[k+'h'] = (x, side*y, P[2]-0.03+dz); pz[k+'ep'] = (-1, side*0.6, -0.2); pz[k+'pn'] = (0, -side, 0)
    pz['g'] = (1, 0, 0)

def feet_floor(pz, x=0.46, y=0.15, kp=(1, 0, 0.5)):
    for side, k in ((1, 'l'), (-1, 'r')):
        pz[k+'f'] = (x, side*y, FZ); pz[k+'kp'] = kp
    pz['ft'] = (1, 0, 0)

EX = {}
def ex(name, cam):
    def w(fn):
        spec = fn(); spec['cam'] = cam; EX[name] = spec; return fn
    return w

U45 = V(0.7071, 0, 0.7071); W45 = V(-0.7071, 0, 0.7071)

# ---------------- LEGS ----------------
def legpress_frame(P):
    backpad(P, 140, 180, off=0.145, length=0.66)
    box((0.03, 0, P.z-SEAT_DROP-0.035), (0.42, 0.42, 0.07), 'pad', bevel=0.5)
    box((0.25, 0, 0.12), (1.2, 0.5, 0.2), 'frame', bevel=0.2)
    for y in (0.40, -0.40):
        tube((0.15, y, 0.45), (1.35, y, 1.65), 0.035)
        tube((1.35, y, 1.65), (1.35, y, 0.02), 0.04)
    side_handles(P, x=0.06, y=0.31, dz=0.04)
def sled(D, c):
    """c = centre of the foot plate's front face"""
    D.box('sledpad', c+U45*0.01, (U45, V(0, 1, 0), W45), (0.02, 0.56, 0.46), 'pad', 0.3)
    D.box('sled', c+U45*0.045, (U45, V(0, 1, 0), W45), (0.05, 0.62, 0.52), 'frame', 0.2)
    for sg in (1, -1):
        hb = c+U45*0.18+W45*0.34+V(0, sg*0.36, 0)
        D.tube(f'horn{sg}', c+V(0, sg*0.3, 0)+U45*0.09, hb+V(0, sg*0.22, 0), 0.025, 'steel')
        D.disk(f'pl{sg}', hb+V(0, sg*0.1, 0), V(0, 1, 0), 0.225, 0.05)
        D.disk(f'pm{sg}', hb+V(0, sg*0.155, 0), V(0, 1, 0), 0.19, 0.05)

@ex('45° Leg Press', (-78, 12, 4.1, (0.5, 0, 0.95), 50))
def _():
    P = V(0, 0, 0.42)
    def build(): legpress_frame(P)
    def pose(s):
        dist = lerp(0.50, 0.835, s)
        pz = dict(P=P, t=(140, 180), ft=tuple(W45), nod=14)
        for side, k in ((1, 'l'), (-1, 'r')):
            hip = P+V(0, HIPW*side, 0)
            pz[k+'f'] = hip+U45*dist+V(0, side*0.05, 0); pz[k+'kp'] = (-0.2, side*0.22, 1)
        hold_handles(pz, P, x=0.06, y=0.31, dz=0.04)
        return pz
    def dyn(D, J, s):
        a = (J['lan']+J['ran'])/2
        sled(D, V(a.x, 0, a.z)+U45*(SOLE+0.004)+W45*0.075)
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Barbell Romanian Deadlift', (-72, 6, 4.3, (-0.08, 0, 0.92), 50))
def _():
    def build(): pass
    def pose(s):
        s = 1-s
        th = lerp(180, 110, s)
        P = lerp(V(0.0, 0, 0.905), V(-0.30, 0, 0.845), s)
        pz = dict(P=P, t=(th, 0), ft=(1, 0, 0), g=(0, 1, 0), pn=(-1, 0, 0), nod=lerp(0, -28, s))
        J0 = solve(dict(P=P, t=(th, 0)))
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'f'] = (0.0, side*0.12, FZ); pz[k+'kp'] = (1, side*0.1, 0)
            sh = J0[k+'sh']
            pz[k+'h'] = V(lerp(0.105, 0.085, s), sh.y+side*0.06, sh.z-0.585); pz[k+'ep'] = (-1, side, 0)
        return pz
    def dyn(D, J, s):
        D.barbell('bb', J['lhand'], J['rhand'], 1.05, 0.72, 0.225, 2)
    return dict(build=build, pose=pose, dyn=dyn)

def leg_machine(extend):
    P = V(0, 0, 0.56); KX = 0.415
    def build():
        seat(P, l=0.40, x=0.11)
        backpad(P, 188 if extend else 178, 0)
        side_handles(P, x=0.12, y=0.31)
        for y in (0.36, -0.36): tube((KX, y, 0.05), (KX, y, P.z), 0.04)
        if not extend:
            box((0.30, 0, P.z+0.124), (0.14, 0.44, 0.06), 'pad', bevel=0.5)
            tube((0.30, 0.22, P.z+0.124), (0.30, 0.36, P.z+0.124), 0.02); tube((0.30, 0.36, P.z+0.124), (KX, 0.36, P.z), 0.02)
    def pose(s):
        ang = lerp(6, 80, s) if extend else lerp(80, 2, s)
        pz = dict(P=P, t=(188, 0) if extend else (178, 0))
        for side, k in ((1, 'l'), (-1, 'r')):
            kn = P+V(TH, side*0.115-HIPW*side+HIPW*side, 0); kn = V(TH, side*0.12, P.z)
            pz[k+'kn'] = kn; pz[k+'an'] = kn+d(ang, 0)*SH; pz[k+'kp'] = (0, 0, 1)
            pz[k+'ft'] = tuple(d(ang+(82 if extend else 98), 0))
        hold_handles(pz, P, x=0.12, y=0.31)
        return pz
    def dyn(D, J, s):
        kn = (J['lkn']+J['rkn'])/2; an = (J['lan']+J['ran'])/2
        sd = (an-kn).normalized(); fw = V(0, 1, 0).cross(sd).normalized()      # shin "front" when the leg hangs
        roll = an-sd*0.075+fw*(-0.105 if extend else 0.105)
        D.tube('roll', roll+V(0, 0.25, 0), roll-V(0, 0.25, 0), 0.05, 'pad')
        piv = V(kn.x, 0.36, kn.z)
        D.tube('arm', piv, V(roll.x, 0.36, roll.z), 0.03)
        D.tube('rod', V(roll.x, 0.36, roll.z), V(roll.x, -0.25, roll.z), 0.018, 'steel')
        D.disk('pivd', piv, V(0, 1, 0), 0.07, 0.05, 'frame')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Seated Hamstring Curl', (-62, 12, 2.9, (0.3, 0, 0.55), 50))
def _(): return leg_machine(False)

@ex('Leg Extension', (-62, 12, 2.9, (0.3, 0, 0.55), 50))
def _(): return leg_machine(True)

@ex('45° Leg Press Calf Raise', (-80, 12, 3.3, (0.5, 0, 0.9), 50))
def _():
    P = V(0, 0, 0.42); BALL = 0.125        # ankle -> ball of foot along the sole
    def build(): legpress_frame(P)
    def pose(s):
        beta = lerp(-16, 30, s)            # ankle angle: heels dropped -> pushed up on the toes
        fv = W45*math.cos(beta*D2R)-U45*math.sin(beta*D2R)
        sn = U45*math.cos(beta*D2R)+W45*math.sin(beta*D2R)       # out of the sole
        ball_face = P+U45*0.93+W45*0.02                           # where the balls of the feet press (on the plate's low edge)
        pz = dict(P=P, t=(140, 180), ft=tuple(fv), nod=14)
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'f'] = ball_face+V(0, side*0.15, 0)-fv*BALL-sn*(SOLE-0.012); pz[k+'kp'] = (-0.2, side*0.2, 1)
        hold_handles(pz, P, x=0.06, y=0.31, dz=0.04)
        return pz
    def dyn(D, J, s):
        sled(D, P+U45*0.93+W45*(0.02-0.035+0.23))
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Seated Machine Hip Adduction', (-24, 24, 2.7, (0.25, 0, 0.6), 50))
def _():
    P = V(0, 0, 0.55)
    def build():
        seat(P); backpad(P, 185, 0); side_handles(P, x=0.06, y=0.33)
        box((0.6, 0, 0.12), (0.18, 0.7, 0.04), 'frame', bevel=0.2)
    def pose(s):
        al = lerp(40, 9, s)
        pz = dict(P=P, t=(185, 0))
        for side, k in ((1, 'l'), (-1, 'r')):
            hp = P+V(0, HIPW*side, 0)
            kn = hp+d(90, al, side)*TH
            pz[k+'kn'] = kn; pz[k+'an'] = kn+d(10, 0)*SH; pz[k+'ft'] = (1, 0, 0); pz[k+'kp'] = (0, 0, 1)
        hold_handles(pz, P, x=0.06, y=0.33)
        return pz
    def dyn(D, J, s):
        for k, sg in (('l', 1), ('r', -1)):
            kn = J[k+'kn']; dv = (kn-J[k+'hip']).normalized()
            inw = V(0, 0, 1).cross(dv).normalized()*(-sg)          # toward the midline, square to the thigh
            pad = kn-dv*0.06+inw*0.098
            D.box('pad'+k, pad, (dv, inw, V(0, 0, 1)), (0.22, 0.05, 0.15), 'pad', 0.5)
            piv = V(0.20, 0, 0.34)
            D.tube('arm'+k, piv, V(pad.x, pad.y, 0.34), 0.025)
            D.tube('up'+k, V(pad.x, pad.y, 0.34), V(pad.x, pad.y, pad.z-0.05), 0.022)
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Machine Crunch (With Overhead Handles)', (-66, 10, 2.6, (0.12, 0, 0.8), 50))
def _():
    P = V(0, 0, 0.52); piv = V(-0.27, 0, 0.72)
    def torso(s): return dict(P=P, t=(lerp(184, 172, s), 0), curl=lerp(0, 46, s))
    def build():
        seat(P)
        for y in (0.12, -0.12): tube((0.50, y, 0.04), (0.56, y, 0.22), 0.02)
        tube((0.56, 0.26, 0.22), (0.56, -0.26, 0.22), 0.05, 'pad')
        box((-0.30, 0, 0.6), (0.08, 0.5, 1.2), 'frame', bevel=0.1)
        box((-0.215, 0, 0.74), (0.06, 0.30, 0.36), 'pad', bevel=0.5)
    def hands(s):
        J0 = solve(torso(s))
        return [J0['S']+J0['dt']*0.13+J0['f']*0.08+J0['L']*side*0.20 for side in (1, -1)]
    def pose(s):
        pz = torso(s); pz.update(ft=(1, 0, 0), g=(0, 1, 0), pn=(1, 0, 0.3), nod=lerp(0, 10, s))
        hs = hands(s)
        for i, (side, k) in enumerate(((1, 'l'), (-1, 'r'))):
            pz[k+'f'] = (0.44, side*0.13, FZ); pz[k+'kp'] = (1, 0, 1)
            pz[k+'h'] = hs[i]; pz[k+'ep'] = (1, side*0.9, -0.6)
        return pz
    def dyn(D, J, s):
        for k, sg in (('l', 1), ('r', -1)):
            h = J[k+'hand']
            D.tube('arm'+k, V(piv.x, sg*0.32, piv.z), V(h.x, sg*0.32, h.z), 0.028)
            D.tube('hd'+k, V(h.x, sg*0.32, h.z), h-V(0, sg*0.06, 0), 0.018, 'pad')
            D.disk('cam'+k, V(piv.x, sg*0.32, piv.z), V(0, 1, 0), 0.07, 0.05, 'frame')
    return dict(build=build, pose=pose, dyn=dyn)

# ---------------- UPPER ----------------
@ex('Barbell Bench Press', (-48, 20, 3.6, (-0.1, 0, 0.62), 50))
def _():
    TOP = 0.46
    def build():
        box((-0.12, 0, TOP-0.04), (1.25, 0.29, 0.08), 'pad', bevel=0.4)
        tube((0.33, 0, TOP-0.08), (0.33, 0, 0.02), 0.035); tube((-0.55, 0, TOP-0.08), (-0.55, 0, 0.02), 0.035)
        box((-0.11, 0, 0.02), (1.3, 0.12, 0.04), 'frame', bevel=0.2)
        for y in (0.58, -0.58):
            tube((-0.50, y, 0.0), (-0.50, y, 1.22), 0.035)
            tube((-0.50, y, 1.10), (-0.42, y, 1.10), 0.02, 'steel'); tube((-0.42, y, 1.10), (-0.42, y, 1.15), 0.015, 'steel')
            box((-0.50, y, 0.01), (0.4, 0.08, 0.02), 'frame', bevel=0.3)
    def pose(s):
        P = V(0.20, 0, TOP+0.10)
        pz = dict(P=P, t=(91, 180), ft=(1, 0, 0), g=(0, 1, 0), pn=(1, 0, 0.2))
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'f'] = (0.60, side*0.26, FZ); pz[k+'kp'] = (0.3, side*0.45, 1)
            pz[k+'h'] = lerp(V(-0.165, side*0.36, 0.735), V(-0.265, side*0.36, 1.115), s); pz[k+'ep'] = (0.35, side*0.75, -1)
        return pz
    def dyn(D, J, s):
        D.barbell('bb', J['lhand'], J['rhand'], 1.05, 0.72, 0.225, 2)
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Neutral Grip Plate-Loaded Machine Row', (-118, 16, 3.2, (0.25, 0, 0.95), 50))
def _():
    P = V(0, 0, 0.55); piv = V(0.32, 0, 1.58); r = 0.70; LY = 0.37
    a0 = math.atan2(0.62-piv.x, piv.z-0.99); a1 = math.atan2(0.20-piv.x, piv.z-0.90)
    def build():
        seat(P, l=0.36)
        dt = d(170, 0); L = V(0, 1, 0); f = L.cross(dt).normalized()
        c = P+dt*0.36+f*0.175
        box(c, (0.07, 0.30, 0.40), 'pad', axes=(f, L, dt), bevel=0.5)
        tube(c+f*0.05, (0.46, 0, 0.30), 0.035); tube((0.46, 0, 0.30), (0.46, 0, 0.04), 0.035)
        for y in (0.45, -0.45): tube((piv.x, y, piv.z), (0.66, y, 0.02), 0.04)
        tube((piv.x, 0.45, piv.z), (piv.x, -0.45, piv.z), 0.04)
        box((0.4, 0, 0.02), (0.9, 1.0, 0.04), 'frame', bevel=0.2)
    def hand(s, side):
        a = lerp(a0, a1, s)
        return piv+V(math.sin(a)*r, side*lerp(0.22, 0.20, s), -math.cos(a)*r)
    def pose(s):
        pz = dict(P=P, t=(170, 0), g=(0, 0, 1))
        feet_floor(pz, 0.40, 0.17)
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'h'] = hand(s, side); pz[k+'ep'] = (-1, side*0.32, -0.75); pz[k+'pn'] = (0, -side, 0)
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            h = J[k+'hand']
            top = V(piv.x, side*LY, piv.z); end = V(h.x, side*LY, h.z+0.10)
            D.tube('lv'+k, top, end, 0.03)
            D.tube('cn'+k, end, V(h.x, h.y, h.z+0.10), 0.02)
            D.tube('gr'+k, V(h.x, h.y, h.z+0.10), V(h.x, h.y, h.z-0.08), 0.017, 'pad')
            mid = top.lerp(end, 0.55)
            D.tube('hn'+k, mid, mid+V(0, side*0.2, 0), 0.022, 'steel')
            D.disk('pl'+k, mid+V(0, side*0.13, 0), V(0, 1, 0), 0.16, 0.05)
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Overhand Grip Machine-Assisted Pull-Up', (-140, 10, 4.4, (0, 0, 1.45), 50))
def _():
    BAR = 2.25
    def build():
        for y in (0.62, -0.62):
            tube((-0.34, y, 0), (-0.34, y, 2.40), 0.045)
            box((-0.1, y, 0.02), (0.8, 0.1, 0.04), 'frame', bevel=0.3)
            tube((-0.34, y, BAR), (0.07, y*0.80, BAR), 0.03)
        tube((-0.34, 0.62, 2.40), (-0.34, -0.62, 2.40), 0.045)
        tube((0.07, 0.50, BAR), (0.07, -0.50, BAR), 0.017, 'pad')
    def pose(s):
        P = V(-0.03, 0, lerp(1.10, 1.50, s))
        pz = dict(P=P, t=(lerp(180, 170, s), 180), ft=(-0.3, 0, -1), g=(0, 1, 0), pn=(1, 0, 0), nod=lerp(0, -8, s))
        for side, k in ((1, 'l'), (-1, 'r')):
            hip = P+V(0, HIPW*side, 0)
            pz[k+'kn'] = hip+V(0.05, side*0.02, -TH); pz[k+'an'] = hip+V(0.05-SH, side*0.02, -TH+0.03); pz[k+'kp'] = (1, 0, 0)
            pz[k+'h'] = (0.07, side*0.40, BAR); pz[k+'ep'] = (-0.25, side*1, -0.5)
        return pz
    def dyn(D, J, s):
        kz = (J['lkn'].z+J['rkn'].z)/2; kx = (J['lkn'].x+J['ran'].x)/2
        D.box('kp', V(kx, 0, kz-0.085), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), (0.40, 0.42, 0.06), 'pad', 0.4)
        for y in (0.24, -0.24):
            D.tube('lv'+str(y), V(-0.34, y, 0.55), V(kx, y, kz-0.13), 0.03)
        D.tube('lx', V(-0.34, 0.62, 0.55), V(-0.34, -0.62, 0.55), 0.03)
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Pec Deck Fly', (-30, 22, 3.0, (0.18, 0, 1.0), 50))
def _():
    P = V(0, 0, 0.52)
    J0 = solve(dict(P=P, t=(182, 0))); S = J0['S']; R = 0.50; HZ = S.z-0.07; TOPZ = 1.62
    def piv(side): return V(S.x+0.0, side*0.25, 0)
    def hand(s, side):
        a = lerp(100, 4, s)*D2R; p = piv(side)
        return V(p.x+R*math.cos(a), p.y+side*R*math.sin(a)*0+side*R*math.sin(a) if False else p.y+side*R*math.sin(a), HZ)
    def build():
        seat(P); backpad(P, 182, 0, length=0.7)
        box((-0.32, 0, 0.82), (0.1, 0.3, 1.64), 'frame', bevel=0.1)
        tube((-0.32, 0.25, TOPZ), (-0.32, -0.25, TOPZ), 0.04)
        for sg in (1, -1): tube((-0.32, sg*0.25, TOPZ), (S.x, sg*0.25, TOPZ), 0.035)
    def pose(s):
        pz = dict(P=P, t=(182, 0), g=(0, 0, 1))
        feet_floor(pz, 0.44, 0.17)
        for side, k in ((1, 'l'), (-1, 'r')):
            p = piv(side); a = lerp(100, -24, s)*D2R
            pz[k+'h'] = V(p.x+R*math.cos(a), p.y+side*(R*math.sin(a)-0.0)-side*0.25*(1-math.sin(a))*0, HZ)
            pz[k+'ep'] = (-0.3, side*0.4, -1); pz[k+'pn'] = (0.7, -side, 0)
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            h = J[k+'hand']; p = piv(side)
            D.tube('ax'+k, V(p.x, p.y, TOPZ), V(p.x, p.y, TOPZ-0.12), 0.03)
            D.tube('arm'+k, V(p.x, p.y, TOPZ-0.10), V(h.x, h.y, TOPZ-0.10), 0.026)
            D.tube('dn'+k, V(h.x, h.y, TOPZ-0.10), V(h.x, h.y, h.z-0.09), 0.018, 'pad')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Plate-Loaded Machine Pullover', (-62, 12, 3.0, (0.05, 0, 1.1), 50))
def _():
    P = V(0, 0, 0.50)
    J0 = solve(dict(P=P, t=(184, 0))); S = J0['S']; AX = 0.44
    def build():
        seat(P); backpad(P, 184, 0, length=0.60)
        for sg in (1, -1):
            disk((S.x, sg*AX, S.z), (0, 1, 0), 0.09, 0.06, 'frame')
            tube((S.x, sg*AX, S.z), (S.x-0.12, sg*AX, 0.03), 0.04)
        box((S.x-0.05, 0, 0.02), (0.7, 1.0, 0.04), 'frame', bevel=0.2)
    def pose(s):
        up = lerp(196, 28, s)
        pz = dict(P=P, t=(184, 0), ua=(up, 0), fa=(up+92, 0), g=(0, 1, 0), nod=4)
        feet_floor(pz, 0.44, 0.16)
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            el = J[k+'el']; ua = (el-J[k+'sh']).normalized(); fa = (J[k+'wr']-el).normalized()
            back = (ua.cross(V(0, 1, 0))).normalized()
            if back.dot(fa) > 0: back = -back                      # the pad sits behind the elbow (opposite the forearm)
            pc = el-ua*0.03+back*0.105
            D.tube('pd'+k, pc-V(0, 0.07, 0), pc+V(0, 0.07, 0), 0.05, 'pad')
            D.tube('ar'+k, V(S.x, side*AX, S.z), V(pc.x, side*AX, pc.z), 0.03)
            D.tube('ax'+k, V(pc.x, side*AX, pc.z), pc+V(0, side*0.07, 0), 0.02)
            hand = J[k+'hand']
            D.tube('hl'+k, V(pc.x, side*AX, pc.z), V(hand.x, side*AX, hand.z), 0.022)
        hl, hr = J['lhand'], J['rhand']
        D.tube('bar', V(hl.x, AX, hl.z), V(hr.x, -AX, hr.z), 0.016, 'steel')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Machine Upper Torso Rotation (With Arm Or Shoulder Pads)', (-22, 28, 2.7, (0.05, 0, 0.95), 50))
def _():
    P = V(0, 0, 0.50); TOPZ = 1.60
    def build():
        seat(P, l=0.40)
        box((-0.30, 0, 0.82), (0.08, 0.16, 1.64), 'frame', bevel=0.1)
        tube((-0.30, 0, TOPZ), (0.0, 0, TOPZ), 0.035)
        for y in (0.20, -0.20):                                        # knee pads keep the hips square
            box((0.36, y*1.55, P.z-0.01), (0.20, 0.05, 0.14), 'pad', bevel=0.5)
            tube((0.36, y*1.55, P.z-0.07), (0.36, y*1.55, 0.04), 0.025)
    def pose(s):
        yaw = lerp(-38, 38, s)
        J0 = solve(dict(P=P, t=(180, 0), yaw=yaw))
        pz = dict(P=P, t=(180, 0), yaw=yaw, g=tuple(J0['L']), pn=(0, 0, -1))
        feet_floor(pz, 0.42, 0.15)
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'h'] = J0['S']+J0['f']*0.36-J0['dt']*0.07+J0['L']*side*0.09; pz[k+'ep'] = tuple(-J0['dt']+J0['L']*side*0.9)
        return pz
    def dyn(D, J, s):
        f, L, S = J['f'], J['L'], J['S']
        D.tube('rot', V(0, 0, TOPZ), V(0, 0, TOPZ-0.10), 0.035)
        D.tube('yoke', V(0, 0, TOPZ-0.10)+L*0.33, V(0, 0, TOPZ-0.10)-L*0.33, 0.028)
        for sg in (1, -1):
            c = V(0, 0, S.z-0.02)+L*sg*0.33+f*0.02
            D.tube('dn'+str(sg), V(0, 0, TOPZ-0.10)+L*sg*0.33, c+V(0, 0, 0.13), 0.022)
            D.box('pad'+str(sg), c+L*sg*0.014, (f, L, V(0, 0, 1)), (0.16, 0.05, 0.24), 'pad', 0.5)
            D.tube('fw'+str(sg), c+V(0, 0, -0.10), c+V(0, 0, -0.10)+f*0.38-L*sg*0.20, 0.02)
        hc = (J['lhand']+J['rhand'])/2
        D.tube('hb', hc+L*0.17, hc-L*0.17, 0.017, 'pad')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Plate-Loaded Incline Chest Press', (-56, 14, 3.1, (0.0, 0, 0.9), 50))
def _():
    P = V(0, 0, 0.50); piv = V(0.62, 0, 0.50); LY = 0.45
    A = V(-0.165, 0, 0.99); B = V(0.085, 0, 1.345)
    r = (A-piv).length
    a0 = math.atan2(A.z-piv.z, A.x-piv.x); a1 = math.atan2(B.z-piv.z, B.x-piv.x)
    def hand(s, side):
        a = lerp(a0, a1, s)
        return V(piv.x+r*math.cos(a), side*lerp(0.30, 0.25, s), piv.z+r*math.sin(a))
    def build():
        backpad(P, 135, 180, length=0.72)
        box((0.04, 0, P.z-SEAT_DROP-0.055), (0.40, 0.40, 0.07), 'pad', bevel=0.5)
        tube((0.04, 0, P.z-SEAT_DROP-0.09), (0.04, 0, 0.03), 0.035)
        box((0.2, 0, 0.02), (1.4, 1.0, 0.04), 'frame', bevel=0.2)
        for y in (LY, -LY):
            tube((piv.x, y, piv.z), (piv.x, y, 0.03), 0.045)
            disk((piv.x, y, piv.z), (0, 1, 0), 0.07, 0.07, 'frame')
    def pose(s):
        pz = dict(P=P, t=(135, 180), g=(0, 1, 0), pn=(1, 0, 0.6), nod=10)
        feet_floor(pz, 0.44, 0.20, (0.5, 0, 1))
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'kp'] = (0.5, side*0.25, 1)
            pz[k+'h'] = hand(s, side); pz[k+'ep'] = (-0.25, side*0.8, -1)
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            h = J[k+'hand']; pv = V(piv.x, side*LY, piv.z); e = V(h.x, side*LY, h.z)
            D.tube('lv'+k, pv, e, 0.035)
            D.tube('gr'+k, e, V(h.x, h.y-side*0.07, h.z), 0.019, 'pad')
            m = pv.lerp(e, 0.5)
            D.tube('hn'+k, m, m+V(0, side*0.2, 0), 0.022, 'steel')
            D.disk('pl'+k, m+V(0, side*0.12, 0), V(0, 1, 0), 0.2, 0.05)
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Neutral Grip Cable Row', (-62, 12, 3.4, (0.45, 0, 0.62), 50))
def _():
    TOP = 0.40; P = V(0, 0, TOP+0.106); pul = V(1.12, 0, 0.62)
    n = V(0.94, 0, 0.34).normalized(); up = V(-0.34, 0, 0.94).normalized()
    pc = V(0.90, 0, 0.36)                                               # foot plate front-face centre
    def build():
        box((0.0, 0, TOP-0.04), (0.62, 0.30, 0.08), 'pad', bevel=0.4)
        box((0.25, 0, 0.18), (1.4, 0.12, 0.3), 'frame', bevel=0.15)
        box(pc+n*0.03, (0.06, 0.52, 0.36), 'frame', axes=(n, (0, 1, 0), up), bevel=0.2)
        box((1.28, 0, 0.95), (0.14, 0.5, 1.9), 'frame', bevel=0.1)
        disk(pul, (0, 1, 0), 0.05, 0.04, 'steel'); tube(pul, (1.28, 0, pul.z), 0.02)
    def pose(s):
        th = lerp(158, 182, s)
        J0 = solve(dict(P=P, t=(th, 0)))
        S = J0['S']
        hc = lerp(V(0.66, 0, pul.z+0.02), V(P.x+0.215, 0, P.z+0.19), s)
        pz = dict(P=P, t=(th, 0), ft=tuple(up), g=(0.3, 0, 1), nod=lerp(-10, 0, s))
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'f'] = pc+V(0, side*0.14, 0)-n*(SOLE+0.003)-up*0.07; pz[k+'kp'] = (0.2, side*0.25, 1)
            pz[k+'h'] = hc+V(0, side*0.075, 0); pz[k+'ep'] = (-1, side*0.3, -0.7); pz[k+'pn'] = (0, -side, 0)
        return pz
    def dyn(D, J, s):
        hc = (J['lhand']+J['rhand'])/2; ring = hc+V(0.13, 0, 0.0)
        for k in 'lr':
            h = J[k+'hand']; ax = V(0.3, 0, 1).normalized()
            D.tube('gr'+k, h+ax*0.06, h-ax*0.06, 0.016, 'pad')
            D.tube('va'+k, h+ax*0.06, ring, 0.008, 'steel'); D.tube('vb'+k, h-ax*0.06, ring, 0.008, 'steel')
        D.tube('cb', ring, pul+V(-0.05, 0, 0), 0.006, 'cable')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Seated Machine Lateral Raise', (-34, 14, 2.9, (0.0, 0, 1.0), 50))
def _():
    P = V(0, 0, 0.52)
    J0 = solve(dict(P=P, t=(180, 0))); S = J0['S']; PX = S.x-0.17
    def build():
        seat(P)
        box((0.215, 0, 0.98), (0.07, 0.26, 0.34), 'pad', bevel=0.5)
        tube((0.26, 0, 0.90), (0.34, 0, 0.04), 0.035)
        box((PX-0.10, 0, 0.66), (0.1, 0.3, 1.32), 'frame', bevel=0.1)
        for sg in (1, -1): disk((PX-0.03, sg*0.21, S.z+0.01), (1, 0, 0), 0.06, 0.06, 'frame')
    def pose(s):
        up = lerp(16, 86, s)
        pz = dict(P=P, t=(180, 0), ua=(up, 86), g=(0, 0, 1))
        feet_floor(pz, 0.44, 0.15)
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'fa'] = (88, 6); pz[k+'pn'] = (0, -side, 0)
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            sh, el = J[k+'sh'], J[k+'el']; ov = (el-sh).normalized()
            upn = V(1, 0, 0).cross(ov)*side                               # outward/up side of the upper arm
            if upn.z < 0 and abs(upn.z) > abs(upn.y): upn = -upn
            pc = sh.lerp(el, 0.80)+upn.normalized()*0.105
            D.tube('pd'+k, pc-V(0.07, 0, 0), pc+V(0.07, 0, 0), 0.045, 'pad')
            piv = V(PX, side*0.21, S.z+0.01); e = piv+(pc-V(pc.x, piv.y, piv.z)).normalized()*((pc-V(pc.x, piv.y, piv.z)).length)
            D.tube('ar'+k, piv, V(PX, pc.y, pc.z), 0.028)
            D.tube('ax'+k, V(PX, pc.y, pc.z), pc-V(0.07, 0, 0), 0.02)
            h = J[k+'hand']
            D.tube('gr'+k, h+V(0, 0, 0.06), h-V(0, 0, 0.07), 0.016, 'pad')
            D.tube('gs'+k, h-V(0, 0, 0.07), pc+V(0.07, 0, 0)-V(0, 0, 0.0), 0.012, 'steel')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Low-To-High Cable Fly', (-28, 8, 4.4, (0.1, 0, 1.1), 50))
def _():
    P = V(0.05, 0, 0.90)
    def build():
        for sg in (1, -1):
            box((-0.34, sg*1.10, 1.1), (0.16, 0.12, 2.2), 'frame', bevel=0.1)
            disk((-0.26, sg*1.02, 0.30), (1, 0, 0), 0.05, 0.04, 'steel')
        tube((-0.34, 1.10, 2.16), (-0.34, -1.10, 2.16), 0.04)
    def pose(s):
        th = lerp(34, 100, s); al = lerp(72, -10, s)
        pz = dict(P=P, t=(174, 0), ua=(th, al), fa=(th+14, al-16), ft=(1, 0, 0), pn=(0.6, 0, 1), nod=-4)
        pz['lf'] = (0.22, 0.13, FZ); pz['rf'] = (-0.20, -0.13, FZ); pz['lkp'] = (1, 0, 0.2); pz['rkp'] = (1, 0, 0)
        for side, k in ((1, 'l'), (-1, 'r')):
            fa = d(th+14, al-16, side); pz[k+'g'] = tuple(V(0, side, 0.25).cross(fa).cross(fa))
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            h = J[k+'hand']; fa = (J[k+'wr']-J[k+'el']).normalized()
            ax = Vector(perp(V(0, side, 0.25), fa)).normalized()
            D.tube('gr'+k, h+ax*0.06, h-ax*0.06, 0.016, 'pad')
            ring = h-J[k+'palm']*0.0+(V(-0.26, side*1.02, 0.30)-h).normalized()*0.09
            D.tube('s1'+k, h+ax*0.06, ring, 0.006, 'steel'); D.tube('s2'+k, h-ax*0.06, ring, 0.006, 'steel')
            D.tube('cb'+k, ring, V(-0.26, side*1.02, 0.30), 0.006, 'cable')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Plate-Loaded Machine Shoulder Press', (-52, 12, 3.0, (-0.12, 0, 1.15), 50))
def _():
    P = V(0, 0, 0.50)
    J0 = solve(dict(P=P, t=(184, 0))); S = J0['S']; LY = 0.46
    A = V(S.x+0.11, 0, S.z+0.03); B = V(S.x+0.10, 0, S.z+0.55)
    piv = V(-0.74, 0, (A.z+B.z)/2+0.05)
    r = (A-piv).length
    a0 = math.atan2(A.z-piv.z, A.x-piv.x); a1 = math.atan2(B.z-piv.z, B.x-piv.x)
    def hand(s, side):
        a = lerp(a0, a1, s)
        return V(piv.x+r*math.cos(a), side*lerp(0.31, 0.25, s), piv.z+r*math.sin(a))
    def build():
        seat(P); backpad(P, 184, 0, length=0.66)
        for y in (LY, -LY):
            tube((piv.x, y, piv.z), (piv.x, y, 0.03), 0.045)
            disk((piv.x, y, piv.z), (0, 1, 0), 0.07, 0.07, 'frame')
        box((-0.3, 0, 0.02), (1.1, 1.0, 0.04), 'frame', bevel=0.2)
    def pose(s):
        pz = dict(P=P, t=(184, 0), g=(0, 1, 0), pn=(1, 0, 0))
        feet_floor(pz, 0.44, 0.17)
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'h'] = hand(s, side); pz[k+'ep'] = (0.25, side*1, -0.9)
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            h = J[k+'hand']; pv = V(piv.x, side*LY, piv.z); e = V(h.x, side*LY, h.z)
            D.tube('lv'+k, pv, e, 0.035)
            D.tube('gr'+k, e, V(h.x, h.y-side*0.07, h.z), 0.019, 'pad')
            m = pv.lerp(e, 0.3)
            D.tube('hn'+k, m, m+V(0, side*0.2, 0), 0.022, 'steel')
            D.disk('pl'+k, m+V(0, side*0.12, 0), V(0, 1, 0), 0.2, 0.05)
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Single Arm Machine Rear Delt Fly', (-150, 24, 3.0, (0.15, 0, 1.0), 50))
def _():
    P = V(0, 0, 0.55)
    J0 = solve(dict(P=P, t=(178, 0))); S = J0['S']; R = 0.50; TOPZ = 1.62; HZ = S.z-0.04
    def build():
        seat(P)
        dt = d(178, 0); L = V(0, 1, 0); f = L.cross(dt).normalized()
        c = P+dt*0.38+f*0.175
        box(c, (0.07, 0.30, 0.40), 'pad', axes=(f, L, dt), bevel=0.5)
        tube(c+f*0.04, (0.34, 0, 0.35), 0.035); tube((0.34, 0, 0.35), (0.34, 0, 0.03), 0.035)
        box((0.66, 0, 0.82), (0.1, 0.3, 1.64), 'frame', bevel=0.1)
        tube((0.66, 0.25, TOPZ), (0.66, -0.25, TOPZ), 0.04)
        for sg in (1, -1): tube((0.66, sg*0.25, TOPZ), (S.x, sg*0.25, TOPZ), 0.035)
    def hand(s, side, work):
        a = (lerp(4, 98, s) if work else 4)*D2R
        return V(S.x+R*math.cos(a), side*(0.25+R*math.sin(a)), HZ)
    def pose(s):
        pz = dict(P=P, t=(178, 0), g=(0, 0, 1))
        feet_floor(pz, 0.40, 0.17)
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'h'] = hand(s, side, side < 0); pz[k+'ep'] = (-0.2, side*0.5, 1); pz[k+'pn'] = (0.7, -side, 0)
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            h = J[k+'hand']; p = V(S.x, side*0.25, 0)
            D.tube('ax'+k, V(p.x, p.y, TOPZ), V(p.x, p.y, TOPZ-0.12), 0.03)
            D.tube('arm'+k, V(p.x, p.y, TOPZ-0.10), V(h.x, h.y, TOPZ-0.10), 0.026)
            D.tube('dn'+k, V(h.x, h.y, TOPZ-0.10), V(h.x, h.y, h.z-0.09), 0.018, 'pad')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Cable Straight Bar Overhead Triceps Extension', (-76, 8, 3.1, (-0.2, 0, 1.2), 50))
def _():
    P = V(0, 0, 0.88); pul = V(-0.95, 0, 1.30)
    def build():
        box((-1.08, 0, 1.1), (0.16, 0.5, 2.2), 'frame', bevel=0.1)
        disk(pul, (0, 1, 0), 0.05, 0.04, 'steel'); tube(pul, (-1.08, 0, pul.z), 0.02)
    def pose(s):
        fo = lerp(306, 150, s)
        pz = dict(P=P, t=(152, 0), ua=(148, 9), fa=(fo, 5), g=(0, 1, 0), ft=(1, 0, 0), nod=-14)
        pz['pn'] = tuple(d(fo+90, 0))
        pz['lf'] = (-0.30, 0.12, FZ+0.02); pz['rf'] = (0.32, -0.12, FZ); pz['lft'] = (1, 0, -0.25)
        pz['lkp'] = (1, 0, 0); pz['rkp'] = (1, 0, 0)
        return pz
    def dyn(D, J, s):
        hc = (J['lhand']+J['rhand'])/2
        D.tube('bar', hc+V(0, 0.24, 0), hc-V(0, 0.24, 0), 0.014, 'steel')
        D.tube('cb', hc, pul+V(0.03, 0, 0.03), 0.006, 'cable')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Cable Straight Bar Triceps Pushdown', (-66, 8, 3.4, (0.2, 0, 1.2), 50))
def _():
    P = V(0, 0, 0.90); pul = V(0.50, 0, 2.12)
    def build():
        box((0.66, 0, 1.1), (0.16, 0.5, 2.25), 'frame', bevel=0.1)
        disk(pul, (0, 1, 0), 0.05, 0.04, 'steel'); tube(pul, (0.66, 0, pul.z), 0.02)
    def pose(s):
        fo = lerp(118, 10, s)
        pz = dict(P=P, t=(170, 0), ua=(8, 40), fa=(fo, 4), g=(0, 1, 0), pn=tuple(d(fo-90, 0)), ft=(1, 0, 0), nod=-10)
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'f'] = (0.0, side*0.14, FZ); pz[k+'kp'] = (1, 0, 0)
        return pz
    def dyn(D, J, s):
        hc = (J['lhand']+J['rhand'])/2
        D.tube('bar', hc+V(0, 0.26, 0), hc-V(0, 0.26, 0), 0.014, 'steel')
        D.tube('cb', hc, pul-V(0.03, 0, 0.03), 0.006, 'cable')
    return dict(build=build, pose=pose, dyn=dyn)

@ex('EZ Bar Preacher Curl', (-58, 14, 2.7, (0.25, 0, 0.9), 50))
def _():
    P = V(0, 0, 0.55); UAA = (66, 10)
    T = dict(P=P, t=(170, 0))
    J0 = solve(dict(T, ua=UAA))
    def build():
        seat(P, l=0.36)
        el = (J0['rel']+J0['lel'])/2; sh = (J0['rsh']+J0['lsh'])/2; ua = (el-sh).normalized()
        nrm = V(0, 1, 0).cross(ua).normalized()
        if nrm.z > 0: nrm = -nrm                                    # under the arms
        c = sh.lerp(el, 1.0)+nrm*0.098
        box(c, (0.20, 0.52, 0.08), 'pad', axes=(ua, V(0, 1, 0), nrm), bevel=0.5)
        tube(c+nrm*0.04, (c.x+0.16, 0, 0.30), 0.04); tube((c.x+0.16, 0, 0.30), (c.x+0.16, 0, 0.03), 0.04)
        box((0.2, 0, 0.02), (0.8, 0.5, 0.04), 'frame', bevel=0.2)
    def pose(s):
        fo = lerp(70, 168, s)
        pz = dict(T, ua=UAA, fa=(fo, 3), g=(0, 1, 0), pn=tuple(d(fo+90, 0)), nod=-8)
        feet_floor(pz, 0.34, 0.19)
        return pz
    def dyn(D, J, s):
        D.barbell('ez', J['lhand'], J['rhand'], 0.60, 0.48, 0.13, 1)
    return dict(build=build, pose=pose, dyn=dyn)

@ex('Incline Hammer Curl', (-58, 12, 2.9, (-0.12, 0, 0.85), 50))
def _():
    P = V(0, 0, 0.52)
    def build():
        backpad(P, 140, 180, length=0.74, w=0.30)
        box((0.04, 0, P.z-SEAT_DROP-0.055), (0.40, 0.34, 0.07), 'pad', bevel=0.5)
        tube((0.04, 0, P.z-SEAT_DROP-0.09), (0.04, 0, 0.03), 0.035)
        box((-0.2, 0, 0.02), (1.1, 0.5, 0.04), 'frame', bevel=0.2)
    def pose(s):
        fo = lerp(4, 140, s)
        pz = dict(P=P, t=(140, 180), nod=12)
        feet_floor(pz, 0.46, 0.17)
        for side, k in ((1, 'l'), (-1, 'r')):
            pz[k+'ua'] = (9, 90); pz[k+'fa'] = (fo, 6)
            pz[k+'g'] = tuple(V(0, 1, 0).cross(d(fo, 6, side))); pz[k+'pn'] = (0, -side, 0)
        return pz
    def dyn(D, J, s):
        for side, k in ((1, 'l'), (-1, 'r')):
            fa = (J[k+'wr']-J[k+'el']).normalized()
            a = V(0, 1, 0).cross(fa).normalized(); c = J[k+'hand']; hl = 0.065
            D.tube('h'+k, c-a*hl, c+a*hl, 0.015, 'steel')
            D.disk('d1'+k, c-a*(hl+0.03), a, 0.055, 0.06); D.disk('d2'+k, c+a*(hl+0.03), a, 0.055, 0.06)
    return dict(build=build, pose=pose, dyn=dyn)

"""Bake every exercise: pose samples -> bone rotations + machine parts, run clipping checks, write web files."""
import sys, json, struct, os
import numpy as np
from scipy.spatial.transform import Rotation as Rn
import scene as S
from ex_defs import EX
OUT = sys.argv[1] if len(sys.argv) > 1 else S.HERE+'/out/ex'
only = sys.argv[2:] 
os.makedirs(OUT, exist_ok=True)
N = 25
C = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)
HANDB = np.array([any(t in b for t in ('wrist', 'metacarpal', 'finger')) for b in S.BONES])
DOM = S.VI4[:, 0]; NOTHAND = ~HANDB[DOM]
def q3(R): return Rn.from_matrix(C @ R @ C.T).as_quat()
def px(p):
    c, R, sc = S.prim_xform(p)
    return np.concatenate([C @ c, q3(R), sc[[1, 2, 0]]])
names = list(EX)
MUS = [[['quads', 'glutes'], ['adductors', 'hamstrings']], [['hamstrings', 'glutes'], ['lower_back', 'forearms']], [['hamstrings'], ['calves']], [['quads'], []], [['calves'], []], [['adductors'], []],
       [['abs'], ['obliques']], [['chest'], ['front_delt', 'triceps']], [['lats', 'upper_back'], ['rear_delt', 'biceps', 'traps']], [['lats'], ['biceps', 'upper_back', 'forearms']], [['chest'], ['front_delt']],
       [['lats'], ['triceps']], [['obliques'], ['abs']], [['chest', 'front_delt'], ['triceps']], [['upper_back', 'lats'], ['biceps', 'rear_delt', 'traps']], [['side_delt'], ['traps']], [['chest'], ['front_delt']],
       [['front_delt', 'side_delt'], ['triceps', 'traps']], [['rear_delt'], ['upper_back', 'traps']], [['triceps'], []], [['triceps'], []], [['biceps'], ['forearms']], [['biceps', 'forearms'], []]]
report = {}
for ei, name in enumerate(names):
    if only and str(ei) not in only: continue
    ex = EX[name]
    rec = S.reset(); ex['build'](); static = rec.items
    D = S.DY()
    root = []; quats = []; dyn = []; keys = None; worst = {}; bpts = []; mpts = []
    for i in range(N):
        s = i/(N-1)
        J = S.solve(ex['pose'](s))
        if 'dyn' in ex: ex['dyn'](D, J, s)
        if keys is None: keys = list(D.o)
        R = J['_R']; root.append(C @ J['_pos'][0])
        Q = []
        for b in range(len(S.BONES)):
            p = S.PAR[b]
            Rl = R[b] if p < 0 else R[p].T @ R[b]
            Q.append(Rn.from_matrix(C @ Rl @ C.T).as_quat())
        quats.append(Q)
        dyn.append([px(D.o[k]) for k in keys])
        # clipping check
        pts = S.skin(J)
        if i in (0, N//2, N-1):
            bpts.append(pts[::15])
            for p in static+[D.o[k] for k in keys]:
                c, Rm, sc = S.prim_xform(p)
                h = sc/2 if p['kind'] == 'box' else (np.array([sc[0], sc[0], sc[2]/2]) if p['kind'] == 'cyl' else sc)
                mpts.append(c+(np.array([[a, b, cc] for a in (-1, 1) for b in (-1, 1) for cc in (-1, 1)])*h) @ Rm.T)
        for lab, p in [('s%d' % j, p) for j, p in enumerate(static)]+[(k, D.o[k]) for k in keys]:
            if p['mat'] == 'cable': continue
            dep = S.penetration(p, pts)
            if p.get('grip'): dep = np.where(NOTHAND, dep, -1)
            dep = np.where(NOTHAND, dep, dep-0.03)
            j = int(dep.argmax()); dmax = float(dep[j])
            if dmax > worst.get(lab, (0,))[0]: worst[lab] = (dmax, S.BONES[DOM[j]], i, p['kind'], p['mat'])
        if pts[:, 2].min() < -0.02: worst['floor'] = (-float(pts[:, 2].min()), S.BONES[DOM[int(pts[:, 2].argmin())]], i, 'floor', '')
    quats = np.array(quats)
    for i in range(1, N):      # keep quaternion signs continuous
        flip = (quats[i]*quats[i-1]).sum(1) < 0; quats[i][flip] *= -1
    bad = {k: v for k, v in worst.items() if v[0] > 0.02}
    report[name] = bad
    print(f'{ei:02d} {name}: ' + ('OK' if not bad else ' | '.join(f'{k} {v[0]*100:.1f}cm {v[1]} @{v[2]} {v[3]}/{v[4]}' for k, v in sorted(bad.items(), key=lambda kv: -kv[1][0]))))
    bp = np.concatenate(bpts); lo, hi = bp.min(0)-0.12, bp.max(0)+0.12
    if mpts:
        mp = np.concatenate(mpts); lo = np.minimum(lo, np.maximum(mp.min(0), lo-0.35)); hi = np.maximum(hi, np.minimum(mp.max(0), hi+0.35))
    lo[2] = max(lo[2], 0.0)
    allp = np.concatenate([bp]+([np.clip(mp, lo, hi)] if mpts else []))
    rs = np.random.RandomState(1); fitp = allp[rs.choice(len(allp), min(160, len(allp)), replace=False)]
    meta = dict(name=name, box=[np.round(C @ lo, 3).tolist(), np.round(C @ hi, 3).tolist()], pts=np.round(fitp @ C.T, 2).ravel().tolist(), n=N, cam=[ex['cam'][0], ex['cam'][1], ex['cam'][2], list(C @ np.array(ex['cam'][3], float)), ex['cam'][4]],
                mus=MUS[ei],
                static=[dict(k=p['kind'], m=p['mat'], b=p.get('bevel', 0), x=np.round(px(p), 4).tolist()) for p in static],
                dyn=[dict(k=D.o[k]['kind'], m=D.o[k]['mat'], b=D.o[k].get('bevel', 0)) for k in (keys or [])])
    js = json.dumps(meta, separators=(',', ':')).encode(); js += b' '*((4-len(js) % 4) % 4)
    data = np.concatenate([np.array(root).ravel(), quats.ravel(), np.array(dyn).ravel() if keys else np.zeros(0)]).astype('<f4')
    open(f'{OUT}/{ei:02d}.bin', 'wb').write(struct.pack('<I', len(js))+js+data.tobytes())
json.dump({k: {a: [round(b[0], 3), b[1], b[2]] for a, b in v.items()} for k, v in report.items()}, open(S.HERE+'/out/clip_report.json', 'w'), indent=1)

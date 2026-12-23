"""derive_seam_class_g1c.py (batch G1c): classify the seam vertices of the request at 2120 from the PINNED earthworks rasters (offline, read only). Derived from derive_seam_class.py.
Per vertex: alpha and height of the EARLIER-applied case (P5-07 v3d, 1010/1011; keys '8f','8c' keep the verdict code of the G1 batch) and the LATER-applied case (P5-06, 1012/1013; keys '7f','7c'),
class alpha1 / partial / untouched as in G1, PLUS oldA = max alpha of the SAVED P5-07 run_v2 rasters at the vertex: the live pre-apply read of a vertex includes the OLD P5-07 patch
(the case is replaced), so it is a valid pre-patch baseline only where oldA == 0 (baseline_valid).
  python -I -B derive_seam_class_g1c.py <run_dir>
"""
import hashlib, json, sys
from pathlib import Path
import numpy as np
import os
WORK = Path(os.environ.get('YACS_WORK_ROOT', 'work'))  # folder that holds the historical run evidence
R = WORK / 'road_template_v1'
SEC = {'P5-07': ('sections/P5-07/run_v3d', 'p5_2120_2640'), 'P5-06': ('sections/P5-06/run_v2', 'p5_1760_2120')}
OLD = ('sections/P5-07/run_v2', 'p5_2120_2640')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(run_tag):
    run, tag = run_tag; base = R / run / 'earthworks'
    sp = json.load(open(base / f'spec_{tag}.json')); o = {'pins': {}}
    for p in sp['patches']:
        W, H = p['width'], p['height']; nm = p['name'].split('_')[0]
        if p['texel_cm'] != 25.0: raise SystemExit('texel != 25 cm')
        for s in ('H', 'A'):
            f = base / f"{p['name']}_{s}.r32f"; o['pins'][f.name] = sha(f)
            o[nm + '_' + s] = np.fromfile(f, dtype='<f4').reshape(H, W)
        o[nm + '_p'] = p
    return o
def samp(o, nm, x, y):
    p = o[nm + '_p']; W, H = p['width'], p['height']; cx, cy = p['center_cm']
    i = (x - (cx - (W - 1) * 12.5)) / 25.0; j = (y - (cy - (H - 1) * 12.5)) / 25.0
    ii, jj = int(round(i)), int(round(j))
    if abs(i - ii) > 0.01 or abs(j - jj) > 0.01: raise SystemExit(f'vertex not on a texel centre {i} {j}')
    if not (0 <= jj < H and 0 <= ii < W): return None, 0.0
    return float(o[nm + '_H'][jj, ii]), float(o[nm + '_A'][jj, ii])
def main(run):
    run = Path(run); req = json.load(open(run / 'import_request_v1.json'))
    sv = json.load(open(req['seam_vertices']['file']['path']))
    O = {s: load(rt) for s, rt in SEC.items()}; OO = load(OLD); rows = []
    for i, (x, y) in enumerate(sv['points']):
        d = {'i': i}
        for k, sec in (('8', 'P5-07'), ('7', 'P5-06')):
            for n in ('fill', 'cut'):
                h, a = samp(O[sec], n, x, y); d[k + n[0] + 'H'] = h; d[k + n[0] + 'A'] = a
        a = max(d['8fA'], d['8cA'], d['7fA'], d['7cA'])
        d['class'] = 'untouched' if a == 0 else ('alpha1' if a >= 1 else 'partial'); d['one_step'] = bool(sv['one_step'][i])
        d['oldA'] = max(samp(OO, 'fill', x, y)[1], samp(OO, 'cut', x, y)[1])
        d['baseline_valid'] = d['oldA'] == 0.0
        rows.append(d)
    out = {'schema': 'yacs.seam_class.g1c.v1', 'lsb_cm': sv['lsb_cm'], 'order': ['8f:Max', '8c:Min', '7f:Max', '7c:Min'], 'keys': {'8': 'P5-07 v3d (earlier applied)', '7': 'P5-06 (later applied)'},
           'inputs': {s: O[s]['pins'] for s in O} | {'P5-07_run_v2_saved': OO['pins']}, 'rows': rows,
           'counts': {c: sum(r['class'] == c for r in rows) for c in ('alpha1', 'partial', 'untouched')},
           'baseline_invalid_by_class': {c: sum(r['class'] == c and not r['baseline_valid'] for r in rows) for c in ('alpha1', 'partial', 'untouched')}}
    (run / 'seam_class_v1.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')
    print(out['counts'], 'baseline invalid:', out['baseline_invalid_by_class'])
if __name__ == '__main__':
    main(sys.argv[1])

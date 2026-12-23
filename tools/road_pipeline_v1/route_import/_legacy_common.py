"""Shared helpers of the batch G1 import drafts (issue #365, M3). Pure Python, no UE. Read-only on everything it is pointed at.

Run with the project interpreter in isolated mode: python -I -B <script>
(-I does not put the script folder on sys.path: every script in this folder inserts its own folder first.)
"""
import hashlib
import json
import os
import re
from pathlib import Path
WORK = Path(os.environ.get('YACS_WORK_ROOT', 'work'))  # folder that holds the historical run evidence

HERE = Path(__file__).resolve().parent
ROAD = WORK / 'road_template_v1'
CONSUMER = WORK / 'lesson07-readback-39439835210-2'
CONTENT = CONSUMER / 'Content'
MAP = CONTENT / 'Generated/YACS/Lesson07_Unified/L_SaCalobra_Lesson07.umap'
MAP_PACKAGE = '/Game/Generated/YACS/Lesson07_Unified/L_SaCalobra_Lesson07'
LANDSCAPE_REF = MAP_PACKAGE + '.L_SaCalobra_Lesson07:PersistentLevel.SaCalobra_Unified_1_1'
TOOLSET = 'YetAnotherCyclingSimEditor.YacsRoadEarthworksToolset'
GUARD_DIR = WORK / 'memory-guard-20261031'
ONESHOT = WORK / 't04-lidar-native-corbata' / 'Start-YacsUeOneShot.ps1'
COMPARE = ROAD / 'gen_v5' / 'readback_compare_v5c.py'
norm = lambda p: os.path.normcase(os.path.normpath(str(p)))


class Refusal(Exception):
    """A fail-closed preparation refusal (the CLI wrappers print it and exit 1)."""


def refuse(msg):
    raise Refusal(msg)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 24), b''):
            h.update(c)
    return h.hexdigest()


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def pin(p):
    p = Path(p)
    return dict(path=str(p), sha256=sha(p), bytes=p.stat().st_size)


def load_json(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def dump_text(doc, indent=1, sort_keys=False):
    return json.dumps(doc, indent=indent, sort_keys=sort_keys, default=str) + '\n'


def write_bytes_lf(path, text):
    """Write text with LF line endings only (the spec sha is taken from these exact bytes)."""
    b = text.replace('\r\n', '\n').encode('utf-8')
    Path(path).write_bytes(b)
    return b


def write_json(path, doc, indent=1, sort_keys=False):
    return write_bytes_lf(path, dump_text(doc, indent, sort_keys))


def read_obj(path):
    """Return (actor_location or None, ue_bounds, triangles, vertices, has_vn, vt_count, usemtl names in first-use order).
    ue_bounds: OBJ local cm, y flipped (UE local y = -OBJ y), as prepare_import_r3.read_obj."""
    loc, xs, ys, zs, tris, has_vn, vt, mats = None, [], [], [], 0, False, 0, []
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line.startswith('#'):
            if loc is None:
                m = re.search(r'actor location \[([^\]]+)\]', line)
                if m:
                    loc = [float(v) for v in m.group(1).split(',')]
        elif line.startswith('v '):
            _, x, y, z = line.split()[:4]
            xs.append(float(x)); ys.append(float(y)); zs.append(float(z))
        elif line.startswith('vn '):
            has_vn = True
        elif line.startswith('vt '):
            vt += 1
        elif line.startswith('usemtl '):
            n = line.split(None, 1)[1].strip()
            if n not in mats:
                mats.append(n)
        elif line.startswith('f '):
            if len(line.split()) != 4:
                refuse(f'{path}: non-triangle face')
            tris += 1
    if not xs:
        refuse(f'{path}: no vertices')
    ob = {'min': [min(xs), -max(ys), min(zs)], 'max': [max(xs), -min(ys), max(zs)]}
    return loc, ob, tris, len(xs), has_vn, vt, mats


def unwrap(v):
    """s3_mcp.call returns the parsed text, i.e. {"returnValue": ...}; get_properties / Inspect... carry a JSON STRING inside."""
    v = v.get('returnValue') if isinstance(v, dict) and 'returnValue' in v else v
    return json.loads(v) if isinstance(v, str) and v[:1] in '{[' else v


def lower_keys(d):
    return {str(k).lower(): v for k, v in d.items()} if isinstance(d, dict) else {}


def ref_of(a):
    return a['refPath'] if isinstance(a, dict) and 'refPath' in a else str(a)


def case_up(case):
    """ma2141_p3_500_960 -> P3_500_960"""
    return case.split('_', 1)[1].upper()


def sec_up(key):
    """P3-02 -> P3_02"""
    return key.replace('-', '_')

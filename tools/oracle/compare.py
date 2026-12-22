"""Compare two dumps of a scenario's regions (tools/oracle/dump.py's and the reconstruction's), element by element
with the layouts of tools/oracle/regions.py.

    python tools/oracle/compare.py <scenario> <seed> [--phase after] [--max 12] [--a original] [--b ours]

Reads build/oracle/<scenario>/<seed>/<a>/<phase>/ and .../<b>/<phase>/, prints per region: identical / the number of
differing elements and the first differences by field name (map regions: by map cell x, y), the strings of text
regions, and the random state after the scenario (run.json). Writes compare.json next to the two sides.
Exit 0 when every region matches.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import regions  # noqa: E402
from pirlib import paths  # noqa: E402

MAP_WIDTH, MAP_HEIGHT = 462, 293
MAP_CELLS = MAP_WIDTH * MAP_HEIGHT


def load_side(d):
    m = json.load(open(os.path.join(d, 'manifest.json')))
    return {r['name']: r for r in m['regions']}


def compare_region(r, da, db, maxn):
    name, typ, count = r['name'], r['type'], r['count']
    es = regions.size(typ)
    a = open(os.path.join(da, name + '.bin'), 'rb').read()
    pb = os.path.join(db, name + '.bin')
    if not os.path.exists(pb):
        return {'name': name, 'status': 'missing on one side', 'diffs': []}
    b = open(pb, 'rb').read()
    if len(a) != len(b) or len(a) != es * count:
        return {'name': name, 'status': 'size %d vs %d (expected %d)' % (len(a), len(b), es * count), 'diffs': []}
    if typ == 'cstr':
        ta, tb = a.split(b'\0')[0], b.split(b'\0')[0]
        if ta == tb:
            return {'name': name, 'role': r.get('role'), 'status': 'identical', 'differing': 0, 'count': 1,
                    'diffs': []}
        return {'name': name, 'role': r.get('role'), 'status': 'text differs', 'differing': 1, 'count': 1,
                'diffs': [{'index': 0, 'where': 'text', 'fields': [('text', ta.decode('utf-8', 'replace'),
                                                                    tb.decode('utf-8', 'replace'))]}]}
    texts = None
    if r.get('strings'):
        texts = (regions.read_strings(os.path.join(da, r['strings'])),
                 regions.read_strings(os.path.join(db, r['strings'])))
    diffs = []
    ndiff_elems = 0
    is_map = count == MAP_CELLS
    for i in range(count):
        ea, eb = a[i * es:(i + 1) * es], b[i * es:(i + 1) * es]
        elem_diffs = []
        if ea != eb:
            for (fa, va, f), (_fb, vb, _f) in zip(regions.decode(typ, ea), regions.decode(typ, eb)):
                if f == 'P' or va == vb:
                    continue
                elem_diffs.append((fa, va, vb))
        if texts is not None and texts[0][i] != texts[1][i]:
            dec = lambda t: None if t is None else t.decode('utf-8', 'replace')
            elem_diffs.append(('text', dec(texts[0][i]), dec(texts[1][i])))
        if elem_diffs:
            ndiff_elems += 1
            if len(diffs) < maxn:
                where = ('cell x=%d y=%d' % divmod(i, MAP_HEIGHT)) if is_map else '[%d]' % i
                diffs.append({'index': i, 'where': where, 'fields': elem_diffs})
    status = 'identical' if ndiff_elems == 0 else '%d of %d elements differ' % (ndiff_elems, count)
    return {'name': name, 'role': r.get('role'), 'status': status, 'differing': ndiff_elems, 'count': count,
            'diffs': diffs}


def compare(scenario, seed, phase='after', side_a='original', side_b='ours', maxn=12, out=print, phase_b=None,
            roles=None):
    root = os.path.join(paths.BUILD, 'oracle', scenario, str(seed))
    da, db = os.path.join(root, side_a, phase), os.path.join(root, side_b, phase_b or phase)
    ra = load_side(da)
    results = []
    for name, r in ra.items():
        if roles and r.get('role') not in roles:
            continue
        results.append(compare_region(r, da, db, maxn))
    run = {}
    for side in (side_a, side_b):
        p = os.path.join(root, side, 'run.json')
        run[side] = json.load(open(p)) if os.path.exists(p) else {}
    rng = {
        # A scenario with several phases records the state per phase (run.json "holdrand": {phase: value}).
        'holdrand_after': [run[s].get('holdrand', {}).get(phase, run[s].get('holdrand_after'))
                           for s in (side_a, side_b)],
        'srand_calls': [len(run[side_a].get('srand_calls', [])), len(run[side_b].get('srand_calls', []))],
    }
    same = sum(1 for x in results if x['status'] == 'identical')
    out('%s seed %s, %s/%s vs %s/%s: %d of %d regions identical' % (scenario, seed, side_a, phase, side_b,
                                                                     phase_b or phase, same, len(results)))
    out('  random state after: %s %s / %s %s; srand calls %d / %d' % (
        side_a, rng['holdrand_after'][0], side_b, rng['holdrand_after'][1], *rng['srand_calls']))
    for x in results:
        out('  %-22s %-5s %s' % (x['name'], x.get('role') or '', x['status']))
        for d in x['diffs']:
            fields = ', '.join('%s %r != %r' % f for f in d['fields'][:6])
            more = '' if len(d['fields']) <= 6 else ' (+%d fields)' % (len(d['fields']) - 6)
            out('      %s: %s%s' % (d['where'], fields, more))
    report = {'scenario': scenario, 'seed': seed, 'phase': phase, 'identical': same, 'regions': len(results),
              'rng': rng, 'results': results}
    with open(os.path.join(root, 'compare.%s.%s.json' % (side_b, phase_b or phase)), 'w') as f:
        json.dump(report, f, indent=1, default=str)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('scenario')
    ap.add_argument('seed')
    ap.add_argument('--phase', default='after')
    ap.add_argument('--a', default='original')
    ap.add_argument('--b', default='ours')
    ap.add_argument('--phase-b', help="the other side's phase when it differs (e.g. initial)")
    ap.add_argument('--roles', help='only regions of these roles, comma-separated (in, out)')
    ap.add_argument('--max', type=int, default=12)
    a = ap.parse_args()
    rep = compare(a.scenario, a.seed, a.phase, a.a, a.b, a.max, phase_b=a.phase_b,
                  roles=a.roles.split(',') if a.roles else None)
    ok = rep['identical'] == rep['regions'] and rep['rng']['holdrand_after'][0] == rep['rng']['holdrand_after'][1]
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()

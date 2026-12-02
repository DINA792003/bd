#!/usr/bin/env python3
"""Keep only assignments in code that can actually run: active triggers and non-test classes
that have a caller (trigger / class / active flow / UI) or are an entry point themselves.

Usage: filter_live.py <raw_json> <reachability_json> <active_triggers_json> <out_json>
"""
import json, os, sys

raw, reach, trig, out = sys.argv[1:5]
A = json.load(open(raw))
R = json.load(open(reach))
active = {'triggers/%s.trigger' % t['Name'] for t in json.load(open(trig))['result']['records']}

def live(a):
    if a['file'].startswith('triggers/'):
        return a['file'] in active
    c = os.path.basename(a['file'])[:-4]
    i = R.get(c)
    if not i or 'test' in c.lower() or i['isTest']:
        return False
    callers = [x for x in i['calledBy'] if 'test' not in x.lower()]
    # @RemoteAction is only reachable through a VF page using the class, which shows up in callers
    return bool(callers) or any(k in i['kinds'] for k in ('REST resource', 'Schedulable', 'webservice', 'HTTP method'))

L = [a for a in A if live(a)]
json.dump(L, open(out, 'w'), indent=1)
dead = sorted({os.path.basename(a['file']) for a in A} - {os.path.basename(a['file']) for a in L})
print(len(A), 'raw ->', len(L), 'live; excluded files:', ', '.join(dead))

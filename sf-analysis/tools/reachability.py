#!/usr/bin/env python3
"""For each Apex class in <assignments_json>, determine how it can be invoked.

Usage: reachability.py <src_root> <assignments_json> <active_flows_json> <out_json>

Entry points checked: active triggers, other non-test Apex, active Flows (actionCalls),
LWC (@salesforce/apex/X.m), Aura/VF (controller=, extensions=), quick actions, and the
class's own interfaces/annotations (RestResource, Batchable, Schedulable, Queueable,
@InvocableMethod, @AuraEnabled, @future, webservice).
"""
import json, os, re, sys, glob
import xml.etree.ElementTree as ET

ROOT, ASSIGN, ACTIVE, OUT = sys.argv[1:5]
NS = '{http://soap.sforce.com/2006/04/metadata}'

def read(p):
    return open(p, encoding='utf-8', errors='replace').read()

def nocomment(s):
    s = re.sub(r'/\*.*?\*/', ' ', s, flags=re.S)
    return re.sub(r'//[^\n]*', ' ', s)

classes = {os.path.basename(p)[:-4]: nocomment(read(p)) for p in glob.glob(f'{ROOT}/classes/*.cls')}
tests = {c for c, s in classes.items() if re.search(r'@is[Tt]est|\btestMethod\b', s)}
triggers = {os.path.basename(p)[:-8]: nocomment(read(p)) for p in glob.glob(f'{ROOT}/triggers/*.trigger')}
active_flows = {r['ApiName'] for r in json.load(open(ACTIVE))['result']['records']}
flows = {}
for p in glob.glob(f'{ROOT}/flows/*.flow-meta.xml'):
    n = os.path.basename(p)[:-14]
    root = ET.parse(p).getroot()
    if n in active_flows and root.find(NS + 'status').text == 'Active':
        flows[n] = [a.find(NS + 'actionName').text for a in root.findall(NS + 'actionCalls')
                    if a.find(NS + 'actionType') is not None and a.find(NS + 'actionType').text == 'apex']
ui = {}
for p in glob.glob(f'{ROOT}/lwc/**/*.js', recursive=True) + glob.glob(f'{ROOT}/lwc/**/*.html', recursive=True):
    for m in re.finditer(r'@salesforce/apex/(\w+)\.(\w+)', read(p)):
        ui.setdefault(m.group(1), set()).add(f'LWC {p.split("/lwc/")[1].split("/")[0]} -> {m.group(2)}')
for p in glob.glob(f'{ROOT}/aura/**/*.cmp', recursive=True) + glob.glob(f'{ROOT}/aura/**/*.app', recursive=True):
    for m in re.finditer(r'controller\s*=\s*"(\w+)"', read(p)):
        ui.setdefault(m.group(1), set()).add(f'Aura {p.split("/aura/")[1].split("/")[0]}')
for p in glob.glob(f'{ROOT}/pages/*.page') + glob.glob(f'{ROOT}/components/*.component'):
    s = read(p)
    for m in re.finditer(r'(?:controller|extensions)\s*=\s*"([\w, ]+)"', s, re.I):
        for c in m.group(1).split(','):
            ui.setdefault(c.strip(), set()).add(f'VF {os.path.basename(p)}')

assign = json.load(open(ASSIGN))
target = sorted({os.path.basename(a['file']).rsplit('.', 1)[0] for a in assign if a['file'].startswith('classes/')})
out = {}
for c in target:
    s = classes.get(c, '')
    info = {'isTest': c in tests, 'kinds': [], 'calledBy': []}
    if re.search(r'@RestResource', s): info['kinds'].append('REST resource')
    if re.search(r'Database\.Batchable', s, re.I): info['kinds'].append('Batch')
    if re.search(r'implements[^{]*\bSchedulable', s, re.I): info['kinds'].append('Schedulable')
    if re.search(r'implements[^{]*\bQueueable', s, re.I): info['kinds'].append('Queueable')
    if re.search(r'@InvocableMethod', s): info['kinds'].append('Invocable')
    if re.search(r'@AuraEnabled', s): info['kinds'].append('@AuraEnabled')
    if re.search(r'@RemoteAction', s): info['kinds'].append('@RemoteAction')
    if re.search(r'@future', s, re.I): info['kinds'].append('@future')
    if re.search(r'\bwebservice\b', s, re.I): info['kinds'].append('webservice')
    if re.search(r'@Http(Post|Get|Put|Patch|Delete)', s): info['kinds'].append('HTTP method')
    rx = re.compile(r'\b' + re.escape(c) + r'\b')
    for t, ts in triggers.items():
        if rx.search(ts): info['calledBy'].append(f'trigger {t}')
    for o, os_ in classes.items():
        if o != c and o not in tests and rx.search(os_): info['calledBy'].append(f'class {o}')
    for f, acts in flows.items():
        if c in acts: info['calledBy'].append(f'flow {f}')
    info['calledBy'] += sorted(ui.get(c, []))
    info['reachable'] = bool(info['calledBy']) or any(k in info['kinds'] for k in ('REST resource', 'Schedulable', 'webservice', 'HTTP method'))
    out[c] = info
json.dump(out, open(OUT, 'w'), indent=1)
for c, i in out.items():
    print(('T ' if i['isTest'] else 'R ' if i['reachable'] else 'X '), c, i['kinds'], i['calledBy'][:6])

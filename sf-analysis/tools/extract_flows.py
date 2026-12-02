#!/usr/bin/env python3
"""Extract field writes to a target SObject from Flow metadata.

Usage: extract_flows.py <sobject> <flows_dir> <active_flows_json> <out_json>

Only flows whose definition is active (FlowDefinitionView.IsActive) AND whose retrieved
XML has <status>Active</status> are analysed. For each Assignment / Update Records /
Create Records element writing the target object, records the element name/label,
field, value, the element's own filters, and the decision path(s) from the start node.
"""
import json, os, sys
import xml.etree.ElementTree as ET

SOBJ, FDIR, ACTIVE, OUT = sys.argv[1:5]
NS = '{http://soap.sforce.com/2006/04/metadata}'

def t(e, path):
    x = e.find(NS + path.replace('/', '/' + NS))
    return x.text if x is not None else None

def val(e):
    """Render a Flow value element (value / rightValue)."""
    if e is None:
        return None
    for k in ('stringValue', 'elementReference', 'numberValue', 'booleanValue', 'dateValue', 'dateTimeValue'):
        x = e.find(NS + k)
        if x is not None:
            return ('{!' + x.text + '}') if k == 'elementReference' else (repr(x.text) if k == 'stringValue' else x.text)
    if len(list(e)) == 0:
        return 'null'
    return ET.tostring(e, encoding='unicode')

def cond_str(c):
    left = t(c, 'leftValueReference') or t(c, 'field')
    right = c.find(NS + 'rightValue')
    if right is None:
        right = c.find(NS + 'value')
    return f"{left} {t(c,'operator')} {val(right)}"

def rule_str(rule):
    conds = [cond_str(c) for c in rule.findall(NS + 'conditions')]
    logic = t(rule, 'conditionLogic') or 'and'
    return f"[{t(rule,'label') or t(rule,'name')}] " + (f' {logic.upper()} '.join(conds) if logic in ('and', 'or') else f'({logic}) ' + '; '.join(conds))

active = {r['ApiName']: r for r in json.load(open(ACTIVE))['result']['records']}
out = []
for f in sorted(os.listdir(FDIR)):
    if not f.endswith('.flow-meta.xml'):
        continue
    name = f[:-len('.flow-meta.xml')]
    root = ET.parse(os.path.join(FDIR, f)).getroot()
    status = t(root, 'status')
    if name not in active or status != 'Active':
        continue
    start = root.find(NS + 'start')
    start_obj = t(start, 'object') if start is not None else None
    trig = t(start, 'triggerType') if start is not None else None
    rtt = t(start, 'recordTriggerType') if start is not None else None
    entry = []
    if start is not None:
        entry = [cond_str(c) for c in start.findall(NS + 'filters')]
        if t(start, 'filterFormula'):
            entry.append('formula: ' + t(start, 'filterFormula'))
        if t(start, 'filterLogic'):
            entry.insert(0, 'logic=' + t(start, 'filterLogic'))
        if t(start, 'doesRequireRecordChangedToMeetCriteria'):
            entry.append('requireRecordChangedToMeetCriteria=' + t(start, 'doesRequireRecordChangedToMeetCriteria'))
    sched = start.find(NS + 'schedule') if start is not None else None
    sched_s = None
    if sched is not None:
        sched_s = f"{t(sched,'frequency')} from {t(sched,'startDate')} {t(sched,'startTime')}"
    # variable types: which vars hold the target sobject
    sobj_vars = {'$Record'} if start_obj == SOBJ else set()
    for v in root.findall(NS + 'variables'):
        if t(v, 'objectType') == SOBJ:
            sobj_vars.add(t(v, 'name'))
    for g in root.findall(NS + 'recordLookups'):
        if t(g, 'object') == SOBJ and t(g, 'outputReference'):
            sobj_vars.add(t(g, 'outputReference'))
        if t(g, 'object') == SOBJ and t(g, 'storeOutputAutomatically') == 'true':
            sobj_vars.add(t(g, 'name'))
    # graph for path tracing
    nodes, edges = {}, {}
    def add_edge(a, b, label):
        edges.setdefault(a, []).append((b, label))
    for el in root:
        tag = el.tag.replace(NS, '')
        nm = t(el, 'name')
        if nm is None:
            continue
        nodes[nm] = (tag, el)
        for cn in ('connector', 'defaultConnector', 'faultConnector', 'nextValueConnector', 'noMoreValuesConnector'):
            c = el.find(NS + cn)
            if c is not None:
                lab = None
                if cn == 'defaultConnector' and tag == 'decisions':
                    lab = f"{nm}: [{t(el,'defaultConnectorLabel') or 'Default'}] (no other outcome matched)"
                if cn == 'faultConnector':
                    lab = f'{nm}: fault'
                if cn == 'noMoreValuesConnector':
                    lab = f'{nm}: loop done'
                add_edge(nm, t(c, 'targetReference'), lab)
        if tag == 'decisions':
            for r in el.findall(NS + 'rules'):
                c = r.find(NS + 'connector')
                if c is not None:
                    add_edge(nm, t(c, 'targetReference'), f'{nm}: ' + rule_str(r))
    starts = []
    if start is not None:
        c = start.find(NS + 'connector')
        if c is not None:
            starts.append((t(c, 'targetReference'), 'start'))
        for sp in start.findall(NS + 'scheduledPaths'):
            c = sp.find(NS + 'connector')
            if c is not None:
                starts.append((t(c, 'targetReference'), f"scheduledPath {t(sp,'name')}: {t(sp,'offsetNumber')} {t(sp,'offsetUnit')} {t(sp,'timeSource')} {t(sp,'recordField') or ''}"))
    elif t(root, 'startElementReference'):
        starts.append((t(root, 'startElementReference'), 'start'))
    paths = {}
    stack = [(s, [lab] if lab != 'start' else []) for s, lab in starts]
    seen = set()
    while stack:
        n, p = stack.pop()
        key = (n, tuple(p))
        if n is None or key in seen or len(seen) > 20000:
            continue
        seen.add(key)
        paths.setdefault(n, [])
        if p not in paths[n] and len(paths[n]) < 6:
            paths[n].append(p)
        for b, lab in edges.get(n, []):
            if b in [x for x in p]:
                continue
            stack.append((b, p + [lab] if lab else p))

    def emit(el, kind, field, value, extra):
        out.append(dict(flow=name, file=f'flows/{f}', processType=t(root, 'processType'), startObject=start_obj,
                        triggerType=trig, recordTriggerType=rtt, schedule=sched_s, entryFilters=entry,
                        element=t(el, 'name'), elementLabel=t(el, 'label'), elementType=kind, field=field,
                        value=value, elementFilters=extra, paths=paths.get(t(el, 'name'), [['<unreachable>']])))
    for el in root.findall(NS + 'assignments'):
        for a in el.findall(NS + 'assignmentItems'):
            ref = t(a, 'assignToReference') or ''
            base, _, fld = ref.partition('.')
            if base in sobj_vars and fld:
                emit(el, 'Assignment', fld, f"{t(a,'operator')} {val(a.find(NS+'value'))}", [f'target var {base}'])
    def ref_target(ref):
        """Resolve '$Record.Lead__r' style references to their target SObject via field metadata."""
        parts = ref.split('.')
        if parts[0] != '$Record' or len(parts) != 2 or not start_obj:
            return None
        rel = parts[1]
        fld = rel[:-3] + '__c' if rel.endswith('__r') else rel + 'Id'
        fp = os.path.join(FDIR, '..', 'objects', start_obj, 'fields', fld + '.field-meta.xml')
        if not os.path.exists(fp):
            return None
        rt = ET.parse(fp).getroot().find(NS + 'referenceTo')
        return rt.text if rt is not None else None
    for el in root.findall(NS + 'recordUpdates'):
        obj = t(el, 'object')
        ref = t(el, 'inputReference')
        if obj == SOBJ or (ref and (ref.split('.')[0] in sobj_vars and '.' not in ref or ref_target(ref) == SOBJ)):
            filt = [cond_str(c) for c in el.findall(NS + 'filters')]
            if ref:
                filt.insert(0, f'inputReference={ref}')
            items = el.findall(NS + 'inputAssignments')
            if not items:
                emit(el, 'UpdateRecords', '<whole record var>', ref, filt)
            for a in items:
                emit(el, 'UpdateRecords', t(a, 'field'), val(a.find(NS + 'value')), filt)
    for el in root.findall(NS + 'recordCreates'):
        if t(el, 'object') == SOBJ:
            for a in el.findall(NS + 'inputAssignments'):
                emit(el, 'CreateRecords', t(a, 'field'), val(a.find(NS + 'value')), [])
    # formulas referenced, for context
for r in out:
    pass
json.dump(out, open(OUT, 'w'), indent=1)
print(len(out), 'flow writes to', SOBJ, 'in', len({r['flow'] for r in out}), 'flows')

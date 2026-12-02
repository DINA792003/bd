#!/usr/bin/env python3
"""Write sf-analysis/summary_<object>.md from field_value_rules.json.  Usage: summarize.py <sfObject>"""
import collections, json, os, sys

OBJ = sys.argv[1]
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = [r for r in json.load(open(os.path.join(BASE, 'field_value_rules.json'))) if r['sfObject'] == OBJ]
ST = ['IMPLEMENTED_MATCH', 'IMPLEMENTED_MISMATCH', 'UNRESOLVED', 'NOT_IMPLEMENTED', 'DEPENDENCY_MISSING', 'FIELD_MISSING_IN_CRM']
CATS = [('automation', 'Background automation (triggers, handlers, flows, batch, approval)'),
        ('inbound-api', 'Inbound REST / web-service APIs'), ('ui-action', 'User actions (LWC / Aura / VF controllers, screen flows)')]

out = [f'# {OBJ}: Salesforce field-value rules vs CRM', '']
out += ['| Scope | Rules | Fields | Match | Mismatch | Unresolved | Not implemented | Dependency missing | Field missing |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for cat, label in CATS + [(None, '**All**')]:
    rs = [r for r in R if cat is None or r['category'] == cat]
    c = collections.Counter(r['crmStatus'] for r in rs)
    out.append(f"| {label} | {len(rs)} | {len({r['sfField'] for r in rs})} | " + ' | '.join(str(c.get(s, 0)) for s in ST) + ' |')
out.append('')

def section(title, status, cats=None):
    rs = [r for r in R if r['crmStatus'] == status and (cats is None or r['category'] in cats)]
    out.append(f'## {title} ({len(rs)})')
    out.append('')
    by = collections.OrderedDict()
    for r in sorted(rs, key=lambda r: (r['sfField'].lower(), r['sourceRef'])):
        by.setdefault(r['sfField'], []).append(r)
    for f, items in by.items():
        out.append(f'- **{f}**')
        for r in items:
            out.append(f"  - `{r['sourceRef']}` ({r['event']}): {r['notes']}")
    out.append('')

section('MISMATCH: CRM behaviour differs from Salesforce', 'IMPLEMENTED_MISMATCH')
section('DEPENDENCY_MISSING', 'DEPENDENCY_MISSING', {'automation'})
dep_other = collections.Counter()
for r in R:
    if r['crmStatus'] == 'DEPENDENCY_MISSING' and r['category'] != 'automation':
        dep_other[r['notes'].split('.')[0]] += 1
if dep_other:
    out.append('UI / API rows with a missing dependency: ' + '; '.join(f'{k} ({v})' for k, v in dep_other.items()))
    out.append('')
section('FIELD_MISSING_IN_CRM', 'FIELD_MISSING_IN_CRM')
section('UNRESOLVED in the CRM registry (rule now traced to source)', 'UNRESOLVED')
open(os.path.join(BASE, f'summary_{OBJ.lower()}.md'), 'w').write('\n'.join(out) + '\n')
print('\n'.join(out[:10]))

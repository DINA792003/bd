#!/usr/bin/env python3
"""Inventory for the remaining CRM objects: Company (Account), Project (Project__c), RRQueue (Round_Robin__c),
RRQueueMember (Round_Robin_Member__c), User (User). Reads the work_<object>_apex_live.json / _flows.json files.
"""
import csv, json, os, re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OBJECTS = [('Account', 'Company', 'account'), ('Project__c', 'Project', 'project'), ('Round_Robin__c', 'RRQueue', 'round_robin'),
           ('Round_Robin_Member__c', 'RRQueueMember', 'round_robin_member'), ('User', 'User', 'user')]
COLS = ['sfObject', 'sfField', 'crmObject', 'crmField', 'automationType', 'automationName', 'sourceRef', 'event', 'entryCondition', 'valueSet',
        'valueType', 'overwriteBehaviour', 'crossObject', 'orderNotes', 'crmEquivalentEvent', 'crmStatus', 'notes', 'category', 'sfFieldType']

RR_TIMESTAMP = ("Round-robin fairness timestamp stored on the Salesforce User. The CRM round robin keeps its own rotation state on the queue member "
                "(RRQueueMember.lastAssignedAt / lastAssignedTime / sequenceId, rrQueue.ts) and has no User field for it - different design, not ported.")
AVAILABILITY = ("Scheduled Flow turns User.Availability__c off at shift end. CRM availability lives on RRQueueMember.isAvailable (rrQueue.ts:32,347) and the CRM has no user "
                "Shift_Time__c / Profile_Name__c shift filter, so the rule cannot be reproduced without adding shift data.")
FILES_ALLOTTED = ("Booking after-save Flow keeps User.Files_Allotted_to_CRM__c = number of active bookings owned by a CRM-profile user. "
                  "The CRM User model has no such field (also noted in the Booking phase).")

def judge(sf_obj, r):
    name = r['automationName']
    if sf_obj == 'User':
        if name.startswith(('RoundRobinHandler', 'PushToCrmController')):
            return 'FIELD_MISSING_IN_CRM', RR_TIMESTAMP + (' assignUnqualifiedLeads is unreachable (Lead inventory).' if 'assignUnqualifiedLeads' in name else '')
        if 'Availability' in name:
            return 'DEPENDENCY_MISSING', AVAILABILITY
        if name.startswith('Active_Booking_Count'):
            return 'FIELD_MISSING_IN_CRM', FILES_ALLOTTED
    if sf_obj == 'Round_Robin_Member__c' and name.startswith('RoundRobinHandler.assignToQueaue'):
        return 'NOT_IMPLEMENTED', 'Unreachable: assignToQueaue is only called by PreSalesRoundRobinInvoker, which no active Flow uses.'
    return None

rows = []
for sf_obj, crm_obj, key in OBJECTS:
    live = json.load(open(os.path.join(BASE, f'work_{key}_apex_live.json')))
    reach = json.load(open(os.path.join(BASE, f'work_reachability_{key}.json')))
    flows = json.load(open(os.path.join(BASE, f'work_{key}_flows.json')))
    for a in live:
        if a['field'] in ('<constructor>',) or a['field'].lower() == 'id':
            continue
        cls = os.path.basename(a['file']).rsplit('.', 1)[0]
        info = reach.get(cls, {})
        callers = [c for c in info.get('calledBy', []) if 'test' not in c.lower()]
        auto = cls in ('RoundRobinHandler',) and any(c.startswith(('trigger', 'class Batch', 'class greController')) for c in callers)
        cat = 'automation' if auto else ('inbound-api' if 'REST resource' in info.get('kinds', []) else 'ui-action')
        m = re.search(re.escape(a['field']) + r'\s*=(?!=)\s*(.+?);?\s*$', a['statement'])
        rows.append(dict(sfObject=sf_obj, sfField=a['field'], crmObject=crm_obj, crmField='', automationType='ApexClass',
                         automationName=f"{cls}.{a['method']}", sourceRef=f"{a['file']}:{a['line']}",
                         event='round-robin assignment (via SLeadTrigger / SiteVisitTrigger)' if auto else f"{cat} -> {cls}.{a['method']}",
                         entryCondition=' AND '.join(a['conditions'])[:500] or '(none)', valueSet=(m.group(1) if m else '')[:200], valueType='date/time' if 'now()' in a['statement'] else 'copy-from-field',
                         overwriteBehaviour='always', crossObject='User updated from round robin' if auto else '', orderNotes='', crmEquivalentEvent='',
                         crmStatus='', notes='', category=cat, sfFieldType=''))
    for fw in flows:
        rows.append(dict(sfObject=sf_obj, sfField=fw['field'], crmObject=crm_obj, crmField='', automationType='Flow(Scheduled)' if fw['schedule'] else 'Flow(Record-Triggered)',
                         automationName=f"{fw['flow']}.{fw['element']}", sourceRef=f"{fw['file']} element '{fw['element']}'",
                         event=f"scheduled {fw['schedule']}" if fw['schedule'] else f"after save ({fw['startObject']})",
                         entryCondition=' ; '.join(fw['entryFilters'] + [x for x in fw['elementFilters'] if not x.startswith('inputReference')]),
                         valueSet=fw['value'], valueType='constant' if fw['value'] in ('false', 'true') else 'aggregate', overwriteBehaviour='always',
                         crossObject='' if fw['startObject'] == 'User' else f"User updated from {fw['startObject']}", orderNotes='',
                         crmEquivalentEvent='', crmStatus='', notes='', category='automation', sfFieldType=''))

for r in rows:
    j = judge(r['sfObject'], r) if r['category'] == 'automation' or r['sfObject'] == 'User' else None
    if j is None:
        j = ('NOT_IMPLEMENTED', 'UI / API action, not background automation (registration pages, mobile read APIs, availability toggles, click-to-call).')
    r['crmStatus'], r['notes'] = j

jp = os.path.join(BASE, 'field_value_rules.json')
names = {o[0] for o in OBJECTS}
existing = [x for x in json.load(open(jp)) if x.get('sfObject') not in names]
out = [{k: r.get(k, '') for k in COLS} for r in sorted(rows, key=lambda r: (r['sfObject'], r['category'] != 'automation', r['sfField'], r['sourceRef']))]
json.dump(existing + out, open(jp, 'w'), indent=1)
with open(os.path.join(BASE, 'field_value_matrix.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=COLS)
    w.writeheader()
    for x in existing + out:
        w.writerow({k: x.get(k, '') for k in COLS})
for sf_obj, crm_obj, _ in OBJECTS:
    rs = [r for r in out if r['sfObject'] == sf_obj]
    auto = [r for r in rs if r['category'] == 'automation']
    print(f"{crm_obj:14} ({sf_obj:22}) rules {len(rs):3}  automation {len(auto):2}  " +
          ', '.join(f"{s}={sum(1 for r in auto if r['crmStatus'] == s)}" for s in sorted({r['crmStatus'] for r in auto})))

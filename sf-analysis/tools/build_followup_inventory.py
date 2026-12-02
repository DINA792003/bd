#!/usr/bin/env python3
"""Build the FollowUp (Salesforce Follow_up__c) part of field_value_rules.json / field_value_matrix.csv.

Inputs: work_followup_apex_live.json, work_reachability_followup.json, work_followup_flows.json,
crm/followup_fields.tsv, queries/scheduled_apex.json. Every judgement quotes the Salesforce line and
the CRM code it was compared with.
"""
import csv, json, os, re
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'force-app/main/default')
SOBJ, CRM_OBJ = 'Follow_up__c', 'FollowUp'
NS = '{http://soap.sforce.com/2006/04/metadata}'

apex = json.load(open(os.path.join(BASE, 'work_followup_apex_live.json')))
reach = json.load(open(os.path.join(BASE, 'work_reachability_followup.json')))
flows = json.load(open(os.path.join(BASE, 'work_followup_flows.json')))
scheduled_apex = json.load(open(os.path.join(BASE, 'queries/scheduled_apex.json')))['result']['records']

# Salesforce Follow_up__c field -> CRM FollowUp column (model + FieldDefinitions in crm/followup_fields.tsv)
CRM_MAP = {
    'OwnerId': 'FollowUp.ownerId', 'Assigned_To__c': 'FollowUp.assignedToId', 'SLead__c': 'FollowUp.leadId',
    'Status__c': 'FollowUp.status', 'Comments__c': 'FollowUp.comments', 'Description__c': 'FollowUp.description',
    'Is_System_Cancelled__c': 'FollowUp.isSystemCancelled', 'Awaited_FollowUp__c': 'FollowUp.awaitedFollowUp',
    'Scheduled_Date__c': 'FollowUp.dueDate', 'Subject__c': 'FollowUp.subject', 'Previous_Disposition__c': 'FollowUp.previousDisposition',
}
SF_NAMES = {n[:-15].lower(): n[:-15] for n in os.listdir(os.path.join(SRC, 'objects', SOBJ, 'fields'))}
SF_NAMES.update({'ownerid': 'OwnerId'})
canon = lambda f: SF_NAMES.get(f.lower(), f)

def sf_meta(f):
    p = os.path.join(SRC, 'objects', SOBJ, 'fields', f + '.field-meta.xml')
    if not os.path.exists(p):
        return {}
    r = ET.parse(p).getroot()
    return {'type': (r.find(NS + 'type').text if r.find(NS + 'type') is not None else None),
            'picklist': [v.find(NS + 'fullName').text for v in r.iter(NS + 'value') if v.find(NS + 'fullName') is not None]}

def value_of(a):
    m = re.search(r'(?<![\w.])' + re.escape(a['var']) + r'\s*\.\s*' + re.escape(a['field']) + r'\s*=(?!=)\s*(.+?)\s*;?\s*$', a['statement'], re.S)
    return (m.group(1) if m else a['statement']).strip().rstrip(';')

def value_type(v):
    s = v.strip()
    if re.match(r"^'.*'$", s) or s.lower() in ('null', 'true', 'false') or s.startswith('"'):
        return 'constant'
    if 'Id' in s and ('Owner' in s or 'level' in s.lower() or 'Assigned' in s):
        return 'user/owner/hierarchy'
    return 'copy-from-field'

NO_SCHEDULE = 'Inactive in Salesforce: Batch_MissedFollowUps is only started by ScheduleMissedFollowUpBatch and the org has NO scheduled Apex job (AsyncApexJob JobType=ScheduledApex returns 0 rows, queries/scheduled_apex.json).'

def judge(r):
    src, f = r['sourceRef'], r['sfField']
    if 'FollowUpTrigger.trigger:9' in src:
        return 'IMPLEMENTED_MATCH', 'Before insert: OwnerId = Assigned_To__c when set. CRM saves the assigned user as the follow-up owner (registry: Assigned_To__c / OwnerId -> FollowUp.ownerId, routes/followUps.ts create).'
    if 'FollowUpTrigger.trigger:72' in src or 'FollowUpTrigger.trigger:73' in src:
        return 'FIELD_MISSING_IN_CRM', ("Rule traced (registry entry was unresolved): when Status__c changes to 'Completed', RoleHierarchyHelper.getReportingUsersWithLevel(OwnerId, 2) walks up the owner's role hierarchy and returns the first 2 ACTIVE users in the parent roles; Owner_s_TL__c = the user at the lowest level, Owner_s_Manager__c = the user at the highest level (FollowUpTrigger:43-73, RoleHierarchyHelper.cls). "
                                       "The CRM has the data (Role.parentRoleId) but FollowUp has no Owner's TL / Owner's Manager field.")
    if 'FollowUpTrigger.trigger:78' in src:
        return 'IMPLEMENTED_MISMATCH', "Rule traced (registry entry was unresolved): before update, ANY change of Status__c sets Is_System_Cancelled__c = false. CRM resets FollowUp.isSystemCancelled only in the complete and reopen routes (routes/followUps.ts:583, 639); a status change through PUT /follow-ups/:id leaves it unchanged."
    if 'SLeadTrigger.trigger:609' in src or 'SLeadTrigger.trigger:610' in src:
        return 'NOT_IMPLEMENTED', ("Lead after update: Lead_Status__c changed to 'Recovery - Pre Sales', 'Recovery - Sales' or 'Booked' -> every Scheduled follow-up of the Lead gets Status__c = 'Cancelled' and Description__c = 'Cancelled by System Automation as the lead is moved to Recovery / Booked' (SLeadTrigger:496-498, 605-615). "
                                   "CRM: nothing cancels follow-ups when a Lead is moved to Recovery/LOST; on Booked the CRM moves open follow-ups to the new owner instead (bookedBucket.ts:163-173, setting moveOpenFollowUps).")
    if 'SLeadTrigger.trigger:624' in src:
        return 'IMPLEMENTED_MISMATCH', ("Lead after update: OwnerId changed and Lead_Status__c is not 'Recovery - Pre Sales'/'Recovery - Sales' -> Scheduled follow-ups get the Lead owner (SLeadTrigger:500-502, 617-627). "
                                        "CRM round robin does the same and skips LOST / Recovery leads (leadReopenLifecycle.ts:24-39). The manual owner change (leadOwnerChange.ts:82 -> reassignScheduledChildrenToOwner) moves them WITHOUT the Recovery check.")
    if 'CallDetailTriggerHandler' in src:
        which = 'inbound call with Status__c ANSWER' if int(src.split(':')[-1]) < 210 else "outbound call with Status__c 'Call Complete'"
        return 'IMPLEMENTED_MISMATCH', (f"Salesforce (Call_Detail__c after UPDATE, {which}): ALL follow-ups of the Lead with Status__c = 'Scheduled' and Scheduled_Date__c = TODAY get Status__c = 'Completed', a fixed Comments__c and Is_System_Cancelled__c = false (CallDetailTriggerHandler.cls:180-230). "
                                        "CRM (routes/callDetails.ts:230-245, on call CREATE, any call type/status): only the single earliest open follow-up of the Lead, any due date, gets isCompleted = true; status, comments and isSystemCancelled are not set.")
    if 'Batch_MissedFollowUps' in src:
        return 'NOT_IMPLEMENTED', NO_SCHEDULE
    return None

rows = []
for a in apex:
    cls = os.path.basename(a['file']).rsplit('.', 1)[0]
    info = reach.get(cls, {})
    callers = [c for c in info.get('calledBy', []) if 'test' not in c.lower()]
    trig = a['file'].startswith('triggers/')
    if trig or cls in ('CallDetailTriggerHandler', 'Batch_MissedFollowUps'):
        cat = 'automation'
        if cls == 'FollowUpTrigger':
            ev = 'before insert (Follow_up__c)' if ':9' == a['file'][-2:] or a['line'] < 40 else 'before update (Follow_up__c)'
            crm_ev = 'follow-up created' if a['line'] < 40 else 'follow-up status changed'
        elif cls == 'SLeadTrigger':
            ev, crm_ev = 'after update (Lead)', ('lead moved to Recovery / Booked' if a['line'] < 620 else 'lead owner changed')
        elif cls == 'CallDetailTriggerHandler':
            ev, crm_ev = 'after update (Call_Detail__c) via CallDetail_Trigger -> handleAfterUpdate', 'call detail logged / updated'
        else:
            ev, crm_ev = 'batch execute (Batch_MissedFollowUps, via ScheduleMissedFollowUpBatch)', 'scheduled job'
        at = 'ApexTrigger' if trig else ('Batch' if 'Batch' in cls else 'ApexClass')
    else:
        cat = 'inbound-api' if 'REST resource' in info.get('kinds', []) and not callers else 'ui-action'
        ev, crm_ev, at = f"user action -> {cls}.{a['method']} (invoked by: {', '.join(callers[:3]) or 'REST'})", 'user action / API', 'ApexClass'
    if a['field'] in ('<constructor>',) or a['field'].lower() == 'id':
        continue
    f = canon(a['field'])
    v = value_of(a)
    rows.append(dict(sfObject=SOBJ, sfField=f, crmObject=CRM_OBJ, crmField=CRM_MAP.get(f, ''), automationType=at,
                     automationName=f"{cls}.{a['method']}" if not trig else cls, sourceRef=f"{a['file']}:{a['line']}", event=ev,
                     entryCondition=' AND '.join(re.sub(r'\s*\{\s*$', '', c) for c in a['conditions']) or '(none)', valueSet=v,
                     valueType=value_type(v), overwriteBehaviour='always', crossObject='' if cls in ('FollowUpTrigger', 'Batch_MissedFollowUps') else f'Follow_up__c updated from {"Lead" if cls == "SLeadTrigger" else "Call_Detail__c" if cls == "CallDetailTriggerHandler" else cls}',
                     orderNotes='', crmEquivalentEvent=crm_ev, crmStatus='', notes='', category=cat, sfFieldType=sf_meta(f).get('type') or ''))

for fw in flows:
    rows.append(dict(sfObject=SOBJ, sfField=fw['field'], crmObject=CRM_OBJ, crmField=CRM_MAP.get(fw['field'], ''),
                     automationType='Flow(Record-Triggered, scheduled path)', automationName=f"{fw['flow']}.{fw['element']}",
                     sourceRef=f"{fw['file']} element '{fw['element']}' ({fw['elementLabel']})",
                     event='scheduled path 10 minutes after Scheduled_Date__c of a follow-up created as Scheduled',
                     entryCondition="entry (on create): Scheduled_Date__c != null AND SLead__c != null AND Status__c = 'Scheduled'; update only if Status__c is still 'Scheduled' when the path runs",
                     valueSet=fw['value'], valueType='constant', overwriteBehaviour='always', crossObject='', orderNotes='Asynchronous scheduled path.',
                     crmEquivalentEvent='follow-up overdue', crmStatus='NOT_IMPLEMENTED',
                     notes="CRM has FollowUp.awaitedFollowUp / comments / isSystemCancelled but nothing sets them when a follow-up goes overdue. Instead normalizeOverdueFollowUps (leadWorkflowExtras.ts:78-95) marks it MISSED as soon as dueDate <= now (see the CRM-only MISMATCH row). Salesforce keeps Status__c = 'Scheduled' and marks it Awaited 10 minutes after the due time.",
                     category='automation', sfFieldType=sf_meta(fw['field']).get('type') or ''))

for r in rows:
    if r['crmStatus']:
        continue
    j = judge(r) if r['category'] == 'automation' else None
    if j is None:
        j = ('NOT_IMPLEMENTED' if r['crmField'] else 'FIELD_MISSING_IN_CRM',
             ('UI/API input mapping, not background automation.' if r['category'] != 'automation' else '') + ('' if r['crmField'] else f" No CRM FollowUp field for {r['sfField']}."))
    r['crmStatus'], r['notes'] = j[0], j[1].strip()
    lit = re.match(r"^'(.*)'$", r['valueSet'].strip())
    pk = sf_meta(r['sfField']).get('picklist')
    if lit and pk:
        r['notes'] += f" Picklist value '{lit.group(1)}' {'is' if lit.group(1) in pk else 'is NOT'} in the Salesforce picklist."

# CRM behaviour with no Salesforce counterpart
CRM_ONLY = [
    ('Status__c', 'FollowUp.status / isMissed', 'normalizeOverdueFollowUps (leadWorkflowExtras.ts:78-95), run when follow-up / lead lists load and by the scheduler (leadWorkflowExtras.ts:114)',
     "CRM marks every open follow-up MISSED (isMissed = true, status 'MISSED') as soon as dueDate <= now. Salesforce's equivalent batch (Batch_MissedFollowUps) is not scheduled, and the active Flow only marks it Awaited 10 minutes after the due time, keeping it Scheduled."),
    ('Status__c', 'FollowUp.status / isSystemCancelled', 'applyReopenedLeadSideEffects (leadReopenLifecycle.ts:82-89)',
     "CRM cancels every Scheduled follow-up (isSystemCancelled = true) when a lost Lead is re-opened by a new enquiry. Salesforce does not: the re-open sets Lead_Status__c = 'New Enquiry', which is not one of the statuses that cancel follow-ups (SLeadTrigger:496)."),
]
for f, crm, where, why in CRM_ONLY:
    rows.append(dict(sfObject=SOBJ, sfField=f, crmObject=CRM_OBJ, crmField=crm, automationType='(none in Salesforce)', automationName=where.split(' ')[0],
                     sourceRef=where, event='CRM-only rule', entryCondition='', valueSet='see notes', valueType='', overwriteBehaviour='', crossObject='',
                     orderNotes='', crmEquivalentEvent='', crmStatus='IMPLEMENTED_MISMATCH', notes=why, category='automation', sfFieldType=''))

COLS = ['sfObject', 'sfField', 'crmObject', 'crmField', 'automationType', 'automationName', 'sourceRef', 'event', 'entryCondition', 'valueSet',
        'valueType', 'overwriteBehaviour', 'crossObject', 'orderNotes', 'crmEquivalentEvent', 'crmStatus', 'notes', 'category', 'sfFieldType']
rows.sort(key=lambda r: ({'automation': 0, 'inbound-api': 1, 'ui-action': 2}[r['category']], r['sfField'].lower(), r['sourceRef']))
out = [{k: r.get(k, '') for k in COLS} for r in rows]
jp = os.path.join(BASE, 'field_value_rules.json')
existing = [x for x in json.load(open(jp)) if x.get('sfObject') != SOBJ]
json.dump(existing + out, open(jp, 'w'), indent=1)
with open(os.path.join(BASE, 'field_value_matrix.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=COLS)
    w.writeheader()
    for x in existing + out:
        w.writerow({k: x.get(k, '') for k in COLS})
print(len(out), 'FollowUp (Follow_up__c) rules written')

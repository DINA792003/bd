#!/usr/bin/env python3
"""Build the CallDetail (Salesforce Call_Detail__c) part of field_value_rules.json / field_value_matrix.csv.

Inputs: work_calldetail_apex_live.json, work_reachability_calldetail.json, work_calldetail_flows.json (0 writes),
CRM CallDetail model + FieldDefinitions + picklists (queried in Phase 2). The 15 Lead fields written from
Call_Detail__c (counts, first-call TAT, last attempt/contacted) are in the Lead inventory.
"""
import csv, json, os, re
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'force-app/main/default')
SOBJ, CRM_OBJ = 'Call_Detail__c', 'CallDetail'
NS = '{http://soap.sforce.com/2006/04/metadata}'

apex = json.load(open(os.path.join(BASE, 'work_calldetail_apex_live.json')))
reach = json.load(open(os.path.join(BASE, 'work_reachability_calldetail.json')))

CRM_MAP = {  # Salesforce Call_Detail__c field -> CRM CallDetail column (schema.prisma model CallDetail)
    'OwnerId': 'CallDetail.ownerId', 'Lead__c': 'CallDetail.leadId', 'Call_Type__c': 'CallDetail.callType', 'Status__c': 'CallDetail.status',
    'Call_From__c': 'CallDetail.callFrom', 'Call_To__c': 'CallDetail.callTo', 'Duration__c': 'CallDetail.duration',
    'Start_Time__c': 'CallDetail.startAt', 'End_Time__c': 'CallDetail.endAt', 'Recording_File__c': 'CallDetail.recordingFile',
    'Call_Id__c': 'CallDetail.callId', 'Landing_Number__c': 'CallDetail.landingNumber', 'Executive_Contact_No__c': 'CallDetail.executiveContactNo',
    'Notes__c': 'CallDetail.notes', 'Case__c': 'CallDetail.caseId', 'Parent_Id__c': 'CallDetail.parentId', 'Parent_URL__c': 'CallDetail.parentUrl',
    'Name': 'CallDetail.name', 'Disposition__c': 'CallDetail.disposition',
}
CRM_MAP_CI = {k.lower(): v for k, v in CRM_MAP.items()}
SF_NAMES = {n[:-15].lower(): n[:-15] for n in os.listdir(os.path.join(SRC, 'objects', SOBJ, 'fields'))}
SF_NAMES['ownerid'] = 'OwnerId'
canon = lambda f: SF_NAMES.get(f.lower(), f)

def sf_type(f):
    p = os.path.join(SRC, 'objects', SOBJ, 'fields', f + '.field-meta.xml')
    if not os.path.exists(p):
        return ''
    t = ET.parse(p).getroot().find(NS + 'type')
    return t.text if t is not None else ''

def value_of(a):
    m = re.search(r'(?<![\w.])' + re.escape(a['var']) + r'\s*\.\s*' + re.escape(a['field']) + r'\s*=(?!=)\s*(.+?)\s*;?\s*$', a['statement'], re.S)
    return (m.group(1) if m else a['statement']).strip().rstrip(';')

STATUS_NOTE = ("Value mapping needed: Salesforce Status__c is ANSWER / Call Complete / BUSY / CANCEL / NOANSWER / EXECUTIVE BUSY / Connected / CONNECTING / Customer Busy / Originate; "
               "CRM CallDetail.status picklist is COMPLETED / NO_ANSWER / BUSY / VOICEMAIL / CANCELLED (dialpad calls also store Initiated / Calling / Ended / Completed). "
               "Call_Type__c 'Inbound Call' / 'Outbound Call' -> CRM callType INBOUND / OUTBOUND.")
HIER = ("RoleHierarchyHelper.getReportingUsersWithLevel(OwnerId, 2): first 2 ACTIVE users walking up the owner's role hierarchy; TL = lowest level, Manager = highest level. "
        "CRM already has this resolver (salesforceFollowUpRules.resolveOwnersTlAndManager) but CallDetail has no Owner's TL / Owner's Manager field.")

def judge(r):
    src = r['sourceRef']
    line = int(src.rsplit(':', 1)[1])
    if line in (44, 45):
        return 'FIELD_MISSING_IN_CRM', f"Before insert, Call_Type__c = 'Outbound Call' AND Call_From__c != null. {HIER}"
    if line in (90, 91):
        return 'FIELD_MISSING_IN_CRM', f"Before update, Call_Type__c = 'Inbound Call' AND Lead__c != null AND Inbound_Call_Type__c == null. {HIER}"
    if line == 51:
        return 'NOT_IMPLEMENTED', ("Before insert, Call_Type__c = 'Inbound Call' AND Call_To__c != null: OwnerId = the ACTIVE User whose Phone equals Call_To__c (exact string match). "
                                   "CRM inbound telephony (telephonyIntegration.ts:180-198) creates the call with createdById = integration user and NO ownerId.")
    if line == 55:
        return 'NOT_IMPLEMENTED', ("Before insert, if OwnerId is still null: OwnerId = an active 'System Administrator' user (first returned). "
                                   "CRM leaves CallDetail.ownerId empty for inbound calls.")
    if line in (108, 110):
        return 'FIELD_MISSING_IN_CRM', ("Before update, inbound call with a Lead and no Inbound_Call_Type__c: 'Call-back Call' if the Lead has any 'Outbound Call' Call_Detail__c, else 'Fresh Call'. "
                                        "CRM CallDetail has no inbound-call-type field. " + STATUS_NOTE)
    if line == 163:
        return 'FIELD_MISSING_IN_CRM', ("After update, for a Lead with an inbound ANSWER call or an outbound call whose Status__c != 'EXECUTIVE BUSY': every Call_Detail__c of that Lead with Status__c in (BUSY, CANCEL, NOANSWER) "
                                        "and Is_Called_Back__c = false gets Is_Called_Back__c = true. CRM CallDetail has no called-back field. " + STATUS_NOTE)
    return None

rows = []
for a in apex:
    if a['field'] == '<constructor>' or a['field'].lower() == 'id':
        continue
    cls = os.path.basename(a['file']).rsplit('.', 1)[0]
    info = reach.get(cls, {})
    callers = [c for c in info.get('calledBy', []) if 'test' not in c.lower()]
    if cls == 'CallDetailTriggerHandler':
        cat, at = 'automation', 'ApexClass'
        ev = {'handleBeforeInsert': 'before insert (Call_Detail__c) via CallDetail_Trigger', 'handleBeforeUpdate': 'before update (Call_Detail__c) via CallDetail_Trigger',
              'handleAfterUpdate': 'after update (Call_Detail__c) via CallDetail_Trigger'}.get(a['method'], a['method'])
        crm_ev = 'call detail created' if 'Insert' in a['method'] else 'call detail updated (provider status / disposition)'
    elif (cls == 'mCubeController' and a['method'] == 'inboundCall') or cls == 'PulseApex':
        cat, at = 'inbound-api', 'ApexClass'
        ev, crm_ev = f"telephony provider call -> {cls}.{a['method']}", 'inbound telephony / dialler webhook'
    else:
        cat, at = 'ui-action', 'ApexClass'
        ev, crm_ev = f"user action -> {cls}.{a['method']} (invoked by: {', '.join(callers[:3])})", 'click-to-call / disposition in CRM UI'
    f = canon(a['field'])
    v = value_of(a)
    rows.append(dict(sfObject=SOBJ, sfField=f, crmObject=CRM_OBJ, crmField=CRM_MAP_CI.get(f.lower(), ''), automationType=at,
                     automationName=f"{cls}.{a['method']}", sourceRef=f"{a['file']}:{a['line']}", event=ev,
                     entryCondition=' AND '.join(re.sub(r'\s*\{\s*$', '', c) for c in a['conditions']) or '(none)', valueSet=v,
                     valueType='constant' if re.match(r"^'.*'$|^(true|false|null)$", v) else ('user/owner/hierarchy' if 'User' in v or 'admin' in v.lower() or 'level' in v.lower() else 'copy-from-field'),
                     overwriteBehaviour='only-if-blank (first-touch)' if '== null' in ' '.join(a['conditions']) and cat == 'automation' else 'always',
                     crossObject='', orderNotes='', crmEquivalentEvent=crm_ev, crmStatus='', notes='', category=cat, sfFieldType=sf_type(f)))

for r in rows:
    j = judge(r) if r['category'] == 'automation' else None
    if j is None:
        crm = r['crmField']
        j = ('NOT_IMPLEMENTED' if crm else 'FIELD_MISSING_IN_CRM',
             ('Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). ' if r['category'] == 'inbound-api'
              else 'UI action, not background automation. ') + ('' if crm else f"No CRM CallDetail field for {r['sfField']}."))
    r['crmStatus'], r['notes'] = j[0], j[1].strip()
    if r['category'] == 'automation':
        # Phase 3 approved 2026-12-02: implemented in apps/api/src/services/salesforceCallDetailRules.ts
        r['crmStatus'] = 'IMPLEMENTED_MATCH'
        r['notes'] = ('Implemented in Phase 3: salesforceCallDetailRules.ts (approved status mapping; hooks in routes/callDetails.ts, '
                      'routes/telephonyDialpad.ts, services/telephonyIntegration.ts; columns from migration 20261202090000_calldetail_salesforce_fields). '
                      'Salesforce rule: ' + r['notes'])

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
print(len(out), 'CallDetail (Call_Detail__c) rules written')

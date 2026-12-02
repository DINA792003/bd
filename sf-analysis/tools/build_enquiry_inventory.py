#!/usr/bin/env python3
"""Build the Enquiry (Salesforce Related_Source__c) part of field_value_rules.json / field_value_matrix.csv.

Inputs: work_enquiry_apex_live.json, work_reachability_enquiry.json, work_enquiry_flows.json,
crm/enquiry_fields.tsv, apps/api/src/services/enquiryFieldMap.ts (CRM destination per Salesforce field)
and the Enquiry entries of the CRM tag registry (leadEventTagging.ts).
Every judgement below quotes the Salesforce line and the CRM line it was compared with.
"""
import csv, json, os, re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(BASE)
SRC = os.path.join(BASE, 'force-app/main/default')
SOBJ, CRM_OBJ = 'Related_Source__c', 'Enquiry'
import xml.etree.ElementTree as ET
NS = '{http://soap.sforce.com/2006/04/metadata}'

apex = json.load(open(os.path.join(BASE, 'work_enquiry_apex_live.json')))
reach = json.load(open(os.path.join(BASE, 'work_reachability_enquiry.json')))
flows = json.load(open(os.path.join(BASE, 'work_enquiry_flows.json')))

# ---------------------------------------------------------------- CRM side
crm_fields = {l.split('\t')[0] for l in open(os.path.join(BASE, 'crm/enquiry_fields.tsv')) if l.strip()}
fmap_src = open(os.path.join(REPO, 'apps/api/src/services/enquiryFieldMap.ts')).read()
FIELD_MAP = {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(
    r"salesforceApiName: '([^']+)', fieldType: '[^']*', disposition: '([^']+)', destination: '([^']+)'", fmap_src)}
reg_src = open(os.path.join(REPO, 'apps/api/src/services/leadEventTagging.ts')).read()
registry = {}
for m in re.finditer(r"object: 'Enquiry',\s*salesforceField: '([^']+)',.*?status: '(\w+)'", reg_src, re.S):
    for name in m.group(1).split(' / '):
        registry[name.strip()] = m.group(2)

SF_NAMES = {n[:-15].lower(): n[:-15] for n in os.listdir(os.path.join(SRC, 'objects', SOBJ, 'fields'))}
def canon(f):
    return SF_NAMES.get(f.lower(), f)

def sf_meta(f):
    p = os.path.join(SRC, 'objects', SOBJ, 'fields', f + '.field-meta.xml')
    if not os.path.exists(p):
        return {}
    r = ET.parse(p).getroot()
    g = lambda k: (r.find(NS + k).text if r.find(NS + k) is not None else None)
    return {'type': g('type'), 'referenceTo': g('referenceTo'),
            'picklist': [v.find(NS + 'fullName').text for v in r.iter(NS + 'value') if v.find(NS + 'fullName') is not None]}

def crm_field_for(f):
    if f in FIELD_MAP:
        disp, dest = FIELD_MAP[f]
        if disp != 'unresolved' and dest != 'Not stored':
            return dest
    if 'sf_' + f in crm_fields:
        return f'customFields.sf_{f}'
    return ''

# ---------------------------------------------------------------- parsing helpers (same as the Lead builder)
def split_top(s):
    out, depth, cur, q = [], 0, '', False
    for ch in s:
        if ch == "'":
            q = not q
        if not q:
            if ch in '([{': depth += 1
            elif ch in ')]}': depth -= 1
            elif ch == ',' and depth == 0:
                out.append(cur); cur = ''; continue
        cur += ch
    if cur.strip():
        out.append(cur)
    return out

def expand(a):
    st = a['statement']
    if a['field'] == '<constructor>':
        m = re.search(r'new\s+' + SOBJ + r'\s*\((.*)\)', st, re.I | re.S)
        if m:
            for part in split_top(m.group(1)):
                if '=' in part:
                    k, v = part.split('=', 1)
                    if k.strip().lower() != 'id':
                        yield k.strip(), v.strip()
        return
    if a['field'].lower() == 'id':
        return
    m = re.search(r'(?<![\w.])' + re.escape(a['var']) + r'\s*\.\s*' + re.escape(a['field']) + r'\s*=(?!=)\s*(.+?)\s*;?\s*$', st, re.S)
    yield a['field'], (m.group(1) if m else st).strip().rstrip(';')

def value_type(v):
    s = v.strip()
    if re.match(r"^'.*'$", s) or s.lower() in ('null', 'true', 'false'):
        return 'constant'
    if 'CurrentDateTime' in s or re.search(r'now\(\)', s, re.I):
        return 'date/time'
    if re.search(r'\w+\.\w+', s) or s.startswith('{!'):
        return 'copy-from-field'
    return 'formula'

# ---------------------------------------------------------------- context
CTX = {
    'afterinsertLogic2': ('after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)',
                          'lead created (original enquiry)', 'Related_Source__c created for the new Lead'),
    'addRelatedSource': ('after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)',
                         'related enquiry created on the existing Lead (re-opened / re-engaged)', 'Related_Source__c created on the Main Lead; incoming Lead deleted'),
    'addRelatedSource2': ('after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)',
                          'related enquiry created (duplicate inside one bulk import)', 'Related_Source__c created on the first Lead of the batch'),
}

def judgement(r):
    f, m, v = r['sfField'], r['automationName'].split('.')[-1], r['valueSet']
    new_lead = m == 'afterinsertLogic2'
    dup = m in ('addRelatedSource', 'addRelatedSource2')
    if f == 'Lead__c':
        return 'IMPLEMENTED_MATCH', 'Enquiry.leadId = the new Lead (original) or the existing Main Lead (duplicate) - enquiryProcessing.ts:470-472, 996-998.'
    if f in ('Email__c', 'Secondary_Email__c', 'Sub_Source__c', 'Tertiary_Phone__c'):
        return 'IMPLEMENTED_MATCH', 'Copied from the incoming enquiry (enquiryProcessing.ts createEnquiryInTransaction calls).'
    if f == 'Campaign__c':
        return 'IMPLEMENTED_MATCH', 'Incoming Campaign__c -> Enquiry.campaignId / campaign (enquiryProcessing.ts:477-478, 1001-1002).'
    if f == 'Allocated_Project__c':
        if new_lead:
            return 'IMPLEMENTED_MATCH', 'Incoming Allocated_Project__c -> Enquiry.projectId (validated project) and Enquiry.attributes.Allocated_Project__c from the new Lead custom fields (enquiryProcessing.ts:1022).'
        return 'IMPLEMENTED_MATCH', "Fixed in Phase 3 (approved): the matched enquiry now takes Enquiry.attributes.Allocated_Project__c from the INCOMING enquiry, blank included (extractMatchedEnquiryAttributes, enquiryFieldMap.ts; enquiryProcessing.ts:497). Before: copied from the existing Main Lead."
    if f == 'Description__c':
        return 'IMPLEMENTED_MATCH', "Salesforce copies the incoming Lead.Last_Comment__c (the comment captured with the enquiry); CRM copies the incoming enquiry description (enquiryProcessing.ts:493, 1019)."
    if f == 'Source__c':
        return 'IMPLEMENTED_MISMATCH', "Value format: Salesforce stores the incoming Lead_source__c picklist label (after the 'fb'/'ig' alias, e.g. 'Website'); CRM stores the canonicalised code (canonicalizeLeadSource, e.g. 'WEBSITE') - same root cause as the Lead source mismatch."
    if f in ('Phone__c', 'Secondary_Phone__c'):
        return 'IMPLEMENTED_MISMATCH', "Salesforce copies the phone AFTER RelatedSourceHandler.checkMobileNumber stripped '+' and the country code (national number); CRM stores the number as supplied / normalised. Same root cause as the Lead Country_Code__c mismatch."
    if f in ('Country_Code__c', 'Secondary_Contry_Code__c'):
        return 'IMPLEMENTED_MISMATCH', "Salesforce copies the code DERIVED by checkMobileNumber (Country_Code_Mapping__mdt, default '91'); CRM stores the supplied code. Same root cause as the Lead Country_Code__c mismatch."
    if f == 'Campaign_std__c':
        return 'DEPENDENCY_MISSING', 'Lookup to Campaign (the Id resolved by RelatedSourceHandler.campaignMethod). CRM has no Campaign object; it keeps the campaign text/ID in Enquiry.campaign / campaignId.' + (' Not set by addRelatedSource2 (bulk-batch duplicate).' if False else '')
    if f == 'Sub_Campaign__c':
        return 'DEPENDENCY_MISSING', 'Lookup to Sub_Campaign__c. CRM has no Sub Campaign object.'
    if f == 'Sub_Campaign_Name__c':
        return 'IMPLEMENTED_MISMATCH', "Salesforce writes the incoming Sub_Campaign_ID__c (the ID) into Sub_Campaign_Name__c (RelatedSourceHandler.cls:237/297/395). CRM maps Sub_Campaign_Name__c to Enquiry.subCampaign and fills it with the sub-campaign display name; the ID goes to Enquiry.subCampaignId."
    if f == 'type_of_lead__c':
        if new_lead:
            return 'IMPLEMENTED_MATCH', 'Copied from the incoming Lead Type_of_lead__c; CRM copies sf_type_of_lead__c from the new Lead custom fields into Enquiry.attributes (enquiryProcessing.ts:1022, enquiryFieldMap.ts).'
        return 'IMPLEMENTED_MATCH', "Fixed in Phase 3 (approved): the matched enquiry now takes Enquiry.attributes.type_of_lead__c from the INCOMING enquiry, blank included (extractMatchedEnquiryAttributes, enquiryFieldMap.ts; enquiryProcessing.ts:497). Before: copied from the existing Main Lead."
    if f == 'Lead_Type__c':
        return 'IMPLEMENTED_MATCH', "Main Lead status in ('Abandoned','Recovery - Pre Sales','Recovery - Sales','Recovery Followup') -> 'Re-Opened', else 'Re-Engaged' (RelatedSourceHandler.cls:303-307). CRM Enquiry.leadType RE_OPENED / RE_ENGAGED from classifyMatchedLeadLifecycle with the same LOST_STATUSES (enquiryProcessing.ts:464-468). Value format differs (enum vs picklist label)."
    if f == 'Channel_Partner__c':
        return 'IMPLEMENTED_MISMATCH', 'Salesforce copies the incoming Channel_Partner__c only on DUPLICATE enquiries (RelatedSourceHandler.cls:300, 398); the original enquiry of a new Lead never gets it (afterinsertLogic2:222-240 has no Channel_Partner__c line). CRM writes Enquiry.channelPartner on every enquiry, including the original (enquiryProcessing.ts:494, 1020). Salesforce field is a lookup to Channel_Partner__c (CRM has no such object; stores the raw string).'
    if f in ('Site_visit_Date_time__c', 'Site_visit_Project__c'):
        return 'NOT_IMPLEMENTED', ("Suspected Salesforce bug - needs your decision before implementing: get_the_related_source has NO Lead filter. It takes the first Related_Source__c in the whole org with Site_Visit_Validity__c (= CreatedDate + 15) >= now, sorted ascending - i.e. the oldest enquiry created in the last 15 days for ANY lead - and credits the completed site visit to it. "
                                   "CRM: no equivalent; sf_Site_visit_Project__c exists on Enquiry, Site_visit_Date_time__c is only an imported attribute.")
    return None

rows = []
for a in apex:
    cls = os.path.basename(a['file']).rsplit('.', 1)[0]
    method = a['method']
    info = reach.get(cls, {})
    if cls == 'RelatedSourceHandler' and method in CTX:
        ev, crm_ev, cross = CTX[method]
        at, cat = 'ApexClass', 'automation'
    else:
        callers = [c for c in info.get('calledBy', []) if 'test' not in c.lower()]
        ev, crm_ev, cross = f"user action -> {cls}.{method} (invoked by: {', '.join(callers[:3])})", 'user action in CRM UI', ''
        at, cat = 'ApexClass', 'ui-action'
    conds = [re.sub(r'\s*\{\s*$', '', c) for c in a['conditions']]
    for field, v in expand(a):
        field = canon(field)
        rows.append(dict(sfObject=SOBJ, sfField=field, crmObject=CRM_OBJ, crmField=crm_field_for(field),
                         automationType=at, automationName=f'{cls}.{method}', sourceRef=f"{a['file']}:{a['line']}",
                         event=ev, entryCondition=' AND '.join(conds) or '(none - every record created here)', valueSet=v,
                         valueType=value_type(v), overwriteBehaviour='set on create (new record)' if cat == 'automation' else ('only-if-blank (first-touch)' if '== null' in ' '.join(conds) else 'always'),
                         crossObject=cross, orderNotes='Related_Source__c is inserted by the Lead after-insert trigger (RelatedSourceHandler.cls:259-261), after the Lead before-insert logic has normalised phone/source/campaign.' if cat == 'automation' else '',
                         crmEquivalentEvent=crm_ev, crmStatus='', notes='', category=cat, sfFieldType=sf_meta(field).get('type') or ''))

for fw in flows:
    v = fw['value']
    rows.append(dict(sfObject=SOBJ, sfField=fw['field'], crmObject=CRM_OBJ, crmField=crm_field_for(fw['field']),
                     automationType='Flow(Record-Triggered)', automationName=f"{fw['flow']}.{fw['element']}",
                     sourceRef=f"{fw['file']} element '{fw['element']}' ({fw['elementLabel']}); lookup 'get_the_related_source'",
                     event=f"after save insert / update ({fw['startObject']})",
                     entryCondition='entry: ' + ' '.join(fw['entryFilters']) + " ; target: first Related_Source__c WHERE Site_Visit_Validity__c >= $Flow.CurrentDateTime ORDER BY Site_Visit_Validity__c ASC (no Lead filter)",
                     valueSet=v, valueType=value_type(v), overwriteBehaviour='always', crossObject='Related_Source__c updated from Site_Visit__c',
                     orderNotes='After-save Flow on Site_Visit__c: runs after SiteVisitTrigger after-update.',
                     crmEquivalentEvent='site visit completed', crmStatus='', notes='', category='automation', sfFieldType=sf_meta(fw['field']).get('type') or ''))

for r in rows:
    j = judgement(r) if r['category'] == 'automation' else None
    if j is None:
        if not r['crmField']:
            j = ('FIELD_MISSING_IN_CRM', f"No CRM destination for {r['sfField']} (enquiryFieldMap.ts / Enquiry FieldDefinitions).")
        else:
            j = ('NOT_IMPLEMENTED', 'UI action (Aura call panel) back-fills a missing country code with 91 on the Lead\'s Related Sources; not background automation.' if r['category'] == 'ui-action' else '')
    r['crmStatus'], r['notes'] = j
    lit = re.match(r"^'(.*)'$", r['valueSet'].strip())
    pk = sf_meta(r['sfField']).get('picklist')
    if lit and pk:
        r['notes'] += f" Picklist value '{lit.group(1)}' {'is' if lit.group(1) in pk else 'is NOT'} in the Salesforce picklist."
    if r['sfField'] == 'Campaign_std__c' and r['automationName'].endswith('addRelatedSource2'):
        r['notes'] += ' (Not reached: addRelatedSource2 does not set Campaign_std__c.)'

# fields Salesforce does NOT set on a given path (the CRM does) -> explicit rows so they are not missed
COLS = ['sfObject', 'sfField', 'crmObject', 'crmField', 'automationType', 'automationName', 'sourceRef', 'event', 'entryCondition', 'valueSet',
        'valueType', 'overwriteBehaviour', 'crossObject', 'orderNotes', 'crmEquivalentEvent', 'crmStatus', 'notes', 'category', 'sfFieldType']
rows.sort(key=lambda r: ({'automation': 0, 'ui-action': 1}[r['category']], r['sfField'].lower(), r['sourceRef']))
out = [{k: r.get(k, '') for k in COLS} for r in rows]

jp = os.path.join(BASE, 'field_value_rules.json')
existing = [x for x in json.load(open(jp)) if x.get('sfObject') != SOBJ]
json.dump(existing + out, open(jp, 'w'), indent=1)
with open(os.path.join(BASE, 'field_value_matrix.csv'), 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=COLS)
    w.writeheader()
    for x in existing + out:
        w.writerow({k: x.get(k, '') for k in COLS})
print(len(out), 'Enquiry (Related_Source__c) rules written')

#!/usr/bin/env python3
"""Build field_value_rules.json / field_value_matrix.csv for the Lead object.

Inputs (all produced by Phase 1 in ./sf-analysis):
  work_lead_apex_live.json   Apex assignments reachable from a live entry point
  work_reachability.json     how each class is invoked
  work_lead_flows.json       Flow writes to Lead (active versions only)
  force-app/.../approvalProcesses + workflows   approval field updates
  crm/lead_fields.tsv        CRM FieldDefinitions for Lead (tenant DCT-RE)
  ../apps/api/src/services/leadEventTagging.ts   CRM tag registry

Every row quotes its Salesforce source (file:line or Flow element). Status decisions
that need human judgement are in ASSESS below, each with the reason written out.
"""
import csv, json, os, re, sys
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'force-app/main/default')
NS = '{http://soap.sforce.com/2006/04/metadata}'
REPO = os.path.dirname(BASE)

def j(p):
    return json.load(open(os.path.join(BASE, p)))

apex = j('work_lead_apex_live.json')
reach = j('work_reachability.json')
flows = j('work_lead_flows.json')

# ---------------------------------------------------------------- CRM side
crm_fields = {}
for line in open(os.path.join(BASE, 'crm/lead_fields.tsv')):
    p = line.rstrip('\n').split('\t')
    crm_fields[p[0]] = {'type': p[1], 'active': p[2] == 't', 'lookupObject': p[3], 'lookupField': p[4]}
crm_lower = {k.lower(): k for k in crm_fields}

NATIVE = {  # Salesforce standard Lead field -> native CRM Lead column
    'Email': 'Lead.email', 'OwnerId': 'Lead.ownerId', 'LastName': 'Lead.lastName', 'FirstName': 'Lead.firstName',
    'Company': 'Lead.company', 'Description': 'Lead.description', 'Phone': 'Lead.phone', 'Rating': 'Lead.rating',
    'Status': 'Lead.status', 'Industry': 'Lead.industry',
    'Phone__c': 'Lead.phone',  # SF primary mobile (custom) -> CRM native primary phone; mapping noted on each row
}
# Apex is case-insensitive: map every spelling to the metadata API name
SF_NAMES = {n[:-len('.field-meta.xml')].lower(): n[:-len('.field-meta.xml')] for n in os.listdir(os.path.join(SRC, 'objects/Lead/fields'))}
SF_NAMES.update({k.lower(): k for k in NATIVE})
def canon(f):
    return SF_NAMES.get(f.lower(), f)

reg_src = open(os.path.join(REPO, 'apps/api/src/services/leadEventTagging.ts')).read()
registry = {}
for m in re.finditer(r"\{\s*object: '(\w+)',\s*salesforceField: '([^']+)',.*?status: '(\w+)',\s*\}", reg_src, re.S):
    if m.group(1) == 'Lead':
        registry[m.group(2)] = m.group(3)

# fields the CRM writes in code although they are not registry entries (leadEventTagging.ts)
code_block = reg_src[reg_src.find('export function buildLeadFollowUpTagUpdates'):]
crm_code_fields = set(re.findall(r'updates\.(\w+)\s*=', code_block)) | set(re.findall(r'\b(\w+__c):', code_block))

JSON_ONLY = set()  # fields the CRM writes as customFields keys although no Lead FieldDefinition exists

def crm_field_for(f):
    if f in NATIVE:
        return NATIVE[f]
    k = ('sf_' + f).lower()
    if k in crm_lower:
        return 'customFields.' + crm_lower[k]
    if f in registry or f in crm_code_fields:
        JSON_ONLY.add(f)
        return f'customFields.sf_{f} (JSON key only - no Lead FieldDefinition)'
    return None

# ---------------------------------------------------------------- SF metadata
def sf_field_meta(f):
    p = os.path.join(SRC, 'objects/Lead/fields', f + '.field-meta.xml')
    if not os.path.exists(p):
        return {}
    r = ET.parse(p).getroot()
    g = lambda k: (r.find(NS + k).text if r.find(NS + k) is not None else None)
    vals = [v.find(NS + 'fullName').text for v in r.iter(NS + 'value') if v.find(NS + 'fullName') is not None]
    return {'type': g('type'), 'referenceTo': g('referenceTo'), 'picklist': vals, 'formula': g('formula')}

# ---------------------------------------------------------------- context per entry point
def rest_mapping(cls):
    s = open(os.path.join(SRC, 'classes', cls + '.cls'), errors='replace').read()
    m = re.search(r"@RestResource\s*\(\s*urlMapping\s*=\s*'([^']+)'", s, re.I)
    return m.group(1) if m else None

TRIG_USAGE = {t['Name']: t for t in j('queries/active_triggers.json')['result']['records']}

def trigger_event(conds, default, trig=None):
    t = ' '.join(conds).lower().replace(' ', '')
    phase = 'before' if 'isbefore' in t else 'after' if 'isafter' in t else None
    ops = [o for o in ('insert', 'update', 'delete', 'undelete') if f'is{o}' in t]
    if phase and not ops and trig in TRIG_USAGE:
        # branch only tests the phase: every operation the trigger is active for in that phase
        u = TRIG_USAGE[trig]
        ops = [o for o in ('insert', 'update', 'delete', 'undelete') if u.get(f'Usage{phase.capitalize()}{o.capitalize()}')]
    if phase and ops:
        return f"{phase} {' / '.join(ops)}"
    return default

CLASS_CTX = {
    # (class, method) -> (automationType, category, event, crmEquivalentEvent, crossObject, orderNotes)
    ('RelatedSourceHandler', 'checkMobileNumber'): ('ApexClass', 'automation', 'before insert (Lead) via SLeadTrigger:13', 'lead created (before DB write)', '', 'Runs first in before-insert, before duplicateCheck2 and campaignMethod; gated by Label.Enable_Trigger and Utility.runLeadTrigger'),
    ('RelatedSourceHandler', 'duplicateCheck2'): ('ApexClass', 'automation', 'before insert (Lead) via SLeadTrigger:14', 'lead created / duplicate detected', '', 'Marks the incoming duplicate Lead; after-insert afterinsertLogic2 then deletes it and updates the Main Lead'),
    ('RelatedSourceHandler', 'campaignMethod'): ('ApexClass', 'automation', 'before insert (Lead) via SLeadTrigger:15', 'lead created', '', 'Runs before the profile-based round-robin block in SLeadTrigger'),
    ('RelatedSourceHandler', 'addRelatedSource'): ('ApexClass', 'automation', 'after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)', 'related enquiry created on existing Lead (duplicate phone)', 'Related_Source__c inserted; incoming duplicate Lead deleted; Main Lead updated', 'DML update of the Main Lead re-fires SLeadTrigger (before/after update): Lead_Status__c -> New Enquiry with Lead_Assigned__c=false re-enters round robin (SLeadTrigger:181)'),
    ('RelatedSourceHandler', 'addRelatedSource2'): ('ApexClass', 'automation', 'after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)', 'related enquiry created (duplicate inside one bulk import)', 'Related_Source__c inserted; later Lead of the batch deleted; first Lead updated', 'DML update re-fires SLeadTrigger before/after update'),
    ('RoundRobinHandler', 'GeneralLeadAssignment'): ('ApexClass', 'automation', "round-robin called from SLeadTrigger before insert (:87 Channel Partner, :93 Pre Sales, :109 Sales when General_Setup__c.Lead_Assignment__c='General RoundRobin'), before update (:331 New Enquiry, :458 Recovery when Recovery_Lead_Assignment__c='General RoundRobin')", 'lead assigned by round robin', 'Round_Robin_Member__c last-assigned time updated', "Org setting today: Lead_Assignment__c='Custom RoundRobin' (so Pre Sales/Sales use assignLead), Recovery_Lead_Assignment__c='General RoundRobin'"),
    ('RoundRobinHandler', 'assignLead'): ('ApexClass', 'automation', "round-robin called from SLeadTrigger before insert (:96 Pre Sales, :112 Sales) and before update (:334 New Enquiry, :417 SVC push, :461 Recovery) when the General_Setup__c setting is not 'General RoundRobin'; also from Batch_PresalesLeadShuffle, greController/greLaunchController, SiteVisitTrigger", 'lead assigned by round robin (project + lead source queue)', 'Round_Robin_Member__c last-assigned time updated', "Org setting today: Lead_Assignment__c='Custom RoundRobin' -> this method handles new Pre Sales/Sales leads"),
    ('RoundRobinHandler', 'assignUnqualifiedLeads'): ('ApexClass', 'automation', 'round-robin for unqualified leads (callers: see work_reachability.json)', 'lead assigned by round robin', 'Round_Robin_Member__c updated', ''),
    ('RoundRobinHandler', 'assignToQueaue'): ('ApexClass', 'automation', 'round-robin queue assignment (called from PreSalesRoundRobinInvoker - Invocable)', 'lead assigned by round robin', 'Round_Robin_Member__c updated', ''),
    ('FollowUpTriggerHandler', 'updateFollowupScheduled'): ('ApexClass', 'automation', 'after insert / update / delete / undelete (Follow_up__c) via FollowUpTrigger:189', 'follow-up created / updated / deleted / undeleted', 'Lead updated from Follow_up__c', 'Runs after the Followup_Count__c update in FollowUpTrigger:184'),
    ('SiteVisitTriggerHandler', 'handleAfterUpdate'): ('ApexClass', 'automation', 'after update (Site_Visit__c) via SiteVisitTrigger', 'site visit completed / cancelled / rescheduled / missed (any status change away from Scheduled)', 'Lead updated from Site_Visit__c', ''),
    ('CallDetailTriggerHandler', 'handleAfterInsert'): ('ApexClass', 'automation', 'after insert (Call_Detail__c) via CallDetail_Trigger', 'call detail created', 'Lead updated from Call_Detail__c', ''),
    ('CallDetailTriggerHandler', 'callDetailsTAT'): ('ApexClass', 'automation', 'after insert (Call_Detail__c) via CallDetail_Trigger -> handleAfterInsert -> callDetailsTAT', 'call detail created', 'Lead updated from Call_Detail__c', ''),
    ('Batch_PresalesLeadShuffle', 'execute'): ('Batch', 'automation', 'batch execute (scheduled by SchedulePresalesLeadShuffleBatch)', 'scheduled job: pre-sales lead shuffle', '', 'Setting Lead_Assigned__c=false makes the following update eligible for round robin'),
    ('BulkLeadOwnerChange', 'presaleOwnerChange'): ('Invocable', 'ui-action', 'invoked from screen Flow Bulk_Leads_Owner_Change (user action)', 'bulk owner change by user', '', ''),
}

def ctx_for(a):
    f, m = a['file'], a['method']
    if f.startswith('triggers/'):
        trig = os.path.basename(f)[:-8]
        obj = {'SLeadTrigger': 'Lead', 'FollowUpTrigger': 'Follow_up__c', 'SiteVisitTrigger': 'Site_Visit__c', 'BookingTrigger': 'Booking__c'}.get(trig, trig)
        ev = trigger_event(a['conditions'], 'trigger', trig)
        cross = '' if obj == 'Lead' else f'Lead updated from {obj}'
        crm = {
            'Lead': {'before insert': 'lead created (before DB write)', 'before update': 'lead updated (before DB write)', 'after update': 'lead updated (after write)', 'after insert': 'lead created (after write)'},
            'Follow_up__c': {}, 'Site_Visit__c': {}, 'Booking__c': {},
        }[obj].get(ev, '')
        if obj == 'Follow_up__c':
            crm = 'follow-up created / updated / deleted / undeleted'
        if obj == 'Site_Visit__c':
            crm = {'before insert': 'site visit scheduled', 'before update': 'site visit completed', 'after insert': 'site visit scheduled / rescheduled (any visit inserted)'}.get(ev, 'site visit event')
        if obj == 'Booking__c':
            crm = 'booking created / updated / deleted / undeleted'
        note = 'Gated by Label.Enable_Trigger=TRUE and Utility.runLeadTrigger' if obj == 'Lead' else ('Gated by Label.Enable_SV_Trigger=TRUE' if obj == 'Site_Visit__c' else '')
        if obj == 'Lead' and ev.startswith('before'):
            note += '; before-save: runs before validation rules and before the record-triggered before-save Flows'
        if obj == 'Lead' and ev.startswith('after'):
            note += '; separate DML update -> re-fires SLeadTrigger'
        if obj != 'Lead':
            note += ('; ' if note else '') + 'DML update on Lead fires SLeadTrigger (before/after update) and Lead record-triggered Flows'
        return ('ApexTrigger', 'automation', f'{ev} ({obj})', crm, cross, note)
    cls = os.path.basename(f)[:-4]
    if (cls, m) in CLASS_CTX:
        return CLASS_CTX[(cls, m)]
    info = reach.get(cls, {})
    kinds = info.get('kinds', [])
    callers = [c for c in info.get('calledBy', []) if 'test' not in c.lower()]
    if 'REST resource' in kinds:
        return ('ApexClass', 'inbound-api', f"inbound REST call {rest_mapping(cls)} -> {cls}.{m}", 'lead created / updated by external API', '', '')
    if 'webservice' in kinds and not callers:
        return ('ApexClass', 'inbound-api', f'webservice {cls}.{m}', 'external API', '', '')
    if any(c.startswith('trigger') for c in callers):
        return ('ApexClass', 'automation', f"{cls}.{m} called from {', '.join(c for c in callers if c.startswith('trigger'))}", 'see caller', '', '')
    ui = ', '.join(callers[:4]) if callers else 'no UI reference found'
    return ('ApexClass', 'ui-action', f'user action -> {cls}.{m} (invoked by: {ui})', 'user action in CRM UI', '', '')

# ---------------------------------------------------------------- value parsing
def split_top(s):
    out, depth, cur, q = [], 0, '', False
    for ch in s:
        if ch == "'":
            q = not q
        if not q:
            if ch in '([{':
                depth += 1
            elif ch in ')]}':
                depth -= 1
            elif ch == ',' and depth == 0:
                out.append(cur); cur = ''; continue
        cur += ch
    if cur.strip():
        out.append(cur)
    return out

def expand(a):
    """Yield (field, valueExpr, statement) from an extracted assignment."""
    st = a['statement']
    if a['field'] == '<constructor>':
        m = re.search(r'new\s+Lead\s*\((.*)\)', st, re.I | re.S)
        if not m:
            return
        inner = m.group(1)
        # cut at the matching paren of new Lead(
        depth, end = 0, len(inner)
        for i, ch in enumerate(inner):
            if ch == '(':
                depth += 1
            elif ch == ')':
                if depth == 0:
                    end = i; break
                depth -= 1
        for part in split_top(inner[:end]):
            if '=' in part:
                k, v = part.split('=', 1)
                k = k.strip()
                if k.lower() != 'id' and re.match(r'^\w+$', k):
                    yield k, v.strip(), st
        return
    if a['field'].startswith('<put:'):
        m = re.search(r"\.put\(\s*'(\w+)'\s*,\s*(.+?)\)\s*;?$", st)
        if m:
            yield m.group(1), m.group(2), st
        return
    if a['field'].lower() == 'id':
        return
    m = re.search(r'(?<![\w.])' + re.escape(a['var']) + r'(?:\s*\.\s*get\s*\([^;]*?\)|\s*\[[^\]]*\])?\s*\.\s*' + re.escape(a['field']) + r'\s*[+\-]?=(?!=)\s*(.+?)\s*;?\s*$', st, re.S)
    v = m.group(1) if m else st
    yield a['field'], v.strip().rstrip(';'), st

def value_type(v, field):
    s = v.strip()
    sl = s.lower()
    if sl in ('null', "''"):
        return 'constant'
    if re.match(r"^'.*'$", s) or sl in ('true', 'false') or re.match(r'^-?\d+(\.\d+)?$', s):
        return 'constant'
    if 'getrecordtypeinfosbyname' in sl:
        return 'constant'
    if re.search(r'system\.now|datetime\.now|system\.today|date\.today', sl) and 'gettime()' not in sl:
        return 'date/time'
    if 'userinfo.getuserid' in sl or re.search(r'ownerid|\.user__c\b|member\.|projectque\[|userlist\[', sl):
        return 'user/owner/hierarchy'
    if re.search(r'count', sl) and not '.' in sl.replace('.get(', ''):
        return 'aggregate'
    if re.search(r'count', sl):
        return 'aggregate'
    if 'gettime()' in sl or re.search(r'[+\-*/]', s.replace('->', '')):
        return 'formula'
    if re.search(r'\w+\.\w+', s):
        return 'copy-from-field'
    return 'formula'

def overwrite(field, v, conds, vt):
    c = ' '.join(conds)
    if re.search(r'\.' + re.escape(field) + r'\s*==\s*null', c, re.I):
        return 'only-if-blank (first-touch)'
    if vt == 'aggregate':
        return 'recalculate'
    if v.strip().lower() in ('null', "''"):
        return 'always (clears value)'
    if field.lower().startswith(('last_', 'last')):
        return 'replace (last-touch)'
    return 'always'

def clean_cond(h):
    h = re.sub(r'\s*\{\s*$', '', h.strip())
    return h

def rtype_name(v):
    m = re.search(r"get\('([^']+)'\)\.getRecordTypeId", v)
    return f"RecordType '{m.group(1)}'" if m else v

# ---------------------------------------------------------------- judgement table
# Each entry: (predicate on row) -> (status, notes). First match wins. Only used for fields the
# CRM already handles (registry or code); everything else falls through to the generic rules.
LOST = "('Abandoned','Recovery - Pre Sales','Recovery - Sales','Recovery Followup')"
RE_OPEN = lambda r: r['automationName'].startswith('RelatedSourceHandler.addRelatedSource') and 'Main_lead_status__c' in r['entryCondition'] and 'else of' not in r['entryCondition'].split('Main_lead_status__c')[0][-12:]

def is_reopen(r):
    return r['automationName'] == 'RelatedSourceHandler.addRelatedSource' and "Main_lead_status__c == 'Abandoned'" in r['entryCondition'] and not r['entryCondition'].strip().startswith('else')

def is_reengage(r):
    return r['automationName'] == 'RelatedSourceHandler.addRelatedSource' and r['entryCondition'].strip().startswith('else')

def src(r):
    return r['automationName']

ASSESS = {
    'Lead_Type__c': [
        (lambda r: src(r).startswith('RelatedSourceHandler.addRelatedSource'), 'IMPLEMENTED_MATCH',
         f"CRM classifyMatchedLeadLifecycle uses LOST_STATUSES = {LOST}, the same list as RelatedSourceHandler.cls:320; 'Fresh' on new leads is the Salesforce picklist default (Lead_Type__c default=Fresh), not automation."),
    ],
    'Lead_source__c': [
        (is_reopen, 'IMPLEMENTED_MISMATCH', 'Salesforce copies the incoming source to the Main Lead ONLY on the Re-Opened branch (RelatedSourceHandler.cls:303/343). CRM buildLeadEnquiryAttributionUpdates (leadEventTagging.ts:826-827) overwrites Lead_source__c on EVERY processed enquiry, including Re-Engaged ones. Salesforce also copies null/blank; CRM skips blank.'),
        (lambda r: 'SLeadTrigger' in src(r) and "'fb'" in r['entryCondition'] + r['valueSet'] + r['entryCondition'], 'NOT_IMPLEMENTED', "CRM has no 'fb'->'Facebook' / 'ig'->'Instagram' normalisation (grep found none)."),
    ],
    'Sub_Source__c': [
        (is_reopen, 'IMPLEMENTED_MISMATCH', 'Salesforce copies Sub_Source__c to the Main Lead ONLY on Re-Opened (RelatedSourceHandler.cls:344). CRM overwrites on every processed enquiry with a non-empty sub-source (leadEventTagging.ts:831-832).'),
    ],
    'Campaign__c': [
        (is_reopen, 'IMPLEMENTED_MISMATCH', 'Salesforce copies Campaign__c to the Main Lead ONLY on Re-Opened (RelatedSourceHandler.cls:346). CRM writes it on every processed enquiry with a campaign ID (leadEventTagging.ts:841).'),
    ],
    'Allocated_Project__c': [
        (is_reopen, 'IMPLEMENTED_MISMATCH', 'Salesforce copies Allocated_Project__c ONLY on Re-Opened and copies null too (RelatedSourceHandler.cls:341). CRM writes it on every enquiry that has a project and never clears it (leadEventTagging.ts:843).'),
    ],
    'Country_Code__c': [
        (lambda r: src(r) == 'RelatedSourceHandler.checkMobileNumber', 'IMPLEMENTED_MISMATCH', "Salesforce DERIVES the code: strips a leading '+', matches '91' or any CountryCode__c in Country_Code_Mapping__mdt (227 records) against the phone prefix, removes it from Phone__c; defaults to '91' when Phone__c is set and Country__c is blank/India. CRM only copies the supplied Lead.countryCode on creation (registry 'Lead.countryCode on original Lead creation')."),
    ],
    'Country__c': [
        (lambda r: src(r) == 'RelatedSourceHandler.checkMobileNumber', 'IMPLEMENTED_MISMATCH', 'Salesforce sets Country__c = Country_Code_Mapping__mdt.Label for the derived code (227 records). CRM copies the supplied Lead.country. CRM has only a 15-entry COUNTRY_DIAL_CODES map (packages/shared/src/index.ts:476) - the code->country table is missing.'),
    ],
    'Secondary_Country_Code__c': [
        (lambda r: src(r) == 'RelatedSourceHandler.checkMobileNumber', 'IMPLEMENTED_MISMATCH', "Salesforce derives it from a '+'-prefixed Secondary_Phone__c via Country_Code_Mapping__mdt, else defaults '91'. CRM copies Enquiry.secondaryCountryCode as supplied."),
    ],
    'Secondary_Phone__c': [
        (lambda r: src(r) == 'RelatedSourceHandler.checkMobileNumber', 'IMPLEMENTED_MISMATCH', "Salesforce strips '+' and the country code from Secondary_Phone__c before save. CRM stores Enquiry.secondaryPhone as supplied."),
    ],
    'First_Source_Of_Enquiry__c': [
        (lambda r: 'SLeadTrigger' in src(r), 'IMPLEMENTED_MATCH', 'New lead: First = Lead_source__c (SLeadTrigger:80). CRM sets it when blank, which is always true for a new Lead.'),
        (lambda r: src(r) == 'RelatedSourceHandler.addRelatedSource2', 'IMPLEMENTED_MISMATCH', 'Bulk-batch duplicate: Salesforce OVERWRITES First_Source_Of_Enquiry__c on the first Lead with that Lead\'s own Lead_source__c (RelatedSourceHandler.cls:403) - no blank check. CRM is only-if-blank. Values only differ if the field was edited between insert and this after-insert step.'),
    ],
    'First_Sub_Source__c': [
        (lambda r: 'SLeadTrigger' in src(r), 'IMPLEMENTED_MISMATCH', 'Salesforce copies Sub_Source__c even when null (SLeadTrigger:81). CRM only writes when the sub-source is non-empty, so a later enquiry with a sub-source fills the "first" value in CRM but never in Salesforce.'),
        (lambda r: src(r) == 'RelatedSourceHandler.addRelatedSource2', 'IMPLEMENTED_MISMATCH', 'Overwrites with mainContact.Sub_Source__c (RelatedSourceHandler.cls:404), no blank check; CRM is only-if-blank and non-empty.'),
    ],
    'Last_Source_Of_Enquiry__c': [
        (lambda r: 'SLeadTrigger' in src(r), 'IMPLEMENTED_MATCH', 'New lead: Last = Lead_source__c (SLeadTrigger:78).'),
        (lambda r: src(r).startswith('RelatedSourceHandler.addRelatedSource'), 'IMPLEMENTED_MATCH', 'Duplicate enquiry: Last = incoming Lead_source__c (RelatedSourceHandler.cls:314/405) for both Re-Opened and Re-Engaged. Note: Salesforce copies null too; CRM skips an empty source.'),
    ],
    'Last_Sub_Source__c': [
        (lambda r: 'SLeadTrigger' in src(r), 'IMPLEMENTED_MATCH', 'New lead: Last = Sub_Source__c (SLeadTrigger:79). Salesforce copies null too, but on a brand-new Lead that leaves the field blank, which is the same result as the CRM skipping an empty value.'),
        (lambda r: src(r).startswith('RelatedSourceHandler.addRelatedSource'), 'IMPLEMENTED_MISMATCH', 'Salesforce replaces Last_Sub_Source__c with the incoming value EVEN WHEN NULL (RelatedSourceHandler.cls:315/406), clearing it. CRM keeps the previous value when the new sub-source is empty.'),
    ],
    'First_Campaign__c': [
        (lambda r: src(r) == 'RelatedSourceHandler.campaignMethod', 'IMPLEMENTED_MISMATCH', 'Salesforce stores the matched ACTIVE Campaign record Id (Campaign.Name or Campaign_ID__c = Lead.Campaign__c) - not the campaign text - and only when such a Campaign exists (RelatedSourceHandler.cls:157,175). CRM stores Enquiry.campaign text when blank. Needs the Campaign object.'),
    ],
    'Last_Campagin__c': [
        (lambda r: src(r) == 'RelatedSourceHandler.campaignMethod', 'IMPLEMENTED_MISMATCH', 'New lead: Salesforce stores the matched active Campaign record Id (RelatedSourceHandler.cls:176). CRM stores campaign text.'),
        (lambda r: src(r).startswith('RelatedSourceHandler.addRelatedSource'), 'IMPLEMENTED_MISMATCH', 'Duplicate enquiry: Salesforce stores the raw incoming Campaign__c text, including null (RelatedSourceHandler.cls:316/407) - so Last_Campagin__c holds a Campaign Id after creation but a campaign code after a duplicate. CRM always stores Enquiry.campaign text and skips empty.'),
    ],
    'Followup_Count__c': [
        (lambda r: 'FollowUpTrigger' in src(r), 'IMPLEMENTED_MATCH', 'COUNT(Follow_up__c) for the Lead, all statuses (FollowUpTrigger:149); recalculated after insert/undelete, SLead change, status change, delete. CRM recalculates followUps.length after every FollowUp change.'),
    ],
    'Next_follow_up_Date__c': [
        (lambda r: 'FollowUpTrigger' in src(r) and 'OldFUP' in r['entryCondition'], 'IMPLEMENTED_MISMATCH', 'Salesforce CLEARS Next_follow_up_Date__c whenever any follow-up\'s Status__c changes (FollowUpTrigger:119-122,174-175) and does not recalculate. CRM recalculates the earliest remaining scheduled dueDate.'),
        (lambda r: 'FollowUpTrigger' in src(r), 'IMPLEMENTED_MISMATCH', "Salesforce sets it only when a follow-up is INSERTED with Status__c='Scheduled' AND the Lead status is 'New Enquiry' or 'Recovery - Pre Sales'/'Recovery - Sales' (FollowUpTrigger:105-107,137-141,164,167). For other Lead statuses it is not updated; a date change without a status change does not update it. CRM recalculates the earliest scheduled dueDate on every follow-up change. (Only one Scheduled follow-up per Lead is allowed - FollowUpTrigger:33.)"),
    ],
    'Lead_Status__c': [
        (lambda r: 'FollowUpTrigger' in src(r) or r['automationName'].startswith('Update_Follow_Up'), 'IMPLEMENTED_MATCH', "Scheduled follow-up inserted: 'New Enquiry' -> 'Follow Up'; 'Recovery - Pre Sales'/'Recovery - Sales' -> 'Recovery Followup'. CRM buildLeadFollowUpTagUpdates applies the same transitions (it additionally treats a blank legacy status with operational NEW/INCOMING as 'New Enquiry')."),
        (lambda r: 'SiteVisitTrigger' in src(r) and 'Completed' in r['valueSet'], 'IMPLEMENTED_MATCH', "Re-checked 2026-12-02 after the SiteVisit phase: any site visit changing to COMPLETED sets Lead_Status__c = 'Site Visit Completed' unconditionally (salesforceLeadRules.siteVisitStatusRuleWrites, used by every completion path) = SiteVisitTrigger:288-290."),
        (lambda r: 'SiteVisitTrigger' in src(r), 'IMPLEMENTED_MATCH', "Re-checked 2026-12-02: the CRM now sets 'Site Visit Scheduled' on every site-visit scheduling path (routes/siteVisits.ts, routes/leads.ts, GRE, enquiry processing) regardless of the previous status, as the Salesforce UI path does (SiteVisitController.cls:236). This covers the trigger's narrower case (Lead status 'Allocation', SiteVisitTrigger:34-35,191); the CRM has no other site-visit creation path."),
        (lambda r: src(r).startswith('SiteVisitController'), 'IMPLEMENTED_MATCH', "Re-checked 2026-12-02: CRM sets 'Site Visit Scheduled' unconditionally when a visit is scheduled = SiteVisitController.cls:236."),
        (is_reopen, 'IMPLEMENTED_MATCH', "Re-Opened: 'New Enquiry' (RelatedSourceHandler.cls:329) = CRM isReOpened (leadEventTagging.ts:861)."),
    ],
    'Site_Visit_Schedule_Date__c': [
        (lambda r: 'SiteVisitTriggerHandler' in src(r), 'IMPLEMENTED_MATCH', "Re-checked 2026-12-02: a visit status change away from SCHEDULED clears Site_Visit_Schedule_Date__c (salesforceLeadRules.siteVisitStatusRuleWrites) = SiteVisitTriggerHandler.cls:221-223; the CRM no longer falls back to another scheduled visit."),
        (lambda r: 'SiteVisitTrigger' in src(r), 'IMPLEMENTED_MATCH', "Re-checked 2026-12-02: every site-visit creation path copies the visit date to Site_Visit_Schedule_Date__c (salesforceLeadRules.siteVisitCreatedRuleWrites) = SiteVisitTrigger:362,376."),
        (is_reopen, 'IMPLEMENTED_MATCH', 'Re-Opened clears it (RelatedSourceHandler.cls:352) = CRM leadEventTagging.ts:874.'),
    ],
}
# Re-open reset fields the CRM implements in code (leadEventTagging.ts:860-898)
REOPEN_MATCH = ['Lead_Assigned__c', 'Lead_Transfered__c', 'Type_of_lead__c', 'Pre_Sales_Call_Count__c', 'Sales_Call_Count__c',
                'pre_sales_last_attempt__c', 'pre_sales_last_contacted__c', 'sales_last_attempt__c', 'sales_last_contacted__c',
                'Last_Re_Opened_Date__c', 'Re_assigned_date__c', 'RNR_date__c', 'status_change_date__c', 'Last_comment__c',
                'Site_visit_Project__c', 'Site_Visit_Feedback__c', 'Subject__c', 'Next_Site_visit_Date__c', 'Closed_Lost_Reason__c',
                'Remark_for_Closed_Lost__c', 'Pre_sales_user__c', 'Pushed_On__c', 'Pushed_By__c']
CASE_BUG = {'RNR_date__c': 'sf_RNR_Date__c', 'status_change_date__c': 'sf_Status_Change_Date__c', 'Last_comment__c': 'sf_Last_Comment__c'}
for f, real in CASE_BUG.items():
    ASSESS.setdefault(f, []).append((is_reopen, 'IMPLEMENTED_MISMATCH', f"Rule matches Salesforce, but CRM writes the key 'sf_{f}' (leadEventTagging.ts:872-882) while the FieldDefinition is '{real}'. customFields keys are case-sensitive, so the re-open reset never clears {real}; it adds a stray key instead."))
for f in REOPEN_MATCH:
    ASSESS.setdefault(f, []).append((is_reopen, 'IMPLEMENTED_MATCH', f'Re-Opened reset (RelatedSourceHandler.cls) is implemented in CRM buildLeadEnquiryAttributionUpdates isReOpened block (leadEventTagging.ts:860-898); not a registry entry.'))
ASSESS.setdefault('Assigment_count__c', []).append((is_reopen, 'IMPLEMENTED_MISMATCH', "Salesforce sets the picklist text '0' (RelatedSourceHandler.cls:334); CRM writes the number 0 (leadEventTagging.ts:865)."))
ASSESS.setdefault('Next_follow_up_Date__c', []).insert(0, (is_reopen, 'IMPLEMENTED_MATCH', 'Re-Opened clears it (RelatedSourceHandler.cls:356). CRM cancels scheduled follow-ups and recalculates -> null (leadReopenLifecycle.ts:82-99).'))
ASSESS.setdefault('Channel_Partner__c', []).insert(0, (is_reopen, 'UNRESOLVED', 'Rule resolved from source: on Re-Opened only, Main Lead.Channel_Partner__c = incoming Lead.Channel_Partner__c, including null (RelatedSourceHandler.cls:345). Registry entry is still unresolved, but leadEventTagging.ts:844 already writes Enquiry.channelPartner on EVERY enquiry when present - that differs from Salesforce. Lookup to Channel_Partner__c: CRM has no Channel Partner object.'))
ASSESS.setdefault('Type_of_lead__c', []).insert(0, (is_reopen, 'IMPLEMENTED_MATCH', "Re-Opened -> 'Direct Lead' (RelatedSourceHandler.cls:332) = CRM leadEventTagging.ts isReOpened block; registry entry marked implemented in Phase 3."))
ASSESS.setdefault('First_Approach_On__c', []).insert(0, (lambda r: 'SLeadTrigger' in src(r), 'UNRESOLVED', 'Rule resolved from source: before insert, First_Approach_On__c = system.now() when the creating user\'s profile is in (System Administrator, Salesforce API Only System Integrations, Admin, Pre Sales, Lead Capture Profile, API Mcube Profile, Marketing) and Is_Under_Allocation__c is not true (SLeadTrigger:50,61,82). The CRM field is referenced but nothing sets it.'))
ASSESS.setdefault('Campaign_std__c', []).insert(0, (lambda r: src(r) == 'RelatedSourceHandler.campaignMethod', 'DEPENDENCY_MISSING', 'Rule resolved: before insert, when Campaign__c != null and Campaign_std__c == null, set to the Id of the ACTIVE Campaign whose Name or Campaign_ID__c equals Campaign__c (RelatedSourceHandler.cls:150,157,174). Missing: Campaign object in CRM.'))
ASSESS.setdefault('Sub_Campaign__c', []).insert(0, (lambda r: src(r) == 'RelatedSourceHandler.campaignMethod', 'DEPENDENCY_MISSING', 'Rule resolved: before insert, when Sub_Campaign_ID__c != null and Sub_Campaign__c == null, set to the Id of the ACTIVE Sub_Campaign__c whose Name or Sub_Campaign_ID__c equals Sub_Campaign_ID__c (RelatedSourceHandler.cls:153,158,181). Missing: Sub_Campaign__c object in CRM.'))
ASSESS.setdefault('Secondary_Country__c', []).insert(0, (lambda r: src(r) == 'RelatedSourceHandler.checkMobileNumber', 'DEPENDENCY_MISSING', 'Rule resolved: before insert, Secondary_Country__c = Country_Code_Mapping__mdt.Label of the code parsed from a "+"-prefixed Secondary_Phone__c, or the Label for "91" when Secondary_Phone__c is set and no code was found (RelatedSourceHandler.cls:46-74). Missing: the 227-record code->country table in CRM.'))
# CRM resets on re-open that Salesforce does NOT do (CRM-only behaviour)
CRM_ONLY_REOPEN = {
    'Recovery_User__c': 'Salesforce has this line commented out ("// ld.Recovery_User__c = null; comment by ragu", RelatedSourceHandler.cls:361).',
    'Is_Unqualified__c': 'Commented out in Salesforce (RelatedSourceHandler.cls:364).',
    'Unqualified_Date__c': 'Commented out in Salesforce (RelatedSourceHandler.cls:365).',
    'Unqualified_Lost_By__c': 'Commented out in Salesforce (RelatedSourceHandler.cls:366).',
    'Unqualified_Reason__c': 'Commented out in Salesforce (RelatedSourceHandler.cls:367).',
    'Abandoned_Date__c': 'Not reset by Salesforce re-open.',
    'Is_Closed_Lost__c': 'Not reset by Salesforce re-open.',
    'Closed_Lost_Date__c': 'Not reset by Salesforce re-open.',
    'Closed_Lost_By__c': 'Not reset by Salesforce re-open.',
    'IsPushed__c': 'Not reset by Salesforce re-open.',
    'Lead_Pull_Requested_By__c': 'Not reset by Salesforce re-open.',
}
# CRM-implemented rules that have NO Salesforce automation behind them
CRM_ONLY_RULES = {
    'Next_Site_visit_Date__c': None,  # re-checked 2026-12-02: CRM no longer writes this on site-visit events (buildLeadSiteVisitTagUpdates sets Lead_Status__c only)
    'Site_visit_Project__c': None,  # re-checked 2026-12-02: CRM no longer writes this on site-visit events (buildLeadSiteVisitTagUpdates sets Lead_Status__c only)
    'Site_Visit_Feedback__c': None,  # re-checked 2026-12-02: CRM no longer writes this on site-visit events (buildLeadSiteVisitTagUpdates sets Lead_Status__c only)
    'Re_engaged_Count__c': 'CRM increments it on each re-engagement (leadEventTagging.ts:853-858). Salesforce has no automation writing it (RelatedSourceHandler.cls:409 only debugs it).',
    'Sub_Campaign_ID__c': 'CRM writes Enquiry.subCampaignId to the Main Lead on every enquiry (leadEventTagging.ts:842). Salesforce automation never updates the Main Lead Sub_Campaign_ID__c (it is only input on the incoming Lead).',
    'Last_Re_Engaged_Date__c': None,  # handled below (matches)
    'Lead_source__c': "Value format: the CRM stores the canonicalised source code (canonicalizeLeadSource: upper case, spaces/hyphens -> '_', e.g. 'WEBSITE', 'FACEBOOK') in sf_Lead_source__c, sf_First_Source_Of_Enquiry__c and sf_Last_Source_Of_Enquiry__c; Salesforce stores the picklist label as received (e.g. 'Website', 'Facebook'). Found during the Phase 4 end-to-end run.",
}
RECOVERY_PS = lambda r: 'SLeadTrigger' in src(r) and "'Recovery - Pre Sales'" in r['entryCondition'].split(' AND ')[-1]
ASSESS.setdefault('Unqualified_Date__c', []).insert(0, (RECOVERY_PS, 'IMPLEMENTED_MISMATCH', "Salesforce: before update, Lead_Status__c changes to 'Recovery - Pre Sales' -> now() (SLeadTrigger:424,427). CRM 'Move to Recovery' (routes/leads.ts:2096-2100) sets now() for EVERY move to recovery; Salesforce sets Closed_Lost_Date__c instead when the status is 'Recovery - Sales' (SLeadTrigger:439-443)."))
ASSESS.setdefault('Unqualified_Lost_By__c', []).insert(0, (RECOVERY_PS, 'IMPLEMENTED_MISMATCH', "Salesforce stores the acting user's Id (UserInfo.getUserId(), SLeadTrigger:426). CRM stores the acting user's full NAME (routes/leads.ts:2081,2099), and for every move to recovery, not only 'Recovery - Pre Sales'."))
ASSESS.setdefault('Lead_Assigned__c', []).append((lambda r: src(r).startswith('RoundRobinHandler'), 'NOT_IMPLEMENTED', 'CRM sets Lead_Assigned__c=true only after the re-open round-robin (services/enquiryProcessing.ts:724-727); not for new-lead, push-to-sales or recovery round-robin assignment.'))
ASSESS.setdefault('Last_Re_Engaged_Date__c', []).insert(0, (lambda r: src(r).startswith('RelatedSourceHandler.addRelatedSource'), 'IMPLEMENTED_MATCH', 'Re-Engaged (not lost) duplicate: = system.now() (RelatedSourceHandler.cls:375, 408). CRM sets it for each new re-engagement enquiry.'))
ASSESS.setdefault('Followup_Scheduled__c', []).insert(0, (lambda r: 'FollowUpTriggerHandler' in src(r), 'IMPLEMENTED_MATCH', "true when the Lead has >=1 Follow_up__c with Status__c='Scheduled' (FollowUpTriggerHandler.cls:9,16). CRM buildLeadFollowUpTagUpdates sets scheduled.length > 0 (leadEventTagging.ts:766); not a registry entry."))

# Dependencies for rules we cannot implement as-is
def dependency(r, f, meta):
    v = r['valueSet']
    if f == 'RecordTypeId':
        return 'Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text)'
    if meta.get('referenceTo') in ('Campaign',):
        return 'Campaign object'
    if meta.get('referenceTo') == 'Sub_Campaign__c':
        return 'Sub_Campaign__c object'
    if meta.get('referenceTo') == 'Channel_Partner__c':
        return 'Channel_Partner__c object'
    if 'Lead_Pull_Request_Status__c' == f and r['automationType'] == 'ApprovalProcess':
        return 'Approval process engine (Pull_Request_Lead_By_Sales: submit / approve / reject)'
    if 'countryCodeMap' in v:
        return 'Country_Code_Mapping__mdt (227 code->country records)'
    if 'gupshup' in f.lower():
        return 'Gupshup WhatsApp managed package (gupshup_crm__)'
    return None

# ---------------------------------------------------------------- build rows
rows = []
def add(row):
    rows.append(row)

for a in apex:
    at, cat, ev, crm_ev, cross, order = ctx_for(a)
    cls = os.path.basename(a['file']).rsplit('.', 1)[0]
    conds = [clean_cond(c) for c in a['conditions']]
    for field, v, st in expand(a):
        if field.lower() == 'id':
            continue
        field = canon(field)
        vt = value_type(v, field)
        meta = sf_field_meta(field)
        row = dict(sfObject='Lead', sfField=field, crmObject='Lead', crmField=crm_field_for(field) or '',
                   automationType=at, automationName=f"{cls}.{a['method']}" if not a['file'].startswith('triggers/') else cls,
                   sourceRef=f"{a['file']}:{a['line']}", event=ev, entryCondition=' AND '.join(conds) if conds else '(none - every record in scope)',
                   valueSet=rtype_name(v) if field == 'RecordTypeId' else v, valueType=vt,
                   overwriteBehaviour=overwrite(field, v, conds, vt), crossObject=cross, orderNotes=order,
                   crmEquivalentEvent=crm_ev, crmStatus='', notes='', category=cat, sfFieldType=meta.get('type') or '')
        add(row)

for fw in flows:
    trig = {'RecordBeforeSave': 'before save', 'RecordAfterSave': 'after save'}.get(fw['triggerType'], fw['triggerType'] or '')
    rtt = {'Create': 'insert', 'Update': 'update', 'CreateAndUpdate': 'insert / update'}.get(fw['recordTriggerType'], fw['recordTriggerType'] or '')
    cond = []
    if fw['entryFilters']:
        cond.append('entry: ' + ' '.join(fw['entryFilters']))
    for p in fw['paths'][:1]:
        if p:
            cond.append('path: ' + ' -> '.join(p))
    ef = [x for x in fw['elementFilters'] if not x.startswith(('target var', 'inputReference'))]
    if ef:
        cond.append('record filter: ' + ' AND '.join(ef))
    v = fw['value'].replace('Assign ', '') if fw['value'] else ''
    cross = '' if fw['startObject'] == 'Lead' else f"Lead updated from {fw['startObject']} via {[x for x in fw['elementFilters'] if x.startswith('inputReference')][0].split('=')[1]}"
    crm_ev = {'Lead': 'lead created' if rtt == 'insert' else 'lead updated', 'Site_Visit__c': 'site visit status changed', 'Follow_up__c': 'follow-up created'}.get(fw['startObject'], '')
    meta = sf_field_meta(fw['field'])
    add(dict(sfObject='Lead', sfField=fw['field'], crmObject='Lead', crmField=crm_field_for(fw['field']) or '',
             automationType='Flow(Record-Triggered)', automationName=f"{fw['flow']}.{fw['element']}",
             sourceRef=f"{fw['file']} element '{fw['element']}' ({fw['elementLabel']})",
             event=f"{trig} {rtt} ({fw['startObject']})", entryCondition=' ; '.join(cond) or '(none)',
             valueSet=v, valueType=value_type(v, fw['field']), overwriteBehaviour='always',
             crossObject=cross, orderNotes=('Before-save flow: runs after before-triggers, before validation' if 'before' in trig else 'After-save flow: runs after after-triggers, workflow and Process Builder') ,
             crmEquivalentEvent=crm_ev, crmStatus='', notes='', category='automation', sfFieldType=meta.get('type') or ''))

# approval process field updates (active process only)
wf = ET.parse(os.path.join(SRC, 'workflows/Lead.workflow-meta.xml')).getroot()
fus = {e.find(NS + 'fullName').text: e for e in wf.findall(NS + 'fieldUpdates')}
for ap in sorted(os.listdir(os.path.join(SRC, 'approvalProcesses'))):
    if not ap.startswith('Lead.'):
        continue
    r = ET.parse(os.path.join(SRC, 'approvalProcesses', ap)).getroot()
    if r.find(NS + 'active').text != 'true':
        continue
    name = ap.split('.')[1]
    def actions(el, label):
        if el is None:
            return
        for a in el.findall(NS + 'action'):
            if a.find(NS + 'type').text == 'FieldUpdate':
                fu = fus[a.find(NS + 'name').text]
                fld = fu.find(NS + 'field').text
                val = fu.find(NS + 'literalValue').text if fu.find(NS + 'literalValue') is not None else (fu.find(NS + 'formula').text if fu.find(NS + 'formula') is not None else None)
                add(dict(sfObject='Lead', sfField=fld, crmObject='Lead', crmField=crm_field_for(fld) or '',
                         automationType='ApprovalProcess', automationName=f"{name}.{a.find(NS+'name').text}",
                         sourceRef=f"approvalProcesses/{ap} -> workflows/Lead.workflow-meta.xml fieldUpdate {a.find(NS+'name').text}",
                         event=label, entryCondition='Lead submitted to approval process ' + name,
                         valueSet=f"'{val}'", valueType='constant', overwriteBehaviour='always', crossObject='',
                         orderNotes='Approval field update: fires the Lead triggers again (before/after update)',
                         crmEquivalentEvent='lead pull-request submitted / approved / rejected', crmStatus='', notes='',
                         category='automation', sfFieldType=sf_field_meta(fld).get('type') or ''))
    actions(r.find(NS + 'initialSubmissionActions'), 'approval submitted')
    for s in r.findall(NS + 'approvalStep'):
        actions(s.find(NS + 'approvalActions'), f"approval step '{s.find(NS+'name').text}' approved")
        actions(s.find(NS + 'rejectionActions'), f"approval step '{s.find(NS+'name').text}' rejected")
    actions(r.find(NS + 'finalApprovalActions'), 'final approval')
    actions(r.find(NS + 'finalRejectionActions'), 'final rejection')

# ---------------------------------------------------------------- status
# ---- Phase 3 (Lead): rules implemented in apps/api/src/services/salesforceLeadRules.ts
IMPL = 'Implemented in Phase 3: apps/api/src/services/salesforceLeadRules.ts'
PHASE3 = {
    # sourceRef -> (rule id, where it is hooked)
    'triggers/SLeadTrigger.trigger:44': ('LEAD.Secondary_Phone_with_Country_Code__c', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:45': ('LEAD.Tertiary_Phone_with_Country_Code__c', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:55': ('LEAD.Lead_source__c.alias', 'processLeadEnquiry (new lead); stored in the CRM canonical form'),
    'triggers/SLeadTrigger.trigger:58': ('LEAD.Lead_source__c.alias', 'processLeadEnquiry (new lead); stored in the CRM canonical form'),
    'triggers/SLeadTrigger.trigger:62': ('LEAD.Lead_Status__c.allocation', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:63': ('LEAD.Lead_Assigned__c.create', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:82': ('LEAD.First_Approach_On__c.create', 'processLeadEnquiry (new lead); CRM profile Presales = Salesforce Pre Sales, external API origin = API profiles'),
    'triggers/SLeadTrigger.trigger:119': ('LEAD.Is_Under_Allocation__c.create', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:120': ('LEAD.Lead_Status__c.allocation', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:125': ('LEAD.Lead_Assigned__c.create', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:126': ('LEAD.Reassigned_By__c.create', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:127': ('LEAD.Re_assigned_date__c.create', 'processLeadEnquiry (new lead)'),
    'triggers/SLeadTrigger.trigger:204': ('LEAD.Lead_Pull_Requested_By__c.rejected', 'updateLeadRecord (lead edit)'),
    'triggers/SLeadTrigger.trigger:220': ('LEAD.Abandoned_Date__c.status', 'updateLeadRecord (lead edit)'),
    'triggers/SLeadTrigger.trigger:309': ('LEAD.Secondary_Phone_with_Country_Code__c', 'updateLeadRecord (lead edit)'),
    'triggers/SLeadTrigger.trigger:323': ('LEAD.Tertiary_Phone_with_Country_Code__c', 'updateLeadRecord (lead edit)'),
    **{f'triggers/SLeadTrigger.trigger:{n}': ('LEAD.recovery-pre-sales', "updateLeadRecord (lead edit to 'Recovery - Pre Sales')") for n in (425, 428, 431, 432, 433, 434, 435, 436)},
    **{f'triggers/SLeadTrigger.trigger:{n}': ('LEAD.recovery-sales', "updateLeadRecord (lead edit to 'Recovery - Sales')") for n in (441, 442, 443, 444, 447, 448, 449, 450, 451, 452)},
    **{f'classes/RoundRobinHandler.cls:{n}': ('LEAD.round-robin-assignment', 'assignLeadToProjectRoundRobinInTransaction (owner set by the CRM round robin; algorithm not compared)') for n in (46, 47, 48, 72, 73, 74, 399, 400, 401)},
    'classes/BookingController.cls:359': ('LEAD.Lead_Status__c.booked', 'POST /api/bookings (booking create)'),
    'triggers/BookingTrigger.trigger:310': ('LEAD.Is_Lead_Registered__c', 'booking registration / cancellation of a registered booking'),
    'triggers/BookingTrigger.trigger:314': ('LEAD.Is_Lead_Registered__c', 'booking registration / cancellation of a registered booking'),
}
PHASE3_FLOWS = {
    'Dubai_Lead_Update.Assign_Dubail_Lead_true': ('LEAD.Is_dubai_lead__c.create', 'processLeadEnquiry (new lead)'),
    'Lead_After_Update.Assign_Lead_Interest_as_Hot': ('LEAD.Rating.site-visit-scheduled', 'updateLeadRecord and tagLeadSiteVisitEvents'),
    'Is_SV_Completed_Update_in_Lead.Update_is_SV_Completed': ('LEAD.Is_SV_Completed__c', 'site visit complete / cancel / missed / status edit'),
    'Is_SV_Completed_Update_in_Lead.Copy_1_of_Update_is_SV_Completed': ('LEAD.Is_SV_Completed__c', 'site visit complete / cancel / missed / status edit'),
}
DEFERRED = {
    'CallDetailTriggerHandler': 'Deferred to the Task/CallDetail pass: needs a confirmed mapping of Salesforce Call_Type__c "Outbound call" / Status__c "Call Complete" / Owner.Profile "Pre Sales"/"Sales" to CRM CallDetail.callType / status (COMPLETED, Completed, Ended, ...) / owner profile; CRM call statuses also change after insert while Salesforce only recalculates on insert.',
    'Batch_PresalesLeadShuffle': 'Not implemented: the batch is only started by SchedulePresalesLeadShuffleBatch and no WAITING CronTrigger runs it (queries/cron.json).',
    'RelatedSourceHandler.duplicateCheck2': 'Not applicable: Salesforce inserts the duplicate Lead then deletes it; the CRM never creates a second Lead (it creates an Enquiry on the Main Lead).',
    'RelatedSourceHandler.checkMobileNumber': 'Phone__c formatting via contactFormatter.getformated / country-code stripping: the CRM stores Lead.phone in E.164; the related Country_Code__c derivation is listed as MISMATCH.',
}
BOOKING_NO_EVENT = {'triggers/BookingTrigger.trigger:172', 'triggers/BookingTrigger.trigger:176', 'triggers/BookingTrigger.trigger:203'}

def phase3_status(r):
    if r['category'] != 'automation':
        return None
    if r['sourceRef'] in PHASE3 and r['crmStatus'] not in ('IMPLEMENTED_MISMATCH',):
        rid, hook = PHASE3[r['sourceRef']]
        return 'IMPLEMENTED_MATCH', f'{IMPL} rule {rid}, hooked in {hook}. History: AuditLog action SF_TRIGGER_RULE.'
    if r['automationName'] in PHASE3_FLOWS:
        rid, hook = PHASE3_FLOWS[r['automationName']]
        return 'IMPLEMENTED_MATCH', f'{IMPL} rule {rid}, hooked in {hook}. History: AuditLog action SF_TRIGGER_RULE.'
    if r['sourceRef'] in BOOKING_NO_EVENT:
        return 'NOT_IMPLEMENTED', 'No CRM event: CRM bookings are never deleted or undeleted (onDelete: Restrict, no delete route).'
    if r['automationName'].startswith('CallDetailTriggerHandler') and r['crmStatus'] == 'NOT_IMPLEMENTED':
        return 'IMPLEMENTED_MATCH', 'Implemented in CallDetail Phase 3: salesforceCallDetailRules.leadCallCountWrites / leadCallTatWrites (approved status mapping: answered = COMPLETED / Completed / Ended; owner profile Presales / Sales). History: AuditLog SF_TRIGGER_RULE.'
    for key, why in DEFERRED.items():
        if r['automationName'].startswith(key) and r['crmStatus'] == 'NOT_IMPLEMENTED':
            return 'NOT_IMPLEMENTED', why
    if r['crmStatus'] == 'NOT_IMPLEMENTED' and re.search(r'RecordTypeId|PSRecTypeId|PSARecTypeId', r['entryCondition']):
        return 'DEPENDENCY_MISSING', 'Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.'
    if r['crmStatus'] == 'NOT_IMPLEMENTED' and 'leadToSubmitterMap1' in r['entryCondition']:
        return 'DEPENDENCY_MISSING', "Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine."
    if r['crmStatus'] == 'NOT_IMPLEMENTED' and r['automationName'] == 'RoundRobinHandler.assignUnqualifiedLeads':
        return 'NOT_IMPLEMENTED', 'Unreachable: assignUnqualifiedLeads is referenced only by RoundRobinHandler itself and RoundRobinHandlerTest.'
    if r['crmStatus'] == 'NOT_IMPLEMENTED' and r['sfField'] == 'OwnerId' and r['automationName'] in ('RoundRobinHandler.assignLead', 'RoundRobinHandler.GeneralLeadAssignment', 'RelatedSourceHandler.addRelatedSource'):
        return 'NOT_IMPLEMENTED', 'Owner assignment exists natively in the CRM round robin (assignLeadToProjectRoundRobinInTransaction / re-open round robin), but its queue-selection algorithm (project + lead source queues, General vs Custom RoundRobin setting) was not compared with Salesforce - not verified.'
    if r['crmStatus'] == 'NOT_IMPLEMENTED' and r['automationName'] == 'RoundRobinHandler.assignToQueaue':
        return 'NOT_IMPLEMENTED', 'Only reachable through PreSalesRoundRobinInvoker (Invocable); no active Flow calls it.'
    return None

# Apex field names are case-insensitive: merge judgement entries case-insensitively
ASSESS_CI = {}
for k, v in ASSESS.items():
    ASSESS_CI.setdefault(k.lower(), []).extend(v)
for r in rows:
    f = r['sfField']
    meta = sf_field_meta(f)
    # picklist check: Salesforce literal must be a valid picklist value
    lit = re.match(r"^'(.*)'$", r['valueSet'].strip())
    if lit and meta.get('picklist'):
        ok = lit.group(1) in meta['picklist']
        r['notes'] += f"Picklist value '{lit.group(1)}' {'is' if ok else 'is NOT'} in the Salesforce picklist. "
        if r['crmField'].startswith('customFields.'):
            r['notes'] += 'CRM field is free text (no picklist values defined), so any value is accepted. '
    status, note = None, ''
    for pred, st, nt in ASSESS_CI.get(f.lower(), []):
        try:
            if pred(r):
                status, note = st, nt; break
        except Exception:
            pass
    if status is None and is_reopen(r) and f in CRM_ONLY_REOPEN:
        status, note = 'IMPLEMENTED_MATCH', ''
    if status is None:
        dep = dependency(r, f, meta)
        if not r['crmField']:
            status = 'FIELD_MISSING_IN_CRM'
            note = f'No CRM field sf_{f} on Lead (tenant DCT-RE).'
            if dep:
                note += f' Also needs: {dep}.'
        elif dep:
            status, note = 'DEPENDENCY_MISSING', f'Missing: {dep}.'
        elif registry.get(f) == 'unresolved':
            status, note = 'UNRESOLVED', 'Registry entry is unresolved; this rule comes from the quoted Salesforce source.'
        elif registry.get(f) == 'implemented':
            status, note = 'NOT_IMPLEMENTED', f'Registry implements {f} for a different event; this Salesforce rule ({r["event"]}) has no CRM equivalent yet.'
        else:
            status = 'NOT_IMPLEMENTED'
            if r['category'] != 'automation':
                note = 'UI/API input mapping, not background automation. '
    if f in JSON_ONLY:
        r['notes'] += f' CRM writes customFields.sf_{f} but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages. '
    if f == 'Phone__c':
        r['notes'] += ' CRM field mapping assumed: Salesforce custom Phone__c (primary mobile) -> native Lead.phone; confirm. '
    if f == 'Phone_with_Country_Code__c':
        r['notes'] += ' CRM has Lead.normalizedPhone, but that is a different format (not digits-only with country code). '
    r['crmStatus'] = status
    r['notes'] = (note + ' ' + r['notes']).strip()
    p3 = phase3_status(r)
    if p3:
        r['crmStatus'], r['notes'] = p3[0], (p3[1] + ' ' + r['notes']).strip()

# rows the CRM implements that Salesforce does not have at all -> report as mismatch rows
for f, why in CRM_ONLY_REOPEN.items():
    rows.append(dict(sfObject='Lead', sfField=f, crmObject='Lead', crmField=crm_field_for(f) or '', automationType='(none in Salesforce)',
                     automationName='CRM buildLeadEnquiryAttributionUpdates isReOpened', sourceRef='apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372',
                     event='CRM: related enquiry re-opens a lost Lead', entryCondition=f'Main Lead status in {LOST}', valueSet='reset (null/false) in CRM; untouched in Salesforce',
                     valueType='constant', overwriteBehaviour='always (clears value)', crossObject='', orderNotes='', crmEquivalentEvent='lead re-opened',
                     crmStatus='IMPLEMENTED_MISMATCH', notes=f'CRM clears this field on re-open; Salesforce does not. {why}', category='automation', sfFieldType=sf_field_meta(f).get('type') or ''))
for f, why in CRM_ONLY_RULES.items():
    if why:
        rows.append(dict(sfObject='Lead', sfField=f, crmObject='Lead', crmField=crm_field_for(f) or '', automationType='(none in Salesforce)',
                         automationName='CRM leadEventTagging', sourceRef='apps/api/src/services/leadEventTagging.ts (no Salesforce automation writes this value)',
                         event='CRM-only rule', entryCondition='', valueSet='see notes', valueType='', overwriteBehaviour='', crossObject='', orderNotes='',
                         crmEquivalentEvent='', crmStatus='IMPLEMENTED_MISMATCH', notes=why, category='automation', sfFieldType=sf_field_meta(f).get('type') or ''))

# which rule wins when a field has several rules in the same transaction
by_field = {}
for r in rows:
    by_field.setdefault(r['sfField'], []).append(r)
ORDER = ['before insert (Lead)', 'before update (Lead)', 'before save', 'after insert (Lead)', 'after update (Lead)', 'approval', 'after save']
for f, rs in by_field.items():
    auto = [x for x in rs if x['category'] == 'automation' and x['automationType'] != '(none in Salesforce)']
    if len(auto) > 1:
        r0 = ', '.join(sorted({x['sourceRef'] for x in auto}))
        for x in auto:
            x['orderNotes'] = (x['orderNotes'] + f' | {len(auto)} automation rules write {f}: {r0}. Same-transaction order: before-trigger -> before-save Flow -> validation -> after-trigger -> approval/workflow field update -> after-save Flow; the last writer wins.').strip(' |')

COLS = ['sfObject', 'sfField', 'crmObject', 'crmField', 'automationType', 'automationName', 'sourceRef', 'event', 'entryCondition', 'valueSet',
        'valueType', 'overwriteBehaviour', 'crossObject', 'orderNotes', 'crmEquivalentEvent', 'crmStatus', 'notes', 'category', 'sfFieldType']
rows.sort(key=lambda r: ({'automation': 0, 'inbound-api': 1, 'ui-action': 2}[r['category']], r['sfField'].lower(), r['sourceRef']))
out = [{k: r.get(k, '') for k in COLS} for r in rows]

# merge into existing JSON (other objects may already be there)
jp = os.path.join(BASE, 'field_value_rules.json')
existing = json.load(open(jp)) if os.path.exists(jp) else []
existing = [x for x in existing if x.get('sfObject') != 'Lead']
json.dump(existing + out, open(jp, 'w'), indent=1)
print("JSON-only CRM fields (no FieldDefinition):", sorted(JSON_ONLY))
cp = os.path.join(BASE, 'field_value_matrix.csv')
with open(cp, 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=COLS)
    w.writeheader()
    for x in existing + out:
        w.writerow({k: x.get(k, '') for k in COLS})
print(len(out), 'Lead rules written')

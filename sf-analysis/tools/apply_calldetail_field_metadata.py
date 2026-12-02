#!/usr/bin/env python3
"""CallDetail FieldDefinitions for the approved Phase 3 columns (local database, tenant DCT-RE only).

ownersTlId / ownersManagerId (Salesforce Owner_s_TL__c / Owner_s_Manager__c, Lookup(User)) -> lookupObject 'User';
inboundCallType (Inbound_Call_Type__c, picklist 'Call-back Call' / 'Fresh Call'); isCalledBack (Is_Called_Back__c, checkbox).
All editable: the Salesforce 'Call status Layout' shows them as Edit (Is_Called_Back__c is not on the layout).
Existing definitions are kept. Writes one AuditLog row per created field. Usage: --dry-run | --apply
"""
import os, subprocess, sys, uuid

MODE = sys.argv[1] if len(sys.argv) > 1 else '--dry-run'
assert MODE in ('--dry-run', '--apply'), __doc__
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TENANT = 'cmwxhltrl0000paq8ltisghwq'

url = next(l for l in open(os.path.join(REPO, '.env')) if l.startswith('DATABASE_URL')).split('"')[1].split('?')[0]
rest = url.split('://', 1)[1]
user, rest = rest.split(':', 1)
password, hostpart = rest.rsplit('@', 1)
host, db = hostpart.split('/', 1)
host, port = (host.split(':') + ['5432'])[:2]
if host not in ('localhost', '127.0.0.1'):
    sys.exit(f'Refusing to run against non-local database host {host}')
env = dict(os.environ, PGUSER=user, PGPASSWORD=password, PGHOST=host, PGPORT=port, PGDATABASE=db)
psql = lambda sql: subprocess.run(['psql', '-w', '-At', '-F', '\t', '-v', 'ON_ERROR_STOP=1', '-c', sql], env=env, check=True,
                                  capture_output=True, text=True).stdout.rstrip('\n')
q = lambda v: 'null' if v is None else "'" + str(v).replace("'", "''") + "'"

object_id = psql(f"""select id from "ObjectDefinition" where name='CallDetail' and "tenantId"={q(TENANT)}""")
order = int(psql(f"""select coalesce(max("displayOrder"),0) from "FieldDefinition" where "objectId"={q(object_id)}"""))
FIELDS = [
    ('ownersTlId', "Owner's TL", 'text', 'User', 'Owner_s_TL__c', []),
    ('ownersManagerId', "Owner's Manager", 'text', 'User', 'Owner_s_Manager__c', []),
    ('inboundCallType', 'Inbound Call Type', 'picklist', None, 'Inbound_Call_Type__c', ['Call-back Call', 'Fresh Call']),
    ('isCalledBack', 'Is Called Back', 'boolean', None, 'Is_Called_Back__c', []),
]
stmts, plan = [], []
for name, label, ftype, lookup, sf, values in FIELDS:
    if psql(f"""select id from "FieldDefinition" where "objectId"={q(object_id)} and name={q(name)}"""):
        plan.append(f'KEEP {name}: FieldDefinition exists'); continue
    order += 1
    fid = 'sffd_' + uuid.uuid4().hex[:20]
    plan.append(f"ADD  {name} ({label}) {ftype}{' lookup ' + lookup if lookup else ''}{' values ' + str(values) if values else ''}")
    stmts.append(f"""insert into "FieldDefinition"(id,"tenantId","objectId",name,label,"fieldType",description,"lookupObject",
        required,"unique",searchable,sortable,filterable,visible,editable,"isActive","isSystemField","isCustomField","isStandardField","isNativeField",
        "displayOrder","createdBy","createdAt","updatedAt")
        values ({q(fid)},{q(TENANT)},{q(object_id)},{q(name)},{q(label)},{q(ftype)},
        {q(f'Salesforce Call_Detail__c.{sf} (CallDetailTriggerHandler)')},{q(lookup)},
        false,false,true,true,true,true,true,true,false,true,false,false,{order},'system',now(),now());""")
    for i, value in enumerate(values):
        stmts.append(f"""insert into "PicklistValue"(id,"tenantId","fieldId",value,label,"displayOrder","isActive","isDefault")
            values ({q('sfpv_' + uuid.uuid4().hex[:20])},{q(TENANT)},{q(fid)},{q(value)},{q(value)},{i},true,false);""")
    stmts.append(f"""insert into "AuditLog"(id,"tenantId","userId",action,"objectType","objectId","newValues")
        values ({q('sftag_' + uuid.uuid4().hex)},{q(TENANT)},null,'FIELD_CREATED','FieldDefinition',{q(fid)},
        {q('{"name":"' + name + '","reason":"Salesforce Call_Detail__c.' + sf + '","actor":"system"}')}::jsonb);""")

print('\n'.join(plan))
if MODE == '--apply' and stmts:
    r = subprocess.run(['psql', '-w', '-v', 'ON_ERROR_STOP=1', '-c', 'begin;\n' + '\n'.join(stmts) + '\ncommit;'], env=env, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr)
    print('applied')

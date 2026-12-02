#!/usr/bin/env python3
"""FollowUp field metadata for the approved Phase 3 items (local database, tenant DCT-RE only).

1. Add FieldDefinitions for the new columns FollowUp.ownersTlId / ownersManagerId (Salesforce
   Owner_s_TL__c / Owner_s_Manager__c, Lookup(User)) with lookupObject='User' - skipped if they exist.
2. awaitedFollowUp -> editable=false: Salesforce 'Follow up Layout' shows Awaited_FollowUp__c as Readonly and,
   after Phase 3, only automation sets it. (Comments__c and Status__c are also Readonly in Salesforce but CRM
   users enter/change them by hand, so they stay editable.)
Writes one AuditLog row per change. Usage: apply_followup_field_metadata.py --dry-run | --apply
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

object_id = psql(f"""select id from "ObjectDefinition" where name='FollowUp' and "tenantId"={q(TENANT)}""")
max_order = int(psql(f"""select coalesce(max("displayOrder"),0) from "FieldDefinition" where "objectId"={q(object_id)}"""))
stmts, plan = [], []

for name, label, sf in [('ownersTlId', "Owner's TL", 'Owner_s_TL__c'), ('ownersManagerId', "Owner's Manager", 'Owner_s_Manager__c')]:
    if psql(f"""select id from "FieldDefinition" where "objectId"={q(object_id)} and name={q(name)}"""):
        plan.append(f'KEEP {name}: FieldDefinition exists'); continue
    max_order += 1
    fid = 'sffd_' + uuid.uuid4().hex[:20]
    plan.append(f"ADD  {name} ({label}) text, lookupObject='User', editable=true (Salesforce layout: Edit), displayOrder {max_order}")
    stmts.append(f"""insert into "FieldDefinition"(id,"tenantId","objectId",name,label,"fieldType",description,"lookupObject",
        required,"unique",searchable,sortable,filterable,visible,editable,"isActive","isSystemField","isCustomField","isStandardField","isNativeField",
        "displayOrder","createdBy","createdAt","updatedAt")
        values ({q(fid)},{q(TENANT)},{q(object_id)},{q(name)},{q(label)},'text',
        {q(f'Salesforce Follow_up__c.{sf}: set when the follow-up is completed from the owner role hierarchy (FollowUpTrigger.trigger:43-73)')},'User',
        false,false,true,true,true,true,true,true,false,true,false,false,{max_order},'system',now(),now());""")
    stmts.append(f"""insert into "AuditLog"(id,"tenantId","userId",action,"objectType","objectId","newValues")
        values ({q('sftag_' + uuid.uuid4().hex)},{q(TENANT)},null,'FIELD_CREATED','FieldDefinition',{q(fid)},
        {q('{"name":"' + name + '","lookupObject":"User","reason":"Salesforce ' + sf + '","actor":"system"}')}::jsonb);""")

row = psql(f"""select id, editable from "FieldDefinition" where "objectId"={q(object_id)} and name='awaitedFollowUp'""")
if row:
    fid, editable = row.split('\t')
    if editable == 't':
        plan.append('SET  awaitedFollowUp.editable = false (Salesforce layout: Readonly; set only by automation)')
        stmts.append(f"""update "FieldDefinition" set editable=false, "updatedAt"=now() where id={q(fid)} and editable=true;""")
        stmts.append(f"""insert into "AuditLog"(id,"tenantId","userId",action,"objectType","objectId","oldValues","newValues")
            values ({q('sftag_' + uuid.uuid4().hex)},{q(TENANT)},null,'FIELD_UPDATED','FieldDefinition',{q(fid)},'{{"editable":true}}'::jsonb,
            {q('{"editable":false,"reason":"Salesforce Follow up Layout: Awaited_FollowUp__c Readonly","actor":"system"}')}::jsonb);""")
    else:
        plan.append('KEEP awaitedFollowUp: already read-only')

print('\n'.join(plan))
if MODE == '--apply' and stmts:
    psql('begin;\n' + '\n'.join(stmts) + '\ncommit;')
    print('applied')

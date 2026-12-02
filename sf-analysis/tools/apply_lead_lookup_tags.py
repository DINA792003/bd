#!/usr/bin/env python3
"""Tag Lead FieldDefinitions that the new Salesforce rules write and that are Lookup(User) in Salesforce.

Sets lookupObject='User' (lookupField stays empty, the convention of the 48 already-tagged fields)
ONLY when both lookupObject and lookupField are currently empty. Writes one FIELD_UPDATED AuditLog
row per change. Local database only.

Usage: apply_lead_lookup_tags.py --dry-run | --apply
"""
import os, subprocess, sys, uuid
import xml.etree.ElementTree as ET

MODE = sys.argv[1] if len(sys.argv) > 1 else '--dry-run'
assert MODE in ('--dry-run', '--apply'), __doc__
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(BASE)
NS = '{http://soap.sforce.com/2006/04/metadata}'
TENANT = 'cmwxhltrl0000paq8ltisghwq'  # DCT-RE
FIELDS = ['Lead_Pull_Requested_By__c', 'Pre_sales_user__c', 'Sales_User__c', 'Closed_Lost_By__c', 'Pushed_By__c']

url = next(l for l in open(os.path.join(REPO, '.env')) if l.startswith('DATABASE_URL')).split('"')[1].split('?')[0]
rest = url.split('://', 1)[1]
user, rest = rest.split(':', 1)
password, hostpart = rest.rsplit('@', 1)
host, db = hostpart.split('/', 1)
host, port = (host.split(':') + ['5432'])[:2]
if host not in ('localhost', '127.0.0.1'):
    sys.exit(f'Refusing to run against non-local database host {host}')
env = dict(os.environ, PGUSER=user, PGPASSWORD=password, PGHOST=host, PGPORT=port, PGDATABASE=db)

def psql(sql):
    return subprocess.run(['psql', '-w', '-At', '-F', '\t', '-v', 'ON_ERROR_STOP=1', '-c', sql], env=env, check=True,
                          capture_output=True, text=True).stdout.rstrip('\n')

def q(v):
    return "'" + str(v).replace("'", "''") + "'"

changes = []
for f in FIELDS:
    ref = ET.parse(os.path.join(BASE, f'force-app/main/default/objects/Lead/fields/{f}.field-meta.xml')).getroot().find(NS + 'referenceTo')
    target = ref.text if ref is not None else None
    row = psql(f"""select f.id, coalesce(f."lookupObject",''), coalesce(f."lookupField",'') from "FieldDefinition" f
                   join "ObjectDefinition" o on o.id=f."objectId"
                   where o.name='Lead' and f."tenantId"={q(TENANT)} and f.name={q('sf_' + f)}""")
    if not row:
        print(f'SKIP {f}: no CRM FieldDefinition sf_{f}'); continue
    fid, lo, lf = row.split('\t')
    if not target:
        print(f'SKIP {f}: not a lookup in Salesforce'); continue
    if lo or lf:
        print(f'KEEP {f}: already tagged lookupObject={lo!r} lookupField={lf!r}'); continue
    changes.append((f, fid, target))
    print(f"{'WOULD SET' if MODE == '--dry-run' else 'SET'} sf_{f}.lookupObject = {target!r} (Salesforce referenceTo)")

if MODE == '--apply' and changes:
    stmts = ['begin;']
    for f, fid, target in changes:
        stmts.append(f"""update "FieldDefinition" set "lookupObject"={q(target)}, "updatedAt"=now()
                         where id={q(fid)} and "lookupObject" is null and "lookupField" is null;""")
        stmts.append(f"""insert into "AuditLog"(id,"tenantId","userId",action,"objectType","objectId","oldValues","newValues")
                         values ({q('sftag_' + uuid.uuid4().hex)},{q(TENANT)},null,'FIELD_UPDATED','FieldDefinition',{q(fid)},
                         {q('{"lookupObject":null,"lookupField":null}')}::jsonb,
                         {q('{"lookupObject":"' + target + '","lookupField":null,"reason":"Salesforce Lead.' + f + ' is Lookup(' + target + ')","actor":"system"}')}::jsonb);""")
    stmts.append('commit;')
    psql('\n'.join(stmts))
    print(f'applied {len(changes)} change(s)')
print(f'{len(changes)} field(s) {"to change" if MODE == "--dry-run" else "changed"}')

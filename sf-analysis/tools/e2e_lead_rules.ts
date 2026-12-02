/**
 * End-to-end check of the Salesforce Lead rules against the LOCAL database (tenant DCT-RE).
 * Uses the real CRM code paths (processLeadEnquiry, updateLeadRecord). Every record it creates is
 * marked lastName 'SF-RULE-E2E' and deleted at the end unless --keep is passed.
 *
 * Run from apps/api:  npx tsx ../../sf-analysis/tools/e2e_lead_rules.ts
 */
import { prisma } from '@dct-crm/db';
import { leadCreateSchema } from '@dct-crm/shared';
import { processLeadEnquiry } from '../../apps/api/src/services/enquiryProcessing';
import { updateLeadRecord } from '../../apps/api/src/routes/leads';
import type { AuthRequest } from '../../apps/api/src/middleware/auth';

const TENANT = 'cmwxhltrl0000paq8ltisghwq';
const ADMIN = 'cmwxhltsj004rpaq83d0qcut7';
const SALES = 'cmwxhpvra007k5u8cjdyf41dj';
const MARK = 'SF-RULE-E2E';
const keep = process.argv.includes('--keep');

type Check = { scenario: string; field: string; expected: string; actual: unknown; ok: boolean; sourceRef: string };
const checks: Check[] = [];
const created: string[] = [];

function check(scenario: string, field: string, expected: string, actual: unknown, ok: boolean, sourceRef: string) {
  checks.push({ scenario, field, expected, actual, ok, sourceRef });
}

async function fields(leadId: string) {
  const lead = await prisma.lead.findUniqueOrThrow({ where: { id: leadId }, select: { customFields: true, rating: true, ownerId: true } });
  return { cf: (lead.customFields || {}) as Record<string, unknown>, rating: lead.rating, ownerId: lead.ownerId };
}

function fakeReq(userId: string, profileName: string): AuthRequest {
  return {
    user: { id: userId, email: 'e2e@local', tenantId: TENANT, isSuperAdmin: false, isAdmin: profileName === 'Admin', profileName },
    tenantId: TENANT,
    headers: {},
    get: () => undefined,
    ip: '127.0.0.1',
  } as unknown as AuthRequest;
}

async function createLead(userId: string, profileName: string, suffix: string, source: string, customFields: Record<string, unknown>) {
  const phone = `+9199${Date.now().toString().slice(-8)}`;
  const result = await processLeadEnquiry({
    tenantId: TENANT,
    userId,
    origin: 'user',
    creatorIsAdmin: profileName === 'Admin',
    profileName,
    lead: leadCreateSchema.parse({ lastName: `${MARK} ${suffix}`, company: MARK, phone, source, customFields }),
    enquiry: { source, secondaryPhone: `+97150${Date.now().toString().slice(-7)}`, secondaryCountryCode: '971' },
  });
  if (!('leadId' in result) || !result.leadId) throw new Error(`lead not created: ${JSON.stringify(result).slice(0, 300)}`);
  created.push(result.leadId);
  return result.leadId;
}

async function main() {
  const startedAt = new Date();
  const before = await prisma.auditLog.count({ where: { tenantId: TENANT, action: 'SF_TRIGGER_RULE' } });

  // 1. Admin creates a lead from 'ig' with Is_NRI_Lead__c = true ('fb' is already canonicalised to FACEBOOK by the CRM)
  const a = await createLead(ADMIN, 'Admin', 'admin', 'ig', { sf_Is_NRI_Lead__c: true });
  let { cf } = await fields(a);
  check('admin create', 'Lead_source__c', "'Instagram' (CRM canonical INSTAGRAM)", cf.sf_Lead_source__c, cf.sf_Lead_source__c === 'INSTAGRAM', 'SLeadTrigger:58');
  check('admin create', 'First_Source_Of_Enquiry__c', "'Instagram' (CRM canonical INSTAGRAM)", cf.sf_First_Source_Of_Enquiry__c, cf.sf_First_Source_Of_Enquiry__c === 'INSTAGRAM', 'SLeadTrigger:58,80');
  check('admin create', 'First_Approach_On__c', 'creation time', cf.sf_First_Approach_On__c, typeof cf.sf_First_Approach_On__c === 'string' && new Date(cf.sf_First_Approach_On__c as string) >= new Date(startedAt.getTime() - 1000), 'SLeadTrigger:82');
  check('admin create', 'Lead_Assigned__c', 'true', cf.sf_Lead_Assigned__c, cf.sf_Lead_Assigned__c === true, 'SLeadTrigger:125');
  check('admin create', 'Reassigned_By__c', 'creating user id', cf.sf_Reassigned_By__c, cf.sf_Reassigned_By__c === ADMIN, 'SLeadTrigger:126');
  check('admin create', 'Re_assigned_date__c', 'creation time', cf.sf_Re_assigned_date__c, typeof cf.sf_Re_assigned_date__c === 'string', 'SLeadTrigger:127');
  check('admin create', 'Is_dubai_lead__c', 'true', cf.sf_Is_dubai_lead__c, cf.sf_Is_dubai_lead__c === true, 'Dubai_Lead_Update flow');
  check('admin create', 'Secondary_Phone_with_Country_Code__c', 'digits starting 97150', cf.sf_Secondary_Phone_with_Country_Code__c, /^97150\d{7}$/.test(String(cf.sf_Secondary_Phone_with_Country_Code__c)), 'SLeadTrigger:31-35,44');
  check('admin create', 'Tertiary_Phone_with_Country_Code__c', "''", cf.sf_Tertiary_Phone_with_Country_Code__c, cf.sf_Tertiary_Phone_with_Country_Code__c === '', 'SLeadTrigger:37-41,45');
  check('admin create', 'Is_Under_Allocation__c', 'not set', cf.sf_Is_Under_Allocation__c, cf.sf_Is_Under_Allocation__c === undefined, 'SLeadTrigger:116 (false branch)');

  // 2. Sales user creates a lead
  const s = await createLead(SALES, 'Sales', 'sales', 'Website', {});
  ({ cf } = await fields(s));
  check('sales create', 'Is_Under_Allocation__c', 'true', cf.sf_Is_Under_Allocation__c, cf.sf_Is_Under_Allocation__c === true, 'SLeadTrigger:119');
  check('sales create', 'Lead_Status__c', "'Allocation'", cf.sf_Lead_Status__c, cf.sf_Lead_Status__c === 'Allocation', 'SLeadTrigger:120');
  check('sales create', 'First_Approach_On__c', 'not set', cf.sf_First_Approach_On__c, cf.sf_First_Approach_On__c === undefined, 'SLeadTrigger:50 (false branch)');
  check('sales create', 'Lead_source__c', "'Website' unchanged (CRM canonical WEBSITE)", cf.sf_Lead_source__c, cf.sf_Lead_source__c === 'WEBSITE', 'SLeadTrigger:51 (false branch)');

  // 3. Lead edits through the real update path
  const req = fakeReq(ADMIN, 'Admin');
  const ownerBefore = (await fields(a)).ownerId;
  const r1 = await updateLeadRecord(req, a, { customFields: { sf_Lead_Status__c: 'Abandoned' } }, TENANT);
  ({ cf } = await fields(a));
  check('status -> Abandoned', 'Abandoned_Date__c', 'now', cf.sf_Abandoned_Date__c, r1.status === 200 && typeof cf.sf_Abandoned_Date__c === 'string', 'SLeadTrigger:219-221');

  const r2 = await updateLeadRecord(req, a, { customFields: { sf_Lead_Status__c: 'Recovery - Pre Sales' } }, TENANT);
  ({ cf } = await fields(a));
  check("status -> 'Recovery - Pre Sales'", 'Pre_sales_user__c', 'previous owner', cf.sf_Pre_sales_user__c, r2.status === 200 && cf.sf_Pre_sales_user__c === ownerBefore, 'SLeadTrigger:425');
  check("status -> 'Recovery - Pre Sales'", 'Is_Unqualified__c', 'true', cf.sf_Is_Unqualified__c, cf.sf_Is_Unqualified__c === true, 'SLeadTrigger:428');
  check("status -> 'Recovery - Pre Sales'", 'Lead_Assigned__c', 'false', cf.sf_Lead_Assigned__c, cf.sf_Lead_Assigned__c === false, 'SLeadTrigger:431');
  check("status -> 'Recovery - Pre Sales'", 'IsPushed__c / Pushed_By__c', 'true / acting user', `${cf.sf_IsPushed__c} / ${cf.sf_Pushed_By__c}`, cf.sf_IsPushed__c === true && cf.sf_Pushed_By__c === ADMIN, 'SLeadTrigger:434-436');

  const r3 = await updateLeadRecord(req, a, { customFields: { sf_Lead_Status__c: 'Site Visit Scheduled' } }, TENANT);
  const after = await fields(a);
  check("status -> 'Site Visit Scheduled'", 'Rating', 'HOT', after.rating, r3.status === 200 && after.rating === 'HOT', 'Lead_After_Update flow');

  const logs = await prisma.auditLog.findMany({
    where: { tenantId: TENANT, action: 'SF_TRIGGER_RULE', leadId: { in: created } },
    select: { userId: true, newValues: true },
  });
  const logged = new Set(logs.map((log) => (log.newValues as Record<string, unknown>).salesforceField));
  for (const field of ['First_Approach_On__c', 'Lead_source__c', 'Is_dubai_lead__c', 'Abandoned_Date__c', 'Pre_sales_user__c', 'Rating']) {
    check('trigger-run log', field, 'SF_TRIGGER_RULE row, actor system', logged.has(field), logged.has(field) && logs.every((log) => log.userId === null), 'salesforceLeadRules.applySalesforceRuleWrites');
  }
  const afterCount = await prisma.auditLog.count({ where: { tenantId: TENANT, action: 'SF_TRIGGER_RULE' } });

  console.table(checks.map((c) => ({ ...c, actual: typeof c.actual === 'string' ? c.actual.slice(0, 32) : c.actual })));
  console.log(`SF_TRIGGER_RULE rows: ${before} before, ${afterCount} after (${afterCount - before} written by this run; ${logs.length} for the test leads)`);
  console.log(`${checks.filter((c) => c.ok).length}/${checks.length} checks passed`);
  if (checks.some((c) => !c.ok)) process.exitCode = 1;
}

async function cleanup() {
  if (keep || created.length === 0) return;
  // delete every row that references the test leads, then the leads themselves
  const refs = await prisma.$queryRaw<Array<{ table_name: string; column_name: string }>>`
    SELECT kcu.table_name, kcu.column_name
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
    JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name
    WHERE tc.constraint_type = 'FOREIGN KEY' AND ccu.table_name = 'Lead' AND kcu.table_name <> 'Lead'`;
  const ids = created.map((id) => `'${id.replace(/'/g, "''")}'`).join(',');
  await prisma.$transaction(async (tx) => {
    // enquiries / site visits may have their own children
    for (const child of ['Enquiry', 'SiteVisit', 'FollowUp']) {
      const childRefs = await tx.$queryRawUnsafe<Array<{ table_name: string; column_name: string }>>(`
        SELECT kcu.table_name, kcu.column_name FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
        JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name
        WHERE tc.constraint_type = 'FOREIGN KEY' AND ccu.table_name = '${child}' AND kcu.table_name <> '${child}'`);
      for (const ref of childRefs) {
        await tx.$executeRawUnsafe(`DELETE FROM "${ref.table_name}" WHERE "${ref.column_name}" IN (SELECT id FROM "${child}" WHERE "leadId" IN (${ids}))`);
      }
    }
    for (const ref of refs) {
      await tx.$executeRawUnsafe(`DELETE FROM "${ref.table_name}" WHERE "${ref.column_name}" IN (${ids})`);
    }
    await tx.$executeRawUnsafe(`DELETE FROM "Lead" WHERE id IN (${ids}) AND "lastName" LIKE '${MARK}%'`);
  });
  console.log(`cleaned up ${created.length} test lead(s) and their related rows`);
}

main()
  .catch((error) => { console.error(error); process.exitCode = 1; })
  .finally(async () => { await cleanup().catch((error) => { console.error('cleanup failed', error); process.exitCode = 1; }); await prisma.$disconnect(); });

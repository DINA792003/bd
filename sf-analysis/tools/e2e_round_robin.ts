/**
 * End-to-end check of the Salesforce lead round robin (RoundRobinHandler.assignLead) against the LOCAL database
 * (tenant DCT-RE), using the real CRM code paths.
 * Part 1 runs inside a transaction that is rolled back. Part 2 goes through processLeadEnquiry; its test leads
 * (lastName 'SF-RR-E2E') are deleted afterwards and the round-robin counters are restored to their earlier values.
 *
 * Run from apps/api:  npx tsx ../../sf-analysis/tools/e2e_round_robin.ts
 */
import { prisma } from '@dct-crm/db';
import { leadCreateSchema } from '@dct-crm/shared';
import { processLeadEnquiry } from '../../apps/api/src/services/enquiryProcessing';
import { assignLeadToProjectRoundRobinInTransaction } from '../../apps/api/src/services/rrQueue';

const TENANT = 'cmwxhltrl0000paq8ltisghwq';
const ADMIN = 'cmwxhltsj004rpaq83d0qcut7';
const SALES = 'cmwxhpvra007k5u8cjdyf41dj';
const HEIGHTS = 'cmwxhltt4005fpaq8yhjmj8hd';
const MARK = 'SF-RR-E2E';
const ROLLBACK = new Error('ROLLBACK');

const checks: Array<{ scenario: string; expected: unknown; actual: unknown; ok: boolean }> = [];
const created: string[] = [];
function check(scenario: string, expected: unknown, actual: unknown) {
  checks.push({ scenario, expected, actual, ok: JSON.stringify(expected) === JSON.stringify(actual) });
}

async function part1() {
  const leads = await prisma.lead.findMany({ where: { tenantId: TENANT }, select: { id: true }, take: 2 });
  if (leads.length < 2) throw new Error('need two leads in the tenant');
  const salesMembers = await prisma.rRQueueMember.findMany({
    where: { tenantId: TENANT, rrQueue: { projectId: HEIGHTS }, userType: 'Sales' },
    orderBy: { createdAt: 'asc' },
    select: { id: true, userId: true },
  });
  const [first, second] = salesMembers.map((member) => member.userId);
  await prisma.$transaction(async (tx) => {
    await tx.rRQueueMember.updateMany({ where: { tenantId: TENANT }, data: { lastAssignedTimeUser: null } });
    const assign = (leadId: string) => assignLeadToProjectRoundRobinInTransaction(tx, {
      tenantId: TENANT, leadId, projectId: HEIGHTS, userType: 'Sales', actorId: ADMIN, reason: 'e2e',
    });
    check('1st lead: never-assigned users, earliest member first', first, (await assign(leads[0].id)).assignedUserId);
    check('2nd lead: the other user (first one now has a last-assignment time)', second, (await assign(leads[1].id)).assignedUserId);
    check('3rd lead: back to the user assigned longest ago', first, (await assign(leads[0].id)).assignedUserId);
    const stamped = await tx.rRQueueMember.findMany({ where: { tenantId: TENANT, userId: first }, select: { lastAssignedTimeUser: true } });
    check('last-assignment time stamped on every membership of the user', true, stamped.every((member) => member.lastAssignedTimeUser !== null));
    await tx.rRQueueMember.updateMany({ where: { id: { in: salesMembers.map((member) => member.id) } }, data: { isAvailable: false } });
    check('nobody available: falls back to an unavailable Sales member (user assigned longest ago)', second, (await assign(leads[1].id)).assignedUserId);
    throw ROLLBACK;
  }).catch((error) => { if (error !== ROLLBACK) throw error; });
}

async function enquiry(userId: string, profileName: string, suffix: string, phone: string, projectId?: string) {
  const result = await processLeadEnquiry({
    tenantId: TENANT,
    userId,
    origin: 'user',
    creatorIsAdmin: profileName === 'Admin',
    profileName,
    lead: leadCreateSchema.parse({ lastName: `${MARK} ${suffix}`, company: MARK, phone, source: 'WEBSITE', projectId }),
    enquiry: { source: 'WEBSITE' },
  });
  if (!('leadId' in result) || !result.leadId) throw new Error(`enquiry failed: ${JSON.stringify(result).slice(0, 300)}`);
  if (!created.includes(result.leadId)) created.push(result.leadId);
  return result.leadId;
}

async function owner(leadId: string) {
  return (await prisma.lead.findUniqueOrThrow({ where: { id: leadId }, select: { ownerId: true } })).ownerId;
}

async function part2() {
  const preSales = (await prisma.rRQueueMember.findFirstOrThrow({
    where: { tenantId: TENANT, rrQueue: { projectId: HEIGHTS }, userType: 'Pre Sales' }, select: { userId: true },
  })).userId;
  const stamp = Date.now().toString().slice(-8);
  const withProject = await enquiry(ADMIN, 'Admin', 'project', `+9198${stamp}`, HEIGHTS);
  check('admin-created lead goes to Pre Sales round robin', preSales, await owner(withProject));
  await prisma.lead.update({ where: { id: withProject }, data: { status: 'LOST', lostAt: new Date(), ownerId: ADMIN } });
  await enquiry(SALES, 'Sales', 'project-reopen', `+9198${stamp}`, HEIGHTS);
  check('re-opened by a Sales user: Pre Sales round robin (SLeadTrigger:181), not Sales', preSales, await owner(withProject));

  const noProject = await enquiry(ADMIN, 'Admin', 'no-project', `+9197${stamp}`);
  await prisma.lead.update({ where: { id: noProject }, data: { status: 'LOST', lostAt: new Date(), ownerId: ADMIN } });
  await enquiry(SALES, 'Sales', 'no-project-reopen', `+9197${stamp}`);
  check('re-opened by a Sales user, round robin finds nobody: the Sales user keeps it', SALES, await owner(noProject));
}

async function cleanup() {
  if (!created.length) return;
  const ids = created.map((id) => `'${id.replace(/'/g, "''")}'`).join(',');
  await prisma.$transaction(async (tx) => {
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
    const refs = await tx.$queryRawUnsafe<Array<{ table_name: string; column_name: string }>>(`
      SELECT kcu.table_name, kcu.column_name FROM information_schema.table_constraints tc
      JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name
      JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name
      WHERE tc.constraint_type = 'FOREIGN KEY' AND ccu.table_name = 'Lead' AND kcu.table_name <> 'Lead'`);
    for (const ref of refs) await tx.$executeRawUnsafe(`DELETE FROM "${ref.table_name}" WHERE "${ref.column_name}" IN (${ids})`);
    await tx.$executeRawUnsafe(`DELETE FROM "Lead" WHERE id IN (${ids}) AND "lastName" LIKE '${MARK}%'`);
  });
  console.log(`cleaned up ${created.length} test lead(s)`);
}

async function main() {
  const queues = await prisma.rRQueue.findMany({ where: { tenantId: TENANT }, select: { id: true, previousId: true, leadCount: true } });
  const members = await prisma.rRQueueMember.findMany({
    where: { tenantId: TENANT }, select: { id: true, lastAssignedAt: true, currentLeadCount: true, lastAssignedTimeUser: true },
  });
  try {
    await part1();
    await part2();
  } finally {
    await cleanup();
    for (const queue of queues) await prisma.rRQueue.update({ where: { id: queue.id }, data: { previousId: queue.previousId, leadCount: queue.leadCount } });
    for (const member of members) {
      await prisma.rRQueueMember.update({
        where: { id: member.id },
        data: { lastAssignedAt: member.lastAssignedAt, currentLeadCount: member.currentLeadCount, lastAssignedTimeUser: member.lastAssignedTimeUser },
      });
    }
    console.log('round-robin counters restored');
  }
  for (const item of checks) console.log(`${item.ok ? 'PASS' : 'FAIL'}  ${item.scenario}  expected=${item.expected} actual=${item.actual}`);
  console.log(`${checks.filter((item) => item.ok).length}/${checks.length} passed`);
  if (checks.some((item) => !item.ok)) process.exitCode = 1;
}

main().catch((error) => { console.error(error); process.exitCode = 1; }).finally(() => prisma.$disconnect());

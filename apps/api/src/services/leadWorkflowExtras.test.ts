import { beforeEach, describe, expect, it, vi } from 'vitest';
import { normalizeOverdueFollowUps } from './leadWorkflowExtras';

const database = vi.hoisted(() => ({
  followUpFindMany: vi.fn(),
  followUpUpdateMany: vi.fn(),
  siteVisitFindMany: vi.fn(),
  siteVisitUpdateMany: vi.fn(),
  auditLogCreate: vi.fn(),
  transaction: vi.fn(),
}));

const tagging = vi.hoisted(() => ({
  tagLeadFollowUpEvents: vi.fn(),
  tagLeadSiteVisitEvents: vi.fn(),
}));

const followUpRules = vi.hoisted(() => ({
  markAwaitedFollowUps: vi.fn(),
}));

vi.mock('@dct-crm/db', () => ({
  prisma: {
    followUp: { findMany: database.followUpFindMany },
    siteVisit: { findMany: database.siteVisitFindMany },
    $transaction: database.transaction,
  },
}));

vi.mock('./leadEventTagging', () => tagging);
vi.mock('./salesforceFollowUpRules', () => followUpRules);
vi.mock('./workflow', () => ({ canTransitionStatus: vi.fn(() => true) }));

let transactionClient: Record<string, unknown>;

describe('overdue follow-up and Site Visit normalization', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    transactionClient = {
        followUp: { updateMany: database.followUpUpdateMany },
        siteVisit: { updateMany: database.siteVisitUpdateMany },
        auditLog: { create: database.auditLogCreate },
    };
    database.transaction.mockImplementation((callback: (tx: unknown) => Promise<unknown>) =>
      callback(transactionClient),
    );
    database.followUpFindMany.mockResolvedValue([]);
    database.siteVisitFindMany.mockResolvedValue([]);
    database.followUpUpdateMany.mockResolvedValue({ count: 1 });
    database.siteVisitUpdateMany.mockResolvedValue({ count: 1 });
    followUpRules.markAwaitedFollowUps.mockResolvedValue(0);
  });

  it('delegates overdue follow-up handling to the Salesforce scheduled-path rule', async () => {
    await normalizeOverdueFollowUps('tenant-1');

    expect(followUpRules.markAwaitedFollowUps).toHaveBeenCalledWith(transactionClient, 'tenant-1');
    expect(database.followUpUpdateMany).not.toHaveBeenCalled();
    expect(database.auditLogCreate).not.toHaveBeenCalled();
  });
});

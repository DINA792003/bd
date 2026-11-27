import express from 'express';
import type { Server } from 'http';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { bulkImportRecords, listRecords } from '../services/dynamicCrud';
import { EffectivePermissionService } from '../services/effectivePermissions';

const mocks = vi.hoisted(() => ({
  processLeadEnquiryBatch: vi.fn(),
  bulkImportRecords: vi.fn(),
  getRecord: vi.fn(),
  updateRecord: vi.fn(),
  getObjectDefinition: vi.fn(),
  getFieldDefinitions: vi.fn(),
  getUserObjectPermissions: vi.fn(),
  getUserFieldPermissions: vi.fn(),
  findProject: vi.fn(),
  updateProject: vi.fn(),
  createProjects: vi.fn(),
  createUnit: vi.fn(),
  findUnit: vi.fn(),
  updateUnit: vi.fn(),
  findBooking: vi.fn(),
  findFollowUp: vi.fn(),
  updateFollowUp: vi.fn(),
  findSiteVisit: vi.fn(),
  updateSiteVisit: vi.fn(),
  getSiteVisit: vi.fn(),
  canAccessSiteVisit: vi.fn(),
  findActivity: vi.fn(),
  updateActivity: vi.fn(),
  findCallDetail: vi.fn(),
  updateCallDetail: vi.fn(),
  canAccessActivity: vi.fn(),
  canAccessLeadId: vi.fn(),
  appendLeadProcessNote: vi.fn(),
  queryRaw: vi.fn(),
  findUser: vi.fn(),
  updateUser: vi.fn(),
  findTenant: vi.fn(),
  getRecordScope: vi.fn(),
  findLead: vi.fn(),
  findLeadDuplicatesBatch: vi.fn(),
  findEnquiry: vi.fn(),
  updateLead: vi.fn(),
  updateEnquiry: vi.fn(),
  canAccessLead: vi.fn(),
  createLeadImportJob: vi.fn(),
  updateLeadImportJob: vi.fn(),
  findLeadImportProfiles: vi.fn(),
  findBookedBucketSetting: vi.fn(),
  createAuditLog: vi.fn(),
  upsertLeadImportProfile: vi.fn(),
  isAdmin: true,
}));

vi.mock('@dct-crm/db', () => ({
  prisma: {
    project: { findFirst: mocks.findProject, update: mocks.updateProject, createMany: mocks.createProjects },
    unit: { create: mocks.createUnit, findFirst: mocks.findUnit, update: mocks.updateUnit },
    booking: { findFirst: mocks.findBooking },
    followUp: { findFirst: mocks.findFollowUp },
    siteVisit: { findFirst: mocks.findSiteVisit },
    activity: { findFirst: mocks.findActivity, update: mocks.updateActivity },
    callDetail: { findFirst: mocks.findCallDetail },
    user: { findFirst: mocks.findUser, update: mocks.updateUser },
    tenant: { findUnique: mocks.findTenant },
    lead: { findFirst: mocks.findLead, update: mocks.updateLead },
    enquiry: { findFirst: mocks.findEnquiry, update: mocks.updateEnquiry },
    leadImportJob: { create: mocks.createLeadImportJob, update: mocks.updateLeadImportJob },
    leadImportStatusProfile: { findMany: mocks.findLeadImportProfiles, upsert: mocks.upsertLeadImportProfile },
    bookedBucketSetting: { findUnique: mocks.findBookedBucketSetting },
    auditLog: { create: mocks.createAuditLog },
    $queryRaw: mocks.queryRaw,
    $transaction: (operations: any) => typeof operations === 'function'
      ? operations({
          lead: { update: mocks.updateLead },
          enquiry: { update: mocks.updateEnquiry },
          auditLog: { create: vi.fn() },
          unit: { update: mocks.updateUnit },
          project: { update: mocks.updateProject },
          booking: { findFirst: mocks.findBooking },
          followUp: { update: mocks.updateFollowUp },
          siteVisit: { update: mocks.updateSiteVisit, findUniqueOrThrow: mocks.getSiteVisit },
          callDetail: { update: mocks.updateCallDetail },
        })
      : Promise.all(operations),
  },
  unitFieldTags: (unit: Record<string, unknown>) => ({
    Unit_Number__c: unit.number ?? null,
    Area__c: unit.areaField ?? null,
    Project__c: unit.projectId ?? null,
  }),
  readTaggedArea: () => null,
}));
vi.mock('../middleware/auth', () => ({
  authenticate: (req: any, _res: any, next: any) => {
    req.user = { id: 'import-user', tenantId: 'tenant-a', profileName: 'Admin', isAdmin: mocks.isAdmin, isSuperAdmin: false };
    req.tenantId = 'tenant-a';
    next();
  },
}));
vi.mock('../middleware/permissions', () => ({
  requirePermission: () => (_req: any, _res: any, next: any) => next(),
}));
vi.mock('../services/dynamicCrud', () => ({
  bulkImportRecords: mocks.bulkImportRecords,
  getRecord: mocks.getRecord,
  updateRecord: mocks.updateRecord,
  listRecords: vi.fn(),
}));
vi.mock('../services/metadata', () => ({
  getObjectDefinition: mocks.getObjectDefinition,
  getFieldDefinitions: mocks.getFieldDefinitions,
  getUserObjectPermissions: mocks.getUserObjectPermissions,
  getUserFieldPermissions: mocks.getUserFieldPermissions,
}));
vi.mock('../services/recordAccess', () => ({
  applyScope: (where: any, scope: any) => ({ ...where, ...scope }),
  canAccessLead: mocks.canAccessLead,
  canAccessSiteVisit: mocks.canAccessSiteVisit,
  canAccessActivity: mocks.canAccessActivity,
  canAccessLeadId: mocks.canAccessLeadId,
  getReportRecordAccessClause: vi.fn().mockResolvedValue(null),
  getLeadRecordScope: vi.fn().mockResolvedValue(null),
  getRecordScope: mocks.getRecordScope,
  getScopeClause: vi.fn().mockResolvedValue(null),
  leadScopeClause: vi.fn().mockReturnValue(null),
}));
vi.mock('../services/leadNotes', () => ({ appendLeadProcessNote: mocks.appendLeadProcessNote }));
vi.mock('../services/enquiryProcessing', () => ({
  processLeadEnquiry: vi.fn(),
  processLeadEnquiryBatch: mocks.processLeadEnquiryBatch,
  leadDuplicateInputForEnquiry: (input: any) => ({
    phones: [
      { field: 'phone', value: input.lead.phone, countryCode: input.enquiry.countryCode },
      { field: 'mobile', value: input.lead.mobile, countryCode: input.enquiry.countryCode },
      { field: 'secondaryPhone', value: input.enquiry.secondaryPhone, countryCode: input.enquiry.secondaryCountryCode },
      { field: 'tertiaryPhone', value: input.enquiry.tertiaryPhone, countryCode: input.enquiry.tertiaryCountryCode },
    ],
    emails: [
      { field: 'email', value: input.lead.email },
      { field: 'secondaryEmail', value: input.enquiry.secondaryEmail },
      { field: 'tertiaryEmail', value: input.enquiry.tertiaryEmail },
    ],
  }),
  sourceEnumValue: (source: string) => source,
}));
vi.mock('../services/leadDuplicateDetection', () => ({
  duplicateLeadFields: (matches: Array<{ evidence?: Array<{ contactKey: string }> }>) => {
    const fields = new Set(matches.flatMap((match) => (match.evidence || []).map(({ contactKey }) =>
      contactKey.startsWith('PHONE:') ? 'phone' : 'email',
    )));
    const orderedFields: Array<'phone' | 'email'> = ['phone', 'email'];
    return orderedFields.filter((field) => fields.has(field));
  },
  duplicateLeadMessage: (fields: string[]) => fields.includes('phone') && fields.includes('email')
    ? 'This phone number and email already exist in your tenant.'
    : fields.includes('phone')
      ? 'This phone number already exists in your tenant.'
      : 'This email already exists in your tenant.',
  findLeadDuplicatesBatch: mocks.findLeadDuplicatesBatch,
  leadDuplicateContactKeys: (input: any) => [
    ...input.phones.flatMap((phone: any) => {
      const digits = String(phone.value || '').replace(/\D/g, '');
      return digits ? [`PHONE:+${phone.countryCode || '91'}${digits.replace(/^0+/, '')}`] : [];
    }),
    ...input.emails.flatMap((email: any) => {
      const value = String(email.value || '').trim().toLowerCase();
      return value ? [`EMAIL:${value}`] : [];
    }),
  ],
}));
vi.mock('../services/leadPicklists', () => ({
  getLeadPicklistOptions: vi.fn().mockResolvedValue(new Map([
    ['source', new Set(['WEBSITE', 'REFERRAL'])],
    ['firstCampaign', new Set(['SUMMER'])],
    ['lastCampaign', new Set(['FOLLOW_UP'])],
    ['leadInterest', new Set(['HOT', 'WARM', 'COLD'])],
  ])),
  validateLeadPicklists: (values: Record<string, unknown>, options: Map<string, Set<string>>) => {
    for (const field of ['source', 'firstCampaign', 'lastCampaign', 'leadInterest']) {
      const value = values[field];
      if (value && !options.get(field)?.has(String(value))) return { field, message: 'Invalid configured picklist value' };
    }
    return null;
  },
}));

import { dataAdministrationRoutes } from './dataAdministration';

const servers: Server[] = [];
const persistedCustomRecord = {
  id: 'custom-record',
  recordNumber: 'CU-00001',
  ownerId: 'import-user',
  data: { name: 'Persisted row' },
  isActive: true,
  createdBy: 'import-user',
  createdAt: new Date('2026-01-01T00:00:00.000Z'),
  updatedBy: 'import-user',
  updatedAt: new Date('2026-01-01T00:00:00.000Z'),
};

async function importLeads(csv: string, fields = ['firstName', 'lastName', 'phone', 'source']) {
  const app = express();
  app.use(express.json({ limit: '100mb' }));
  app.use('/api/data', dataAdministrationRoutes);
  const server = app.listen(0);
  servers.push(server);
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Expected a TCP server address');
  return fetch(`http://127.0.0.1:${address.port}/api/data/import`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      objectName: 'Lead',
      fields,
      csv,
    }),
  });
}

async function requestLeadImportProfiles(method: 'GET' | 'PUT', body?: unknown) {
  const app = express();
  app.use(express.json());
  app.use('/api/data', dataAdministrationRoutes);
  const server = app.listen(0);
  servers.push(server);
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Expected a TCP server address');
  return fetch(`http://127.0.0.1:${address.port}/api/data/import/lead-status-profiles`, {
    method,
    headers: { 'Content-Type': 'application/json' },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  });
}

async function importUnits(csv: string, fields: string[]) {
  const app = express();
  app.use(express.json({ limit: '100mb' }));
  app.use('/api/data', dataAdministrationRoutes);
  const server = app.listen(0);
  servers.push(server);
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Expected a TCP server address');
  return fetch(`http://127.0.0.1:${address.port}/api/data/import`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ objectName: 'Unit', fields, csv }),
  });
}

async function importCustomObject(csv: string, objectName = 'CustomObject') {
  const app = express();
  app.use(express.json({ limit: '100mb' }));
  app.use('/api/data', dataAdministrationRoutes);
  const server = app.listen(0);
  servers.push(server);
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Expected a TCP server address');
  return fetch(`http://127.0.0.1:${address.port}/api/data/import`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      objectName,
      fields: ['name'],
      csv,
    }),
  });
}

async function updateLeads(csv: string, fields = ['originalSubmissionId', 'source', 'phone'], objectName = 'Lead') {
  const app = express();
  app.use(express.json({ limit: '100mb' }));
  app.use('/api/data', dataAdministrationRoutes);
  const server = app.listen(0);
  servers.push(server);
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Expected a TCP server address');
  return fetch(`http://127.0.0.1:${address.port}/api/data/update`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ objectName, fields, csv }),
  });
}

async function exportCustomObject() {
  const app = express();
  app.use(express.json());
  app.use('/api/data', dataAdministrationRoutes);
  const server = app.listen(0);
  servers.push(server);
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Expected a TCP server address');
  return fetch(`http://127.0.0.1:${address.port}/api/data/export/CustomObject?tenantId=tenant-a&fields=name`);
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.isAdmin = true;
  mocks.getObjectDefinition.mockResolvedValue({ id: 'lead-object' });
  mocks.findProject.mockResolvedValue({ id: 'project-a' });
  mocks.findUser.mockResolvedValue({ id: 'admin-a' });
  mocks.getRecordScope.mockResolvedValue({ type: 'ALL' });
  mocks.findLeadImportProfiles.mockResolvedValue([]);
  mocks.findBookedBucketSetting.mockResolvedValue(null);
  mocks.createLeadImportJob.mockResolvedValue({ id: 'import-job-a' });
  mocks.updateLeadImportJob.mockResolvedValue({ id: 'import-job-a' });
  mocks.createAuditLog.mockResolvedValue({ id: 'audit-a' });
  mocks.upsertLeadImportProfile.mockResolvedValue({ id: 'profile-a' });
  mocks.getFieldDefinitions.mockResolvedValue(
    ['firstName', 'lastName', 'phone', 'email', 'source'].map((name) => ({
      name,
      required: false,
      isActive: true,
      isSystemField: false,
      fieldType: 'text',
    })),
  );
  mocks.processLeadEnquiryBatch.mockImplementation(async (inputs: unknown[]) =>
    inputs.map((_, index) => index === 0
      ? { action: 'NEW_LEAD', leadId: 'lead-a', lead: { id: 'lead-a' }, enquiry: { id: 'enquiry-a' } }
      : { action: 'EXISTING_ACTIVE', leadId: 'lead-b', lead: { id: 'lead-b' }, enquiry: { id: 'enquiry-b' } }),
  );
  mocks.bulkImportRecords.mockResolvedValue({ created: 1, errors: [], rowResults: [{ index: 0, status: 'success', id: 'custom-record', action: 'CREATE' }] });
  mocks.getUserObjectPermissions.mockResolvedValue({ canUpdate: true, modifyAll: false });
  mocks.getUserFieldPermissions.mockResolvedValue([]);
  mocks.getRecord.mockResolvedValue({ id: 'custom-record', ownerId: 'import-user', isActive: true });
  mocks.updateRecord.mockResolvedValue({ id: 'custom-record' });
  mocks.createUnit.mockResolvedValue({ id: 'unit-1' });
  mocks.updateProject.mockResolvedValue({ id: 'project-a' });
  mocks.createProjects.mockResolvedValue({ count: 2 });
  mocks.findUnit.mockResolvedValue(null);
  mocks.findBooking.mockResolvedValue(null);
  mocks.canAccessSiteVisit.mockResolvedValue(true);
  mocks.canAccessActivity.mockResolvedValue(true);
  mocks.canAccessLeadId.mockResolvedValue(true);
  mocks.appendLeadProcessNote.mockResolvedValue(undefined);
  mocks.queryRaw.mockResolvedValue([]);
  mocks.findLeadDuplicatesBatch.mockImplementation(async (_db: unknown, _tenantId: string, inputs: unknown[]) =>
    inputs.map(() => []),
  );
  mocks.canAccessLead.mockResolvedValue(true);
  mocks.findEnquiry.mockResolvedValue({
    id: 'enquiry-a',
    tenantId: 'tenant-a',
    originalSubmissionId: 'WEBSITE:external-1',
    source: 'WEBSITE',
    leadId: 'lead-a',
    phone: '9876543210',
    countryCode: '91',
    lead: {
      id: 'lead-a',
      tenantId: 'tenant-a',
      firstName: 'Old',
      lastName: 'Lead',
      phone: '9876543210',
      email: null,
      source: 'WEBSITE',
      customFields: { existing: 'kept' },
      ownerId: 'import-user',
      creatorId: 'import-user',
    },
  });
});

afterEach(async () => {
  await Promise.all(servers.splice(0).map((server) => new Promise<void>((resolve, reject) => {
    server.close((error) => error ? reject(error) : resolve());
  })));
});

describe('POST /api/data/import Lead batching', () => {
  it('restricts Lead imports to tenant administrators', async () => {
    mocks.isAdmin = false;
    const response = await importLeads('firstName,lastName,phone,source\nNew,Lead,9876543210,WEBSITE');

    expect(response.status).toBe(403);
    expect(mocks.processLeadEnquiryBatch).not.toHaveBeenCalled();
    expect(mocks.createLeadImportJob).not.toHaveBeenCalled();
  });

  it('loads and saves tenant-scoped status profile settings', async () => {
    mocks.findLeadImportProfiles.mockResolvedValue([{ status: 'NEW', profileNames: ['New Intake'] }]);
    const loaded = await requestLeadImportProfiles('GET');
    expect(loaded.status).toBe(200);
    const loadedPayload = await loaded.json() as {
      data: { profiles: Array<{ status: string; profileNames: string[]; userType: string }> };
    };
    expect(loadedPayload.data.profiles).toEqual(expect.arrayContaining([{ status: 'NEW', profileNames: ['New Intake'], userType: 'Pre Sales' }]));
    expect(mocks.findLeadImportProfiles).toHaveBeenCalledWith({ where: { tenantId: 'tenant-a' } });

    const saved = await requestLeadImportProfiles('PUT', {
      profiles: [{ status: 'NEW', profileNames: ['New Intake'] }],
    });
    expect(saved.status).toBe(200);
    expect(mocks.upsertLeadImportProfile).toHaveBeenCalledWith(expect.objectContaining({
      where: { tenantId_status: { tenantId: 'tenant-a', status: 'NEW' } },
      create: expect.objectContaining({ tenantId: 'tenant-a', updatedById: 'import-user' }),
    }));
  });

  it('submits all rows to one transactional batch operation and reports linked enquiries', async () => {
    const response = await importLeads(
      'firstName,lastName,phone,source\nNew,Unique,9876543210,WEBSITE\nExisting,Duplicate,9876543211,REFERRAL',
    );

    expect(response.status).toBe(201);
    expect(mocks.processLeadEnquiryBatch).toHaveBeenCalledOnce();
    expect(mocks.processLeadEnquiryBatch.mock.calls[0][0]).toHaveLength(2);
    expect(await response.json()).toMatchObject({
      success: true,
      data: {
        count: 1,
        linkedEnquiries: 1,
        rowResults: [
          { index: 0, status: 'success', id: 'lead-a', action: 'NEW_LEAD' },
          { index: 1, status: 'success', id: 'lead-b', action: 'EXISTING_ACTIVE' },
        ],
      },
    });

    describe('POST /api/data/update Lead', () => {
      it('updates only the tenant Lead matched by the explicit source-system ID and preserves blanks', async () => {
        const response = await updateLeads(
          'originalSubmissionId,source,phone\nexternal-1,WEBSITE,',
        );

        expect(response.status).toBe(200);
        expect(mocks.findEnquiry).toHaveBeenCalledWith({
          where: { tenantId: 'tenant-a', originalSubmissionId: 'WEBSITE:external-1' },
          include: { lead: true },
        });
        expect(mocks.updateLead).toHaveBeenCalledWith({
          where: { id: 'lead-a' },
          data: { source: 'WEBSITE' },
        });
        await expect(response.json()).resolves.toMatchObject({
          success: true,
          data: { count: 1, rowResults: [{ index: 0, status: 'success' }] },
        });
      });

      it('creates an unmatched Lead only when the explicit source-system ID and required data are supplied', async () => {
        mocks.findEnquiry.mockResolvedValueOnce(null);
        const response = await updateLeads(
          'originalSubmissionId,source,phone,lastName\nexternal-new,WEBSITE,9876543212,New',
          ['originalSubmissionId', 'source', 'phone', 'lastName'],
        );

        expect(response.status).toBe(200);
        expect(mocks.processLeadEnquiryBatch).toHaveBeenCalledWith(
          [expect.objectContaining({
            tenantId: 'tenant-a',
            lead: expect.objectContaining({ lastName: 'New', phone: '9876543212', source: 'WEBSITE' }),
            enquiry: expect.objectContaining({ source: 'WEBSITE', originalSubmissionId: 'external-new' }),
          })],
          { rejectDuplicates: true },
        );
        await expect(response.json()).resolves.toMatchObject({
          success: true,
          data: { count: 1, created: 1, updated: 0 },
        });
      });

      it('refuses to update Leads without an explicit external/source-system ID mapping', async () => {
        const response = await updateLeads('source,phone\nWEBSITE,9876543210', ['source', 'phone']);

        expect(response.status).toBe(400);
        await expect(response.json()).resolves.toMatchObject({
          success: false,
          error: expect.stringContaining('Contact details are never used as update keys'),
        });
        expect(mocks.findEnquiry).not.toHaveBeenCalled();
      });
    });
  });

  it('accepts 50,000 lead rows and processes them in bounded batches', async () => {
    mocks.processLeadEnquiryBatch.mockImplementation(async (inputs: unknown[]) =>
      inputs.map(() => ({ action: 'NEW_LEAD' })),
    );
    const csv = [
      'firstName,lastName,phone,source',
      ...Array.from({ length: 50_000 }, (_, index) =>
        `Lead${index},Upload,98765${String(index).padStart(5, '0')},WEBSITE`,
      ),
    ].join('\n');

    const response = await importLeads(csv);

    expect(response.status).toBe(201);
    expect(mocks.processLeadEnquiryBatch).toHaveBeenCalledTimes(100);
    expect(mocks.processLeadEnquiryBatch.mock.calls.every(([batch]) => batch.length <= 500)).toBe(true);
    await expect(response.json()).resolves.toMatchObject({
      success: true,
      data: { count: 50_000, linkedEnquiries: 0 },
    });
  }, 30_000);

  it('normalizes display labels for lead statuses before validation and import', async () => {
    mocks.getFieldDefinitions.mockResolvedValue([
      ...['firstName', 'lastName', 'phone', 'source'].map((name) => ({
        name,
        required: false,
        isActive: true,
        isSystemField: false,
        fieldType: 'text',
      })),
      { name: 'status', required: false, isActive: true, isSystemField: false, fieldType: 'picklist' },
    ]);

    const response = await importLeads(
      'firstName,lastName,phone,source,status\nNew,Unique,9876543210,WEBSITE,New\nSecond,Unique,9876543211,WEBSITE,Site Visit Scheduled',
      ['firstName', 'lastName', 'phone', 'source', 'status'],
    );

    expect(response.status).toBe(201);
    expect(mocks.processLeadEnquiryBatch.mock.calls[0][0]).toMatchObject([
      { lead: { status: 'NEW' }, importAssignment: { status: 'NEW', userType: 'Pre Sales', fallbackOwnerId: 'admin-a' } },
      { lead: { status: 'SITE_VISIT_SCHEDULED' }, importAssignment: { status: 'SITE_VISIT_SCHEDULED', userType: 'SVC' } },
    ]);
  });

  it('uses tenant-configured profile names and accepts an active mapped Owner override', async () => {
    mocks.findLeadImportProfiles.mockResolvedValue([{ status: 'NEW', profileNames: ['New Intake'] }]);
    mocks.findUser
      .mockResolvedValueOnce({ id: 'admin-a' })
      .mockResolvedValueOnce({ id: 'owner-b' });
    const response = await importLeads(
      'firstName,lastName,phone,source,status,ownerId\nNew,Lead,9876543210,WEBSITE,New,owner@example.com',
      ['firstName', 'lastName', 'phone', 'source', 'status', 'ownerId'],
    );

    expect(response.status).toBe(201);
    expect(mocks.processLeadEnquiryBatch.mock.calls[0][0]).toMatchObject([{
      importAssignment: {
        status: 'NEW',
        fallbackOwnerId: 'admin-a',
        importJobId: 'import-job-a',
        ownerId: 'owner-b',
        userType: 'Pre Sales',
        profileNames: ['New Intake'],
      },
    }]);
    await expect(response.json()).resolves.toMatchObject({
      data: { job: { id: 'import-job-a', status: 'COMPLETED', createdCount: 1 } },
    });
  });

  it('rejects a mapped Owner that is not active in the authenticated tenant', async () => {
    mocks.findUser
      .mockResolvedValueOnce({ id: 'admin-a' })
      .mockResolvedValueOnce(null);
    const response = await importLeads(
      'firstName,lastName,phone,source,ownerId\nNew,Lead,9876543210,WEBSITE,inactive@example.com',
      ['firstName', 'lastName', 'phone', 'source', 'ownerId'],
    );

    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toMatchObject({
      data: { rowResults: [{ row: 2, status: 'failed', error: expect.stringContaining('Mapped owner was not found or is inactive') }] },
    });
    expect(mocks.processLeadEnquiryBatch).not.toHaveBeenCalled();
  });

  it('rejects unknown status labels with a row-specific validation error', async () => {
    const response = await importLeads(
      'firstName,lastName,phone,source,status\nNew,Lead,9876543210,WEBSITE,Not a status',
      ['firstName', 'lastName', 'phone', 'source', 'status'],
    );

    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toMatchObject({
      success: false,
      data: { rowResults: [{ index: 0, row: 2, status: 'failed', safeToRetry: true, error: expect.stringContaining('Invalid Lead status') }] },
    });
    expect(mocks.processLeadEnquiryBatch).not.toHaveBeenCalled();
  });

  it('defaults blank status to NEW and sends Booked leads to the administrator fallback', async () => {
    const response = await importLeads(
      'firstName,lastName,phone,source,status\nNew,Lead,9876543210,WEBSITE,\nBooked,Lead,9876543211,WEBSITE,Booked',
      ['firstName', 'lastName', 'phone', 'source', 'status'],
    );

    expect(response.status).toBe(201);
    expect(mocks.processLeadEnquiryBatch.mock.calls[0][0]).toMatchObject([
      { importAssignment: { status: 'NEW', userType: 'Pre Sales', fallbackOwnerId: 'admin-a' } },
      { importAssignment: { status: 'BOOKED', userType: undefined, fallbackOwnerId: 'admin-a' } },
    ]);
  });

  it('validates Lead rows independently and imports valid rows alongside invalid rows', async () => {
    const response = await importLeads(
      'firstName,lastName,phone,source\nMissing,,9876543210,WEBSITE\nValid,Lead,9876543211,WEBSITE',
    );

    expect(response.status).toBe(201);
    expect(mocks.processLeadEnquiryBatch).toHaveBeenCalledOnce();
    expect(mocks.processLeadEnquiryBatch.mock.calls[0][0]).toHaveLength(1);
    await expect(response.json()).resolves.toMatchObject({
      success: true,
      data: {
        count: 1,
        errors: [{ index: 0, row: 2 }],
        rowResults: [
          { index: 0, row: 2, status: 'failed' },
          { index: 1, row: 3, status: 'success' },
        ],
      },
    });
  });

  it('maps supported custom Lead fields into customFields while preserving standard fields', async () => {
    mocks.getFieldDefinitions.mockResolvedValue([
      ...['firstName', 'lastName', 'phone', 'source'].map((name) => ({
        name,
        required: false,
        isActive: true,
        isSystemField: false,
        fieldType: 'text',
      })),
      { name: 'External_Region__c', label: 'External Region', required: false, isActive: true, isSystemField: false, fieldType: 'text' },
    ]);

    const response = await importLeads(
      'firstName,lastName,phone,source,External_Region__c\nAva,Lead,9876543210,WEBSITE,South',
      ['firstName', 'lastName', 'phone', 'source', 'External_Region__c'],
    );

    expect(response.status).toBe(201);
    expect(mocks.processLeadEnquiryBatch.mock.calls[0][0]).toMatchObject([
      { lead: { firstName: 'Ava', customFields: { External_Region__c: 'South' } } },
    ]);
  });

  it('resolves Salesforce allocated-project names to tenant projects for RR assignment', async () => {
    mocks.getFieldDefinitions.mockResolvedValue([
      ...['firstName', 'lastName', 'phone', 'source'].map((name) => ({
        name,
        required: false,
        isActive: true,
        isSystemField: false,
        fieldType: 'text',
      })),
      { name: 'sf_allocated_project__c', label: 'Allocated Project', required: false, isActive: true, isSystemField: false, fieldType: 'text' },
    ]);

    const response = await importLeads(
      'firstName,lastName,phone,source,sf_allocated_project__c\nNew,Unique,9876543210,WEBSITE,DCT Valley',
      ['firstName', 'lastName', 'phone', 'source', 'sf_allocated_project__c'],
    );

    expect(response.status).toBe(201);
    expect(mocks.findProject).toHaveBeenCalledWith({
      where: {
        tenantId: 'tenant-a',
        isActive: true,
        OR: [
          { id: 'DCT Valley' },
          { name: { equals: 'DCT Valley', mode: 'insensitive' } },
        ],
      },
      select: { id: true },
    });
    expect(mocks.processLeadEnquiryBatch.mock.calls[0][0]).toMatchObject([
      { lead: { projectId: 'project-a' } },
    ]);
  });

  it('rejects allocated-project values that do not belong to the authenticated tenant', async () => {
    mocks.getFieldDefinitions.mockResolvedValue([
      ...['firstName', 'lastName', 'phone', 'source'].map((name) => ({
        name,
        required: false,
        isActive: true,
        isSystemField: false,
        fieldType: 'text',
      })),
      { name: 'sf_allocated_project__c', label: 'Allocated Project', required: false, isActive: true, isSystemField: false, fieldType: 'text' },
    ]);
    mocks.findProject.mockResolvedValue(null);

    const response = await importLeads(
      'firstName,lastName,phone,source,sf_allocated_project__c\nNew,Unique,9876543210,WEBSITE,Other Company Project',
      ['firstName', 'lastName', 'phone', 'source', 'sf_allocated_project__c'],
    );

    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toMatchObject({
      success: false,
      error: 'Import failed on row 2: Project "Other Company Project" was not found for this company.',
    });
    expect(mocks.processLeadEnquiryBatch).not.toHaveBeenCalled();
  });

  it('reports a conflicting row as rolled back rather than claiming earlier rows persisted', async () => {
    mocks.processLeadEnquiryBatch.mockRejectedValue(
      Object.assign(new Error('DUPLICATE_CONFLICT'), { rowIndex: 1, leadIds: ['lead-a', 'lead-b'] }),
    );
    const response = await importLeads(
      'firstName,lastName,phone,source\nFirst,Unique,9876543210,WEBSITE\nOther,Ambiguous,9876543211,REFERRAL',
    );

    expect(response.status).toBe(409);
    expect(await response.json()).toMatchObject({
      success: false,
      action: 'DUPLICATE_CONFLICT',
      row: 3,
      importedCount: 0,
      data: {
        rowResults: [
          { index: 0, status: 'failed' },
          { index: 1, status: 'failed', error: 'Import stopped at row 3: Multiple or changed duplicate matches require review.' },
        ],
      },
    });
  });

  it('reports duplicate contact rows within the uploaded file and retains spreadsheet row numbers', async () => {
    const response = await importLeads(
      'firstName,lastName,phone,email,source\nFirst,Unique,9876543210,Sales@Example.com,WEBSITE\nSecond,Unique,(987) 654-3210,sales@example.com,REFERRAL',
      ['firstName', 'lastName', 'phone', 'email', 'source'],
    );
    expect(response.status).toBe(201);
    await expect(response.json()).resolves.toMatchObject({
      success: true,
      data: {
        count: 1,
        errors: [{
          row: 3,
          duplicateFields: ['phone', 'email'],
          error: 'This phone number and email already exist in your tenant. Duplicate also appears in this upload.',
        }],
        rowResults: [
          { row: 2, status: 'success' },
          { row: 3, status: 'failed', duplicateFields: ['phone', 'email'] },
        ],
      },
    });
    expect(mocks.processLeadEnquiryBatch).toHaveBeenCalledOnce();
    expect(mocks.processLeadEnquiryBatch.mock.calls[0][0]).toHaveLength(1);
  });

  it('reports existing tenant duplicates without disclosing the matching lead', async () => {
    mocks.findLeadDuplicatesBatch.mockImplementationOnce(async (_db: unknown, _tenantId: string, inputs: any[]) =>
      inputs.map(() => [{
        evidence: [
          { contactKey: 'PHONE:+919876543210' },
          { contactKey: 'EMAIL:sales@example.com' },
        ],
      }]),
    );

    const response = await importLeads(
      'firstName,lastName,phone,email,source\nNew,Lead,9876543210,sales@example.com,WEBSITE',
      ['firstName', 'lastName', 'phone', 'email', 'source'],
    );
    expect(response.status).toBe(409);
    await expect(response.json()).resolves.toMatchObject({
      success: false,
      code: 'DUPLICATE_LEAD',
      data: {
        count: 0,
        errors: [{
          row: 2,
          duplicateFields: ['phone', 'email'],
          error: 'This phone number and email already exist in your tenant.',
        }],
        rowResults: [{ row: 2, status: 'failed' }],
      },
    });
    expect(mocks.processLeadEnquiryBatch).not.toHaveBeenCalled();
  });

  describe('POST /api/data/import Unit', () => {
    it('writes Unit API names onto the unit columns', async () => {
      mocks.getObjectDefinition.mockResolvedValue({ id: 'unit-object' });
      mocks.findProject.mockResolvedValue({ id: 'project-test', name: 'test', projectType: null });
      mocks.getFieldDefinitions.mockResolvedValue([
        ['Project__c', 'lookup'],
        ['Unit_Number__c', 'text'],
        ['Unit_Type__c', 'picklist'],
        ['Block__c', 'text'],
        ['Floor__c', 'number'],
        ['Unit_Price__c', 'currency'],
        ['Area__c', 'number'],
        ['Status__c', 'picklist'],
        ['Buildup_Area__c', 'number'],
        ['Allowed_Discountt__c', 'text'],
        ['Minimum_Booking_Amount__c', 'number'],
      ].map(([name, fieldType]) => ({
        name,
        fieldType,
        required: false,
        isActive: true,
        isSystemField: false,
      })));

      const fields = [
        'Project__c', 'Unit_Number__c', 'Unit_Type__c', 'Block__c', 'Floor__c', 'Unit_Price__c',
        'Area__c', 'Status__c', 'Buildup_Area__c', 'Allowed_Discountt__c', 'Minimum_Booking_Amount__c',
      ];
      const response = await importUnits(
        [
          fields.join(','),
          'test,A-101,Apartment,Block 1,1,5270000,850,AVAILABLE,720,50000,100000',
        ].join('\n'),
        fields,
      );

      expect(response.status).toBe(201);
      await expect(response.json()).resolves.toMatchObject({
        data: { rowResults: [{ index: 0, status: 'success', id: 'unit-1', action: 'CREATE' }] },
      });
      expect(mocks.createUnit).toHaveBeenCalledWith({
        data: expect.objectContaining({
          tenantId: 'tenant-a',
          projectId: 'project-test',
          number: 'A-101',
          type: 'Apartment',
          block: 'Block 1',
          floor: 1,
          price: 5270000,
          status: 'AVAILABLE',
          buildupArea: 720,
          allowedDiscount: '50000',
          minimumBookingAmount: 100000,
          createdById: 'import-user',
          unitCode: 'U-0001',
          customFields: expect.objectContaining({ Area__c: 850, Unit_Number__c: 'A-101' }),
        }),
      });
      const created = mocks.createUnit.mock.calls[0][0].data;
      expect(created).not.toHaveProperty('Unit_Number__c');
      expect(created).not.toHaveProperty('creatorId');
      expect(created).not.toHaveProperty('Project__c');
    });
  });

  describe('POST /api/data/import custom objects', () => {
    it('returns the IDs assigned to standard batch records in source order', async () => {
      mocks.getObjectDefinition.mockResolvedValue({ id: 'project-object' });
      mocks.getFieldDefinitions.mockResolvedValue([
        { name: 'name', required: true, isActive: true, isSystemField: false, fieldType: 'text' },
      ]);
      const response = await importCustomObject('name\nFirst\nSecond', 'Project');
      const saved = mocks.createProjects.mock.calls[0][0].data;
      expect(response.status).toBe(201);
      await expect(response.json()).resolves.toMatchObject({
        data: { rowResults: [
          { index: 0, status: 'success', id: saved[0].id, action: 'CREATE' },
          { index: 1, status: 'success', id: saved[1].id, action: 'CREATE' },
        ] },
      });

      expect(saved[0].id).not.toBe(saved[1].id);
    });

    it('returns row-specific required-field failures without importing any rows', async () => {
      mocks.getObjectDefinition.mockResolvedValue({ id: 'custom-object' });
      mocks.getFieldDefinitions.mockResolvedValue([
        { name: 'name', required: true, isActive: true, isSystemField: false, fieldType: 'text' },
      ]);

      const response = await importCustomObject('name\n""\nValid row');

      expect(response.status).toBe(400);
      await expect(response.json()).resolves.toMatchObject({
        success: false,
        notProcessed: true,
        data: {
          count: 0,
          errors: [{ index: 0, error: 'Import failed on row 2: Empty required fields: name' }],
          rowResults: [
            { index: 0, status: 'failed', error: 'Import failed on row 2: Empty required fields: name' },
            { index: 1, status: 'failed', error: 'Not imported because validation failed on row 2.' },
          ],
        },
      });
      expect(bulkImportRecords).not.toHaveBeenCalled();
    });

    describe('POST /api/data/update custom objects', () => {
      it('updates only an accessible custom record using its ID', async () => {
        mocks.getObjectDefinition.mockResolvedValue({ id: 'custom-object', name: 'CustomObject', objectType: 'custom' });
        mocks.getFieldDefinitions.mockResolvedValue([{ name: 'name', required: false, isActive: true, isSystemField: false, fieldType: 'text' }]);
        mocks.getRecord
          .mockResolvedValueOnce({ id: 'custom-record', ownerId: 'import-user', isActive: true })
          .mockResolvedValueOnce({ id: 'other-record', ownerId: 'other-user', isActive: true });
        const response = await updateLeads('id,name\ncustom-record,New name\nother-record,Denied', ['id', 'name'], 'CustomObject');
        expect(response.status).toBe(200);
        await expect(response.json()).resolves.toMatchObject({
          data: { rowResults: [
            { index: 0, status: 'success', id: 'custom-record', action: 'UPDATE' },
            { index: 1, status: 'failed', error: 'You do not have access to update this record.' },
          ] },
        });
        expect(mocks.updateRecord).toHaveBeenCalledWith('tenant-a', 'CustomObject', 'custom-record', { name: 'New name' }, 'import-user');
        expect(mocks.updateRecord).toHaveBeenCalledTimes(1);
      });

      describe('POST /api/data/update projects', () => {
        beforeEach(() => {
          vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
            { name: 'PROJECT_UPDATE', module: 'PROJECT', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
          ]);
          mocks.getObjectDefinition.mockResolvedValue({ id: 'project-object', name: 'Project', objectType: 'standard' });
          mocks.getFieldDefinitions.mockResolvedValue(['name', 'totalUnits', 'latitude', 'longitude'].map((name) => ({
            name, isActive: true, isSystemField: false,
          })));
          mocks.findProject.mockResolvedValue({ id: 'project-a', latitude: null, longitude: null });
          mocks.updateProject.mockResolvedValue({ id: 'project-a', latitude: null, longitude: null });
        });

        describe('POST /api/data/update units', () => {
          beforeEach(() => {
            vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
              { name: 'UNIT_UPDATE', module: 'UNIT', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
            ]);
            mocks.getObjectDefinition.mockResolvedValue({ id: 'unit-object', name: 'Unit', objectType: 'standard' });
            mocks.getFieldDefinitions.mockResolvedValue(['Unit_Price__c', 'Status__c'].map((name) => ({
              name, isActive: true, isSystemField: false,
            })));
            mocks.findUnit.mockResolvedValue({
              id: 'unit-a', tenantId: 'tenant-a', projectId: 'project-a', number: '101',
              status: 'AVAILABLE', price: 100, customFields: {}, type: 'Flat',
            });
            mocks.findProject.mockResolvedValue({ id: 'project-a', name: 'Tower' });
            mocks.updateUnit.mockResolvedValue({ id: 'unit-a', price: 150, type: 'Flat', bookings: [] });
          });
          afterEach(() => { vi.restoreAllMocks(); });

          it('updates Salesforce-mapped fields through the normal tenant-scoped Unit update', async () => {
            const response = await updateLeads('id,Unit_Price__c\nunit-a,150', ['id', 'Unit_Price__c'], 'Unit');
            expect(response.status).toBe(200);
            await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
              { index: 0, status: 'success', id: 'unit-a', action: 'UPDATE' },
            ] } });
            expect(mocks.findUnit).toHaveBeenCalledWith({ where: { id: 'unit-a', tenantId: 'tenant-a' } });
            expect(mocks.updateUnit).toHaveBeenCalledWith(expect.objectContaining({
              where: { id: 'unit-a' },
              data: expect.objectContaining({ price: 150, updatedById: 'import-user' }),
            }));
            expect(mocks.createAuditLog).toHaveBeenCalledWith(expect.objectContaining({
              data: expect.objectContaining({ tenantId: 'tenant-a', action: 'UPDATE', objectType: 'Unit', objectId: 'unit-a' }),
            }));
          });

          describe('POST /api/data/update users', () => {
            beforeEach(() => {
              vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
                { name: 'USER_UPDATE', module: 'USER', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
              ]);
              mocks.getObjectDefinition.mockResolvedValue({ id: 'user-object', name: 'User', objectType: 'standard' });
              mocks.getFieldDefinitions.mockResolvedValue([
                { name: 'firstName', isActive: true, isSystemField: false },
                { name: 'isActive', isActive: true, isSystemField: true },
              ]);
              mocks.findUser.mockResolvedValue({ id: 'user-a', tenantId: 'tenant-a', email: 'old@example.com', phone: '+14155550123' });
              mocks.findTenant.mockResolvedValue({ country: 'US' });
              mocks.updateUser.mockResolvedValue({ id: 'user-a', firstName: 'New' });
            });
            afterEach(() => { vi.restoreAllMocks(); });

            it('updates users in scope and rejects users outside the reporting hierarchy', async () => {
              mocks.getRecordScope.mockResolvedValue({ type: 'TEAM', userIds: ['user-a'] });
              const response = await updateLeads('id,firstName\nuser-a,New\nuser-b,Denied', ['id', 'firstName'], 'User');
              await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
                { index: 0, status: 'success', id: 'user-a', action: 'UPDATE' },
                { index: 1, status: 'failed', error: 'User not found.', safeToRetry: true },
              ] } });
              expect(mocks.findUser).toHaveBeenCalledWith({ where: { id: 'user-a', tenantId: 'tenant-a' } });
              expect(mocks.updateUser).toHaveBeenCalledWith(expect.objectContaining({
                where: { id: 'user-a' }, data: expect.objectContaining({ firstName: 'New' }),
              }));
              expect(mocks.updateUser).toHaveBeenCalledTimes(1);
            });

            describe('POST /api/data/update follow-ups', () => {
              beforeEach(() => {
                vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
                  { name: 'FOLLOW_UP_UPDATE', module: 'FOLLOW_UP', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
                ]);
                mocks.getObjectDefinition.mockResolvedValue({ id: 'follow-up-object', name: 'FollowUp', objectType: 'standard' });
                mocks.getFieldDefinitions.mockResolvedValue(['title', 'status', 'awaitedFollowUp', 'dueDate'].map((name) => ({
                  name, isActive: true, isSystemField: false,
                })));
                mocks.findFollowUp.mockResolvedValue({
                  id: 'follow-up-a', tenantId: 'tenant-a', ownerId: 'import-user',
                  leadId: null, enquiryId: null, bookingId: null, status: 'SCHEDULED',
                  isCompleted: false, dueDate: new Date('2030-01-01T00:00:00Z'),
                });
                mocks.updateFollowUp.mockResolvedValue({ id: 'follow-up-a', leadId: null, title: 'Call', isCompleted: true });
              });
              afterEach(() => { vi.restoreAllMocks(); });

              it('updates status and booleans using the normal follow-up workflow', async () => {
                const response = await updateLeads('id,status,awaitedFollowUp\nfollow-up-a,completed,yes', ['id', 'status', 'awaitedFollowUp'], 'FollowUp');
                await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
                  { index: 0, status: 'success', id: 'follow-up-a', action: 'UPDATE' },
                ] } });
                expect(mocks.findFollowUp).toHaveBeenCalledWith({ where: { id: 'follow-up-a', tenantId: 'tenant-a' } });
                expect(mocks.updateFollowUp).toHaveBeenCalledWith(expect.objectContaining({
                  data: expect.objectContaining({ status: 'COMPLETED', awaitedFollowUp: true, isCompleted: true }),
                }));
              });

              describe('POST /api/data/update site visits', () => {
                beforeEach(() => {
                  vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
                    { name: 'SITE_VISIT_UPDATE', module: 'SITE_VISIT', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
                  ]);
                  mocks.getObjectDefinition.mockResolvedValue({ id: 'visit-object', name: 'SiteVisit', objectType: 'standard' });
                  mocks.getFieldDefinitions.mockResolvedValue(['notes', 'status', 'rating'].map((name) => ({
                    name, isActive: true, isSystemField: false,
                  })));
                  mocks.findSiteVisit.mockResolvedValue({
                    id: 'visit-a', tenantId: 'tenant-a', leadId: 'lead-a', status: 'SCHEDULED',
                    projectId: 'project-a', scheduledAt: new Date('2030-01-01T00:00:00Z'),
                  });
                  mocks.updateSiteVisit.mockResolvedValue({
                    id: 'visit-a', leadId: 'lead-a', status: 'SCHEDULED', notes: 'Updated', siteVisitNumber: 'SV-1',
                  });
                  mocks.getSiteVisit.mockResolvedValue({ id: 'visit-a', status: 'SCHEDULED', notes: 'Updated' });
                });
                afterEach(() => { vi.restoreAllMocks(); });

                it('updates visits with normal access checks and lead activity logging', async () => {
                  const response = await updateLeads('id,notes,rating\nvisit-a,Updated,4', ['id', 'notes', 'rating'], 'SiteVisit');
                  await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
                    { index: 0, status: 'success', id: 'visit-a', action: 'UPDATE' },
                  ] } });
                  expect(mocks.findSiteVisit).toHaveBeenCalledWith(expect.objectContaining({ where: { id: 'visit-a', tenantId: 'tenant-a' } }));
                  expect(mocks.updateSiteVisit).toHaveBeenCalledWith(expect.objectContaining({
                    where: { id: 'visit-a' }, data: expect.objectContaining({ notes: 'Updated', rating: 4 }),
                  }));
                  expect(mocks.appendLeadProcessNote).toHaveBeenCalled();
                });

                describe('POST /api/data/update activities', () => {
                  beforeEach(() => {
                    vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
                      { name: 'ACTIVITY_UPDATE', module: 'ACTIVITY', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
                    ]);
                    mocks.getObjectDefinition.mockResolvedValue({ id: 'activity-object', name: 'Activity', objectType: 'standard' });
                    mocks.getFieldDefinitions.mockResolvedValue([]);
                    mocks.findActivity.mockResolvedValue({
                      id: 'activity-a', tenantId: 'tenant-a', userId: 'import-user', leadId: null,
                      type: 'TASK', subject: 'Old subject', status: 'PLANNED', startAt: null, endAt: null,
                    });
                    mocks.updateActivity.mockResolvedValue({
                      id: 'activity-a', type: 'TASK', subject: 'New subject', status: 'PLANNED',
                      startAt: null, endAt: null, user: null, assignedTo: null, lead: null,
                    });
                  });
                  afterEach(() => { vi.restoreAllMocks(); });

                  it('updates activity fields despite empty metadata and writes the normal audit record', async () => {
                    const response = await updateLeads('id,subject,status\nactivity-a,New subject,IN_PROGRESS', ['id', 'subject', 'status'], 'Activity');
                    await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
                      { index: 0, status: 'success', id: 'activity-a', action: 'UPDATE' },
                    ] } });
                    expect(mocks.findActivity).toHaveBeenCalledWith({ where: { id: 'activity-a', tenantId: 'tenant-a' } });
                    expect(mocks.updateActivity).toHaveBeenCalledWith(expect.objectContaining({
                      where: { id: 'activity-a' },
                      data: expect.objectContaining({ subject: 'New subject', status: 'IN_PROGRESS' }),
                    }));
                    expect(mocks.appendLeadProcessNote).not.toHaveBeenCalled();
                  });

                  it('enforces activity record access and calendar constraints', async () => {
                    mocks.canAccessActivity.mockResolvedValueOnce(false);
                    const denied = await updateLeads('id,subject\nactivity-a,Denied', ['id', 'subject'], 'Activity');
                    await expect(denied.json()).resolves.toMatchObject({ data: { rowResults: [
                      { status: 'failed', error: 'You do not have access to this activity', safeToRetry: true },
                    ] } });
                    const invalidCalendar = await updateLeads('id,startAt\nactivity-a,2030-01-01T10:00:00Z', ['id', 'startAt'], 'Activity');
                    await expect(invalidCalendar.json()).resolves.toMatchObject({ data: { rowResults: [
                      { status: 'failed', error: 'Both start and end date/time are required for calendar activities', safeToRetry: true },
                    ] } });
                    expect(mocks.updateActivity).not.toHaveBeenCalled();
                  });

                  it('maps supported Salesforce Task fields to TASK activities only', async () => {
                    vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
                      { name: 'TASK_UPDATE', module: 'TASK', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
                    ]);
                    mocks.getObjectDefinition.mockResolvedValue({ id: 'task-object', name: 'Task', objectType: 'standard' });
                    mocks.getFieldDefinitions.mockResolvedValue(['sf_Subject', 'sf_Status'].map((name) => ({
                      name, isActive: true, isSystemField: false,
                    })));
                    const response = await updateLeads('id,sf_Subject,sf_Status\ntask-a,New task,Completed', ['id', 'sf_Subject', 'sf_Status'], 'Task');
                    await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
                      { index: 0, status: 'success', id: 'activity-a', action: 'UPDATE' },
                    ] } });
                    expect(mocks.findActivity).toHaveBeenCalledWith({
                      where: { id: 'task-a', tenantId: 'tenant-a', type: 'TASK' },
                    });
                    expect(mocks.updateActivity).toHaveBeenCalledWith(expect.objectContaining({
                      where: { id: 'task-a' },
                      data: expect.objectContaining({ subject: 'New task', status: 'COMPLETED' }),
                    }));
                  });

                  it('rejects Salesforce Task fields without persistent backing', async () => {
                    vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
                      { name: 'TASK_UPDATE', module: 'TASK', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
                    ]);
                    mocks.getObjectDefinition.mockResolvedValue({ id: 'task-object', name: 'Task', objectType: 'standard' });
                    const response = await updateLeads('id,sf_IsRecurrence\n task-a,true', ['id', 'sf_IsRecurrence'], 'Task');
                    await expect(response.json()).resolves.toMatchObject({
                      success: false,
                      notProcessed: true,
                      error: 'Fields not supported for Task updates: sf_IsRecurrence',
                    });
                    expect(mocks.findActivity).not.toHaveBeenCalled();
                  });

                  it('updates Enquiries through their configured source, access, and audit workflow', async () => {
                    vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
                      { name: 'ENQUIRY_UPDATE', module: 'ENQUIRY', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
                    ]);
                    mocks.getObjectDefinition.mockResolvedValue({ id: 'enquiry-object', name: 'Enquiry', objectType: 'standard' });
                    mocks.getFieldDefinitions.mockResolvedValue(['description'].map((name) => ({
                      name, isActive: true, isSystemField: false,
                    })));
                    mocks.updateEnquiry.mockResolvedValue({ id: 'enquiry-a', description: 'Imported description' });
                    const response = await updateLeads('id,description\nenquiry-a,Imported description', ['id', 'description'], 'Enquiry');
                    await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
                      { index: 0, status: 'success', id: 'enquiry-a', action: 'UPDATE' },
                    ] } });
                    expect(mocks.updateEnquiry).toHaveBeenCalledWith(expect.objectContaining({
                      where: { id: 'enquiry-a' },
                      data: expect.objectContaining({ description: 'Imported description', updatedById: 'import-user' }),
                    }));
                  });

                  it('updates Call Details through the normal access, audit, and process-note workflow', async () => {
                    vi.spyOn(EffectivePermissionService, 'getEffectivePermissionsCached').mockResolvedValue([
                      { name: 'CALL_DETAIL_UPDATE', module: 'CALL_DETAIL', action: 'UPDATE', source: 'PROFILE', sourceName: 'Admin' },
                    ]);
                    mocks.getObjectDefinition.mockResolvedValue({ id: 'call-object', name: 'CallDetail', objectType: 'standard' });
                    mocks.getFieldDefinitions.mockResolvedValue([{ name: 'notes', isActive: true, isSystemField: false }]);
                    mocks.findCallDetail.mockResolvedValue({
                      id: 'call-a', tenantId: 'tenant-a', leadId: null, startAt: new Date('2026-01-01T10:00:00Z'),
                      endAt: new Date('2026-01-01T10:05:00Z'), callType: 'OUTBOUND', status: 'COMPLETED', notes: 'Old note',
                      ownerId: 'import-user', caseId: null,
                    });
                    mocks.updateCallDetail.mockResolvedValue({
                      id: 'call-a', startAt: new Date('2026-01-01T10:00:00Z'), endAt: new Date('2026-01-01T10:05:00Z'),
                      callType: 'OUTBOUND', status: 'COMPLETED', notes: 'Imported note',
                    });
                    const response = await updateLeads('id,notes\ncall-a,Imported note', ['id', 'notes'], 'CallDetail');
                    await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
                      { index: 0, status: 'success', id: 'call-a', action: 'UPDATE' },
                    ] } });
                    expect(mocks.updateCallDetail).toHaveBeenCalledWith(expect.objectContaining({
                      where: { id: 'call-a' }, data: expect.objectContaining({ notes: 'Imported note', lastModifiedById: 'import-user' }),
                    }));
                  });
                });

                it('blocks inaccessible visits and status changes reserved for completion', async () => {
                  mocks.canAccessSiteVisit.mockResolvedValueOnce(false);
                  const denied = await updateLeads('id,notes\nvisit-a,Updated', ['id', 'notes'], 'SiteVisit');
                  await expect(denied.json()).resolves.toMatchObject({ data: { rowResults: [
                    { status: 'failed', error: 'You do not have access to this site visit', safeToRetry: true },
                  ] } });
                  const completion = await updateLeads('id,status\nvisit-a,COMPLETED', ['id', 'status'], 'SiteVisit');
                  await expect(completion.json()).resolves.toMatchObject({ data: { rowResults: [
                    { status: 'failed', error: 'Use the completion action to complete a site visit.', safeToRetry: true },
                  ] } });
                  expect(mocks.updateSiteVisit).not.toHaveBeenCalled();
                });
              });

              it('enforces record ownership and rejects invalid values before writing', async () => {
                mocks.isAdmin = false;
                mocks.findFollowUp.mockResolvedValue(null);
                const denied = await updateLeads('id,title\nfollow-up-a,New', ['id', 'title'], 'FollowUp');
                await expect(denied.json()).resolves.toMatchObject({ data: { rowResults: [
                  { status: 'failed', error: 'Follow-up not found', safeToRetry: true },
                ] } });
                expect(mocks.findFollowUp).toHaveBeenCalledWith({ where: { id: 'follow-up-a', tenantId: 'tenant-a', ownerId: 'import-user' } });
                const invalid = await updateLeads('id,dueDate\nfollow-up-a,not-a-date', ['id', 'dueDate'], 'FollowUp');
                await expect(invalid.json()).resolves.toMatchObject({ data: { rowResults: [
                  { status: 'failed', error: 'dueDate: Enter a valid date.', safeToRetry: true },
                ] } });
                expect(mocks.updateFollowUp).not.toHaveBeenCalled();
              });
            });

            it('rejects system fields and missing User permission without updating', async () => {
              const system = await updateLeads('id,isActive\nuser-a,false', ['id', 'isActive'], 'User');
              expect(system.status).toBe(400);
              await expect(system.json()).resolves.toMatchObject({ notProcessed: true });
              vi.mocked(EffectivePermissionService.getEffectivePermissionsCached).mockResolvedValueOnce([]);
              const denied = await updateLeads('id,firstName\nuser-a,New', ['id', 'firstName'], 'User');
              expect(denied.status).toBe(403);
              expect(mocks.updateUser).not.toHaveBeenCalled();
            });
          });

          it('enforces booking and permission checks and reports invalid values', async () => {
            mocks.findBooking.mockResolvedValue({ id: 'booking-a' });
            const blocked = await updateLeads('id,Status__c\nunit-a,BOOKED', ['id', 'Status__c'], 'Unit');
            await expect(blocked.json()).resolves.toMatchObject({ data: { rowResults: [
              { status: 'failed', error: 'Unit status is controlled by its active booking', safeToRetry: true },
            ] } });
            const invalid = await updateLeads('id,Unit_Price__c\nunit-a,nope', ['id', 'Unit_Price__c'], 'Unit');
            await expect(invalid.json()).resolves.toMatchObject({ data: { rowResults: [
              { status: 'failed', error: 'Unit_Price__c: Enter a valid number.', safeToRetry: true },
            ] } });
            vi.mocked(EffectivePermissionService.getEffectivePermissionsCached).mockResolvedValueOnce([]);
            const denied = await updateLeads('id,Unit_Price__c\nunit-a,150', ['id', 'Unit_Price__c'], 'Unit');
            expect(denied.status).toBe(403);
            expect(mocks.updateUnit).not.toHaveBeenCalled();
          });
        });

        afterEach(() => { vi.restoreAllMocks(); });

        it('updates tenant-scoped projects and reports row validation errors', async () => {
          mocks.findProject.mockResolvedValueOnce({ id: 'project-a', latitude: null, longitude: null }).mockResolvedValueOnce(null);
          const response = await updateLeads(
            'id,name,totalUnits\nproject-a,New name,42\nmissing,Other,5\nproject-b,Invalid,nope',
            ['id', 'name', 'totalUnits'],
            'Project',
          );
          expect(response.status).toBe(200);
          await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
            { index: 0, status: 'success', id: 'project-a', action: 'UPDATE' },
            { index: 1, status: 'failed', error: 'Project not found.', safeToRetry: true },
            { index: 2, status: 'failed', error: 'totalUnits: Enter a valid number.', safeToRetry: true },
          ] } });
          expect(mocks.findProject).toHaveBeenCalledWith({ where: { id: 'project-a', tenantId: 'tenant-a' } });
          expect(mocks.updateProject).toHaveBeenCalledWith(expect.objectContaining({
            where: { id: 'project-a' },
            data: expect.objectContaining({ name: 'New name', totalUnits: 42 }),
          }));
          expect(mocks.updateProject).toHaveBeenCalledTimes(1);
          expect(mocks.createAuditLog).toHaveBeenCalledWith(expect.objectContaining({
            data: expect.objectContaining({ tenantId: 'tenant-a', action: 'UPDATE', objectType: 'Project', objectId: 'project-a' }),
          }));
        });

        it('rejects unauthorized and unsupported updates without writing', async () => {
          vi.mocked(EffectivePermissionService.getEffectivePermissionsCached).mockResolvedValueOnce([]);
          const unauthorized = await updateLeads('id,name\nproject-a,New name', ['id', 'name'], 'Project');
          expect(unauthorized.status).toBe(403);
          mocks.getFieldDefinitions.mockResolvedValue([{ name: 'isActive', isActive: true, isSystemField: false }]);
          const invalid = await updateLeads('id,isActive\nproject-a,false', ['id', 'isActive'], 'Project');
          expect(invalid.status).toBe(400);
          await expect(invalid.json()).resolves.toMatchObject({ notProcessed: true, error: 'Fields not supported for Project updates: isActive' });
          expect(mocks.updateProject).not.toHaveBeenCalled();
        });

        it('does not retry uncertain write failures or accept unpaired coordinates', async () => {
          mocks.updateProject.mockRejectedValueOnce(new Error('database connection lost'));
          const response = await updateLeads('id,name,latitude\nproject-a,New,\nproject-b,,12', ['id', 'name', 'latitude'], 'Project');
          await expect(response.json()).resolves.toMatchObject({ data: { rowResults: [
            { index: 0, status: 'failed', safeToRetry: false },
            { index: 1, status: 'failed', error: 'Latitude and longitude must be provided together', safeToRetry: true },
          ] } });
          expect(mocks.updateProject).toHaveBeenCalledTimes(1);
        });
      });

      it('rejects denied field and object permissions without writing records', async () => {
        mocks.getObjectDefinition.mockResolvedValue({ id: 'custom-object', name: 'CustomObject', objectType: 'custom' });
        mocks.getFieldDefinitions.mockResolvedValue([{ name: 'name', isActive: true, isSystemField: false, fieldType: 'text' }]);
        mocks.getUserFieldPermissions.mockResolvedValue([{ fieldName: 'name', canEdit: false }]);
        const fieldDenied = await updateLeads('id,name\ncustom-record,New name', ['id', 'name'], 'CustomObject');
        expect(fieldDenied.status).toBe(403);
        await expect(fieldDenied.json()).resolves.toMatchObject({ error: 'You cannot edit fields: name', notProcessed: true });
        mocks.getUserObjectPermissions.mockResolvedValue({ canUpdate: false, modifyAll: false });
        const objectDenied = await updateLeads('id,name\ncustom-record,New name', ['id', 'name'], 'CustomObject');
        expect(objectDenied.status).toBe(403);
        expect(mocks.updateRecord).not.toHaveBeenCalled();
      });
    });

    it('persists custom rows in the authenticated tenant and returns the created count', async () => {
      mocks.getObjectDefinition.mockResolvedValue({ id: 'custom-object' });
      mocks.getFieldDefinitions.mockResolvedValue([
        { name: 'name', required: true, isActive: true, isSystemField: false, fieldType: 'text' },
      ]);
      vi.mocked(bulkImportRecords).mockResolvedValue({
        created: 1,
        errors: [],
        rowResults: [{ index: 0, status: 'success', id: 'custom-record', action: 'CREATE' }],
      });

      const response = await importCustomObject('name\nPersisted row');

      expect(response.status).toBe(201);
      await expect(response.json()).resolves.toMatchObject({
        success: true,
        data: {
          created: 1,
          rowResults: [{ index: 0, status: 'success', id: 'custom-record', action: 'CREATE' }],
        },
      });
      expect(bulkImportRecords).toHaveBeenCalledWith(
        'tenant-a',
        'CustomObject',
        [{ name: 'Persisted row' }],
        'import-user',
      );
    });

    it('does not return a success response when every custom row failed', async () => {
      mocks.getObjectDefinition.mockResolvedValue({ id: 'custom-object' });
      mocks.getFieldDefinitions.mockResolvedValue([
        { name: 'name', required: true, isActive: true, isSystemField: false, fieldType: 'text' },
      ]);
      vi.mocked(bulkImportRecords).mockResolvedValue({
        created: 0,
        errors: [{ index: 0, error: 'Name is required' }],
        rowResults: [{ index: 0, status: 'failed', error: 'Name is required' }],
      });

      const response = await importCustomObject('name\nAttempt');

      expect(response.status).toBe(400);
      await expect(response.json()).resolves.toMatchObject({
        success: false,
        error: 'No records were imported. Name is required',
        data: {
          created: 0,
          errors: [{ index: 0, error: 'Name is required' }],
          rowResults: [{ index: 0, status: 'failed', error: 'Name is required' }],
        },
      });
    });
  });

  describe('GET /api/data/export custom objects', () => {
    it('does not treat the selected tenant query as a record field filter', async () => {
      vi.mocked(listRecords).mockResolvedValue({
        data: [persistedCustomRecord],
        pagination: { page: 1, limit: 1000, total: 1, totalPages: 1 },
      });

      const response = await exportCustomObject();

      expect(response.status).toBe(200);
      await expect(response.text()).resolves.toContain('Persisted row');
      expect(listRecords).toHaveBeenCalledWith('tenant-a', 'CustomObject', expect.objectContaining({
        filters: undefined,
      }));
    });
  });
});

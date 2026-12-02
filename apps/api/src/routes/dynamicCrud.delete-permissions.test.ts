import express from 'express';
import type { NextFunction, Request, Response as ExpressResponse } from 'express';
import type { Server } from 'http';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { dynamicCrudRoutes } from './dynamicCrud';

const state = vi.hoisted(() => ({
  getUserObjectPermissions: vi.fn(),
  getRecord: vi.fn(),
  getRecordByNumber: vi.fn(),
  deleteRecord: vi.fn(),
}));

vi.mock('@dct-crm/db', () => ({ prisma: {} }));

vi.mock('../middleware/auth', () => ({
  authenticate: (req: Request, _res: ExpressResponse, next: NextFunction) => {
    Object.assign(req, { user: { id: 'user-1' }, tenantId: 'tenant-1' });
    next();
  },
}));

vi.mock('../services/dynamicCrud', () => ({
  listRecords: vi.fn(),
  getRecord: state.getRecord,
  getRecordByNumber: state.getRecordByNumber,
  createRecord: vi.fn(),
  updateRecord: vi.fn(),
  deleteRecord: state.deleteRecord,
  bulkCreateRecords: vi.fn(),
}));

vi.mock('../services/metadata', () => ({
  getUserObjectPermissions: state.getUserObjectPermissions,
  getUserFieldPermissions: vi.fn(),
  getObjectDefinition: vi.fn(),
}));

vi.mock('../services/followUpAccess', () => ({
  followUpAccessWhere: vi.fn(),
}));

vi.mock('../services/recordAccess', () => ({
  applyScope: vi.fn(),
  getReportRecordAccessClause: vi.fn(),
}));


const servers: Server[] = [];

async function requestDelete(path: string) {
  const app = express();
  app.use('/api/records', dynamicCrudRoutes);
  const server = app.listen(0);
  servers.push(server);
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Expected a TCP server address');
  return fetch(`http://127.0.0.1:${address.port}${path}`, { method: 'DELETE' });
}

beforeEach(() => {
  vi.clearAllMocks();
  state.getUserObjectPermissions.mockResolvedValue({
    canCreate: false,
    canRead: true,
    canUpdate: true,
    canDelete: false,
    viewAll: false,
    modifyAll: true,
  });
  state.getRecord.mockResolvedValue({ ownerId: 'user-1' });
  state.getRecordByNumber.mockResolvedValue(null);
  state.deleteRecord.mockResolvedValue({ id: 'lead-1' });
});

afterEach(async () => {
  await Promise.all(servers.splice(0).map((server) => new Promise<void>((resolve, reject) => {
    server.close((error) => error ? reject(error) : resolve());
  })));
});

describe('dynamic record deletion permissions', () => {
  it('denies deletion when object Delete is disabled, even with Modify All', async () => {
    const response = await requestDelete('/api/records/Lead/lead-1');
    const body = await response.json() as { error: string };

    expect(response.status).toBe(403);
    expect(body.error).toBe('Insufficient permissions to delete this object');
    expect(state.getRecord).not.toHaveBeenCalled();
    expect(state.deleteRecord).not.toHaveBeenCalled();
  });

  it('allows deletion when the object Delete permission is enabled', async () => {
    state.getUserObjectPermissions.mockResolvedValue({
      canCreate: false,
      canRead: true,
      canUpdate: true,
      canDelete: true,
      viewAll: false,
      modifyAll: false,
    });

    const response = await requestDelete('/api/records/Lead/lead-1');

    expect(response.status).toBe(200);
    expect(state.deleteRecord).toHaveBeenCalledWith('tenant-1', 'Lead', 'lead-1', 'user-1');
  });
});

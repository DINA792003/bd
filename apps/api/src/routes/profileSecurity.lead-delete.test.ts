import express from 'express';
import type { NextFunction, Request, Response } from 'express';
import type { Server } from 'http';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import profileSecurityRoutes from './profileSecurity';

const state = vi.hoisted(() => ({
  findObjects: vi.fn(),
  objectPermissions: vi.fn(),
  deleteObjectPermissions: vi.fn(),
  createObjectPermissions: vi.fn(),
  invalidate: vi.fn(),
}));

vi.mock('@dct-crm/db', () => {
  const prisma = {
    profile: { findFirst: vi.fn().mockResolvedValue({ id: 'profile-1', tenantId: 'tenant-1', isAdmin: false }) },
    objectDefinition: { findMany: state.findObjects, count: vi.fn().mockResolvedValue(1) },
    profileObjectPermission: {
      findMany: state.objectPermissions,
      deleteMany: state.deleteObjectPermissions,
      createMany: state.createObjectPermissions,
    },
    profileFieldPermission: { findMany: vi.fn().mockResolvedValue([]) },
    userProfilePermission: { findMany: vi.fn().mockResolvedValue([]) },
    newPermissionSet: { findMany: vi.fn().mockResolvedValue([]) },
    profilePermissionSetAssignment: { findMany: vi.fn().mockResolvedValue([]) },
    permission: { findMany: vi.fn().mockResolvedValue([{ id: 'delete-1', name: 'LEAD_DELETE' }]) },
    user: { findMany: vi.fn().mockResolvedValue([{ id: 'user-1' }]) },
    $transaction: vi.fn(),
  };
  prisma.$transaction.mockImplementation((callback: (tx: typeof prisma) => Promise<unknown>) => callback(prisma));
  return { prisma };
});

vi.mock('../middleware/auth', () => ({
  authenticate: (req: Request, _res: Response, next: NextFunction) => {
    Object.assign(req, { user: { id: 'admin-1' }, tenantId: 'tenant-1' });
    next();
  },
}));
vi.mock('../middleware/permissions', () => ({
  requirePermission: () => (_req: Request, _res: Response, next: NextFunction) => next(),
}));
vi.mock('../services/effectivePermissions', () => ({
  EffectivePermissionService: { invalidateUserPermissionsCache: state.invalidate },
}));


const servers: Server[] = [];
const leadPermission = {
  objectId: 'lead-1', canCreate: false, canRead: true, canUpdate: true,
  canDelete: true, viewAll: false, modifyAll: false,
};

async function request(method: 'GET' | 'PUT', body?: unknown) {
  const app = express();
  app.use(express.json());
  app.use('/profiles', profileSecurityRoutes);
  const server = app.listen(0);
  servers.push(server);
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Expected a TCP server address');
  return fetch(`http://127.0.0.1:${address.port}/profiles/profile-1/security`, {
    method,
    headers: { 'Content-Type': 'application/json' },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
}

beforeEach(() => {
  vi.clearAllMocks();
  state.findObjects.mockResolvedValue([{ id: 'lead-1', name: 'Lead', isAvailableInNavigation: false }]);
  state.objectPermissions.mockResolvedValue([leadPermission]);
});

afterEach(async () => {
  await Promise.all(servers.splice(0).map((server) => new Promise<void>((resolve, reject) => {
    server.close((error) => error ? reject(error) : resolve());
  })));
});

describe('Lead profile security', () => {
  it('displays the actual Lead object Delete setting even without a duplicate named grant', async () => {
    const response = await request('GET');
    const body = await response.json() as { data: { objectPermissions: typeof leadPermission[] } };

    expect(response.status).toBe(200);
    expect(body.data.objectPermissions[0].canDelete).toBe(true);
  });

  it('invalidates cached permissions when object permissions are updated alone', async () => {
    const response = await request('PUT', { objectPermissions: [{ ...leadPermission, canDelete: false }] });

    expect(response.status).toBe(200);
    expect(state.invalidate).toHaveBeenCalledWith(['user-1']);
  });
});

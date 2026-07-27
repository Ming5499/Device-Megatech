import { api } from './client';

export async function getCheckinLocations(approvalStatus) {
  const { data } = await api.get('/api/checkin-locations', { params: approvalStatus ? { approval_status: approvalStatus } : {} });
  return data.data;
}

export async function createCheckinLocation(payload) {
  const { data } = await api.post('/api/checkin-locations', payload);
  return data.data;
}

export async function reviewCheckinLocation(id, approvalStatus) {
  const { data } = await api.patch(`/api/checkin-locations/${id}`, { approval_status: approvalStatus });
  return data.data;
}

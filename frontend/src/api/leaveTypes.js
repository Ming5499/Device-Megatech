import { api } from './client';

export async function getLeaveTypes() {
  const { data } = await api.get('/api/leave-types');
  return data.data;
}

export async function createLeaveType(payload) {
  const { data } = await api.post('/api/leave-types', payload);
  return data.data;
}

export async function updateLeaveType(id, payload) {
  const { data } = await api.patch(`/api/leave-types/${id}`, payload);
  return data.data;
}

import { api } from './client';

export async function getShifts() {
  const { data } = await api.get('/api/shifts');
  return data.data;
}

export async function createShift(payload) {
  const { data } = await api.post('/api/shifts', payload);
  return data.data;
}

export async function updateShift(id, payload) {
  const { data } = await api.patch(`/api/shifts/${id}`, payload);
  return data.data;
}

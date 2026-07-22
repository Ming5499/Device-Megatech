import { api } from './client';

export async function getDepartments() {
  const { data } = await api.get('/api/departments');
  return data.data;
}

export async function createDepartment(payload) {
  const { data } = await api.post('/api/departments', payload);
  return data.data;
}

export async function updateDepartment(id, payload) {
  const { data } = await api.patch(`/api/departments/${id}`, payload);
  return data.data;
}

import { api } from './client';

export async function getEmployees(params) {
  const { data } = await api.get('/api/employees', { params });
  return { employees: data.data, meta: data.meta };
}

export async function createEmployee(payload) {
  const { data } = await api.post('/api/employees', payload);
  return data.data;
}

export async function updateEmployee(id, payload) {
  const { data } = await api.patch(`/api/employees/${id}`, payload);
  return data.data;
}

export async function deleteEmployee(id) {
  const { data } = await api.delete(`/api/employees/${id}`);
  return data.data;
}

export async function resetEmployeePassword(id) {
  const { data } = await api.post(`/api/employees/${id}/reset-password`);
  return data.data;
}

export async function uploadEmployeePhoto(id, file) {
  const formData = new FormData();
  formData.append('photo', file);
  const { data } = await api.post(`/api/employees/${id}/photo`, formData);
  return data.data;
}

export async function importEmployees(file) {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await api.post('/api/employees/import', formData);
  return data.data;
}

export async function enrollBiometric(id, payload) {
  const { data } = await api.post(`/api/employees/${id}/enroll-biometric`, payload);
  return data.data;
}

export async function removeFromDevice(id, payload) {
  const { data } = await api.post(`/api/employees/${id}/remove-from-device`, payload);
  return data.data;
}

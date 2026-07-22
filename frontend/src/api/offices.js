import { api } from './client';

export async function getOffices() {
  const { data } = await api.get('/api/offices');
  return data.data;
}

export async function createOffice(payload) {
  const { data } = await api.post('/api/offices', payload);
  return data.data;
}

export async function updateOffice(id, payload) {
  const { data } = await api.patch(`/api/offices/${id}`, payload);
  return data.data;
}

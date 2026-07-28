import { api } from './client';

export async function getHolidays() {
  const { data } = await api.get('/api/holidays');
  return data.data;
}

export async function createHoliday(payload) {
  const { data } = await api.post('/api/holidays', payload);
  return data.data;
}

export async function updateHoliday(id, payload) {
  const { data } = await api.patch(`/api/holidays/${id}`, payload);
  return data.data;
}

import { api } from './client';

export async function getSettings() {
  const { data } = await api.get('/api/settings');
  return data.data;
}

export async function updateSettings(payload) {
  const { data } = await api.patch('/api/settings', payload);
  return data.data;
}

export async function uploadCompanyLogo(file) {
  const formData = new FormData();
  formData.append('logo', file);
  const { data } = await api.post('/api/settings/logo', formData);
  return data.data;
}

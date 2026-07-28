import { api } from './client';

export async function getDevices() {
  const { data } = await api.get('/api/devices');
  return data.data;
}

export async function createDevice(payload) {
  const { data } = await api.post('/api/devices', payload);
  return data.data;
}

export async function updateDevice(id, payload) {
  const { data } = await api.patch(`/api/devices/${id}`, payload);
  return data.data;
}

export async function pingDevice(id) {
  const { data } = await api.post(`/api/devices/${id}/ping`);
  return data.data;
}

export async function syncDeviceTime(id) {
  const { data } = await api.post(`/api/devices/${id}/sync-time`);
  return data.data;
}

export async function syncDeviceUsers(id) {
  const { data } = await api.post(`/api/devices/${id}/sync-users`);
  return data.data;
}

export async function getDeviceEvents(id, params) {
  const { data } = await api.get(`/api/devices/${id}/events`, { params });
  return data.data;
}

export async function createKioskToken(deviceId) {
  const { data } = await api.post('/api/auth/kiosk-token', { device_id: deviceId });
  return data.data;
}

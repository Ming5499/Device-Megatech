import { api } from './client';

export async function bootstrapKioskSession(token) {
  const { data } = await api.get('/api/kiosk/session', { params: { t: token } });
  return data.data;
}

export async function getRecentEvents() {
  const { data } = await api.get('/api/kiosk/recent-events');
  return data.data;
}

export async function searchKioskEmployees(q) {
  const { data } = await api.get('/api/kiosk/employees', { params: q ? { q } : {} });
  return data.data;
}

export async function postVisitorLog(payload) {
  const { data } = await api.post('/api/kiosk/visitor-log', payload);
  return data.data;
}

export async function postKioskManualAttendance(payload) {
  const { data } = await api.post('/api/kiosk/manual-attendance', payload);
  return data.data;
}

import { api } from './client';

export async function getCalendar(month, year, filters = {}) {
  const { data } = await api.get('/api/attendance/calendar', { params: { month, year, ...filters } });
  return data.data;
}

export async function getAttendanceDetail(id) {
  const { data } = await api.get(`/api/attendance/${id}`);
  return data.data;
}

export async function patchAttendanceRecord(id, payload) {
  const { data } = await api.patch(`/api/attendance/${id}`, payload);
  return data.data;
}

export async function getDailyAttendance(params) {
  const { data } = await api.get('/api/attendance/daily', { params });
  return { rows: data.data, meta: data.meta };
}

export async function postManualAttendance(payload) {
  const { data } = await api.post('/api/attendance/manual', payload);
  return data.data;
}

export async function postRemoteCheckin(payload) {
  const { data } = await api.post('/api/attendance/remote-checkin', payload);
  return data.data;
}

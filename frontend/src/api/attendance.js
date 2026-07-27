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

export async function postRemoteCheckin({ latitude, longitude, accuracy, photo }) {
  const formData = new FormData();
  formData.append('latitude', latitude);
  formData.append('longitude', longitude);
  if (accuracy != null) formData.append('accuracy', accuracy);
  formData.append('photo', photo);
  const { data } = await api.post('/api/attendance/remote-checkin', formData);
  return data.data;
}

export async function postRegisterLocation(payload) {
  const { data } = await api.post('/api/attendance/register-location', payload);
  return data.data;
}

export async function patchAttendanceReview(id, reviewStatus) {
  const { data } = await api.patch(`/api/attendance/${id}/review`, { review_status: reviewStatus });
  return data.data;
}

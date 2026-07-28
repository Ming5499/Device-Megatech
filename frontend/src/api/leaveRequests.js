import { api } from './client';

export async function getLeaveRequests(params = {}) {
  const { data } = await api.get('/api/leave-requests', { params });
  return data.data;
}

export async function createLeaveRequest(payload) {
  const { data } = await api.post('/api/leave-requests', payload);
  return data.data;
}

export async function reviewLeaveRequest(id, status) {
  const { data } = await api.patch(`/api/leave-requests/${id}/review`, { status });
  return data.data;
}

export async function getLeaveOverview(year) {
  const { data } = await api.get('/api/leave-requests/overview', { params: { year } });
  return data.data;
}

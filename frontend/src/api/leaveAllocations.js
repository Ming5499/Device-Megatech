import { api } from './client';

export async function getLeaveBalance() {
  const { data } = await api.get('/api/leave-allocations');
  return data.data;
}

export async function createLeaveAllocations(payload) {
  const { data } = await api.post('/api/leave-allocations', payload);
  return data.data;
}

export async function exportLeaveBalance() {
  const response = await api.get('/api/leave-allocations/export', { responseType: 'blob' });
  const disposition = response.headers['content-disposition'] || '';
  const match = disposition.match(/filename="?([^"]+)"?/);
  const filename = match ? match[1] : 'phan_bo_ngay_nghi.xlsx';
  const url = URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

import { api } from './client';

export async function getMonthlyReport(params) {
  const { data } = await api.get('/api/reports/monthly', { params });
  return data.data;
}

export async function getOvertimeReport(params) {
  const { data } = await api.get('/api/reports/overtime', { params });
  return data.data;
}

export async function exportMonthlyReport(params) {
  const response = await api.get('/api/reports/monthly/export', { params, responseType: 'blob' });
  const disposition = response.headers['content-disposition'] || '';
  const match = disposition.match(/filename="?([^"]+)"?/);
  const filename = match ? match[1] : 'bao_cao.xlsx';
  const url = URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function getReportTrend(params) {
  const { data } = await api.get('/api/reports/trend', { params });
  return data.data;
}

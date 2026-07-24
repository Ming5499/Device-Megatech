import axios from 'axios';

// The kiosk page (frontend/src/pages/Kiosk.jsx) is a public route with no JWT
// session — it authenticates purely via the fuwa_kiosk_token cookie set by
// GET /api/kiosk/session. It must NOT share `./client`'s `api` instance:
// that instance's response interceptor treats any 401 as an expired JWT,
// tries to refresh it via the (nonexistent, for a kiosk) fuwa_refresh
// cookie, and on failure hard-redirects to /login — which would kick the
// guard's kiosk screen to the staff login page on a routine
// INVALID_KIOSK_TOKEN response, and would also swallow the original error
// so Kiosk.jsx's INVALID_KIOSK_TOKEN check never sees it. Use a bare axios
// instance instead, with the same baseURL resolution as client.js.
const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
const kioskApi = axios.create({ baseURL, withCredentials: true });

export async function bootstrapKioskSession(token) {
  const { data } = await kioskApi.get('/api/kiosk/session', { params: { t: token } });
  return data.data;
}

export async function getRecentEvents() {
  const { data } = await kioskApi.get('/api/kiosk/recent-events');
  return data.data;
}

export async function searchKioskEmployees(q) {
  const { data } = await kioskApi.get('/api/kiosk/employees', { params: q ? { q } : {} });
  return data.data;
}

export async function postVisitorLog(payload) {
  const { data } = await kioskApi.post('/api/kiosk/visitor-log', payload);
  return data.data;
}

export async function postKioskManualAttendance(payload) {
  const { data } = await kioskApi.post('/api/kiosk/manual-attendance', payload);
  return data.data;
}

export async function getCompanyInfo() {
  const { data } = await kioskApi.get('/api/kiosk/company-info');
  return data.data;
}

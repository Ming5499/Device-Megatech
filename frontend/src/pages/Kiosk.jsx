import { useState, useEffect, useCallback } from 'react';
import Button from '../components/forms/Button';
import Input from '../components/forms/Input';
import Modal from '../components/overlays/Modal';
import {
  bootstrapKioskSession, getRecentEvents, searchKioskEmployees, postVisitorLog, postKioskManualAttendance, getCompanyInfo,
} from '../api/kiosk';

function Kiosk() {
  const [ready, setReady] = useState(false);
  const [events, setEvents] = useState([]);
  const [sessionError, setSessionError] = useState('');
  const [visitorOpen, setVisitorOpen] = useState(false);
  const [visitorForm, setVisitorForm] = useState({ visitor_name: '', id_number: '', vehicle_plate: '', purpose: '' });
  const [visitorError, setVisitorError] = useState('');
  const [manualOpen, setManualOpen] = useState(false);
  const [empQuery, setEmpQuery] = useState('');
  const [empResults, setEmpResults] = useState([]);
  const [selectedEmp, setSelectedEmp] = useState(null);
  const [manualError, setManualError] = useState('');
  const [manualResult, setManualResult] = useState(null);
  const [companyInfo, setCompanyInfo] = useState(null);
  const [now, setNow] = useState(new Date());

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const t = params.get('t');
    if (t) {
      bootstrapKioskSession(t).finally(() => {
        window.history.replaceState({}, '', '/kiosk');
        setReady(true);
      });
    } else {
      setReady(true);
    }
  }, []);

  const loadEvents = useCallback(() => {
    getRecentEvents()
      .then((data) => {
        setEvents(data);
        setSessionError('');
      })
      .catch((err) => {
        if (err.response?.data?.error?.code === 'INVALID_KIOSK_TOKEN') {
          setSessionError('Kiosk chưa được thiết lập, liên hệ IT');
        }
      });
  }, []);

  useEffect(() => {
    if (!ready) return;
    loadEvents();
    const interval = setInterval(loadEvents, 5000);
    return () => clearInterval(interval);
  }, [ready, loadEvents]);

  useEffect(() => {
    if (!ready) return;
    getCompanyInfo().then(setCompanyInfo).catch(() => {});
  }, [ready]);

  useEffect(() => {
    const interval = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(interval);
  }, []);

  async function submitVisitor() {
    setVisitorError('');
    try {
      await postVisitorLog(visitorForm);
      closeVisitor();
    } catch (err) {
      setVisitorError(err.response?.data?.error?.message || 'Không đăng ký được khách');
    }
  }

  function closeVisitor() {
    setVisitorOpen(false);
    setVisitorForm({ visitor_name: '', id_number: '', vehicle_plate: '', purpose: '' });
    setVisitorError('');
  }

  function searchEmployees(q) {
    setEmpQuery(q);
    if (!q) {
      setEmpResults([]);
      return;
    }
    searchKioskEmployees(q).then(setEmpResults);
  }

  async function submitManual(action) {
    setManualError('');
    try {
      const result = await postKioskManualAttendance({ employee_id: selectedEmp.id, action });
      setManualResult(result);
    } catch (err) {
      setManualError(err.response?.data?.error?.message || 'Không chấm công được');
    }
  }

  function closeManual() {
    setManualOpen(false);
    setSelectedEmp(null);
    setEmpQuery('');
    setEmpResults([]);
    setManualResult(null);
    setManualError('');
  }

  if (!ready) return null;

  if (sessionError) {
    return (
      <div className="min-h-screen bg-surface-app flex items-center justify-center">
        <div className="text-lg text-danger">{sessionError}</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-surface-app p-8">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          {companyInfo?.logo_url && (
            <img src={companyInfo.logo_url} alt="Logo" className="w-10 h-10 rounded-full object-cover" />
          )}
          <div className="text-2xl font-display font-extrabold text-primary">
            {companyInfo?.name || 'FUWA AMS'}
          </div>
        </div>
        <div className="text-right" data-testid="kiosk-clock">
          <div className="text-lg font-semibold text-ink-600">{now.toLocaleTimeString('vi-VN')}</div>
          <div className="text-xs text-ink-400 capitalize">
            {now.toLocaleDateString('vi-VN', { weekday: 'long', day: '2-digit', month: '2-digit', year: 'numeric' })}
          </div>
        </div>
      </div>

      <div className="flex gap-4 mb-8">
        <Button variant="primary" size="lg" onClick={() => setVisitorOpen(true)}>Đăng ký khách</Button>
        <Button variant="secondary" size="lg" onClick={() => setManualOpen(true)}>NV quên thẻ</Button>
      </div>

      <div className="text-sm font-bold text-ink-400 mb-3">CHECK-IN GẦN ĐÂY</div>
      <div className="flex flex-col gap-2">
        {events.map((e, i) => (
          <div
            key={i}
            className={`border rounded-xl p-4 flex items-center justify-between ${
              e.attention_note ? 'bg-warning-tint border-warning' : 'bg-white border-line'
            }`}
          >
            <div>
              <div className="font-semibold">{e.employee_name}</div>
              <div className="text-xs text-ink-400">{e.department}</div>
              {e.attention_note && <div className="text-xs text-[#8A6D1A] font-semibold mt-1">{e.attention_note}</div>}
            </div>
            <div className="text-sm">{e.status_label}</div>
          </div>
        ))}
      </div>

      <Modal open={visitorOpen} title="Đăng ký khách vãng lai" onClose={closeVisitor} footer={
        <>
          <Button variant="secondary" onClick={closeVisitor}>Huỷ</Button>
          <Button variant="primary" onClick={submitVisitor}>Xác nhận</Button>
        </>
      }>
        <div className="flex flex-col gap-3 min-w-[320px]">
          <Input label="Họ tên khách" value={visitorForm.visitor_name} onChange={(e) => setVisitorForm({ ...visitorForm, visitor_name: e.target.value })} />
          <Input label="CCCD/CMND" value={visitorForm.id_number} onChange={(e) => setVisitorForm({ ...visitorForm, id_number: e.target.value })} />
          <Input label="Biển số xe" value={visitorForm.vehicle_plate} onChange={(e) => setVisitorForm({ ...visitorForm, vehicle_plate: e.target.value })} />
          <Input label="Mục đích" value={visitorForm.purpose} onChange={(e) => setVisitorForm({ ...visitorForm, purpose: e.target.value })} />
          {visitorError && <div className="text-sm text-danger">{visitorError}</div>}
        </div>
      </Modal>

      <Modal open={manualOpen} title="Chấm công hộ (quên thẻ)" onClose={closeManual} footer={
        selectedEmp && !manualResult ? (
          <>
            <Button variant="secondary" onClick={closeManual}>Đóng</Button>
            <Button variant="primary" onClick={() => submitManual('check_in')}>Check-in</Button>
            <Button variant="primary" onClick={() => submitManual('check_out')}>Check-out</Button>
          </>
        ) : (
          <Button variant="secondary" onClick={closeManual}>Đóng</Button>
        )
      }>
        <div className="flex flex-col gap-3 min-w-[320px]">
          {!manualResult && (
            <>
              <input
                type="text"
                placeholder="Tìm nhân viên..."
                value={empQuery}
                onChange={(e) => searchEmployees(e.target.value)}
                className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]"
              />
              {empResults.map((emp) => (
                <div
                  key={emp.id}
                  onClick={() => setSelectedEmp(emp)}
                  className={`p-2.5 rounded-lg cursor-pointer ${selectedEmp?.id === emp.id ? 'bg-primary-tint' : 'bg-surface-sunken'}`}
                >
                  {emp.full_name}
                </div>
              ))}
              {manualError && <div className="text-sm text-danger">{manualError}</div>}
            </>
          )}
          {manualResult && (
            <>
              <div className="text-sm text-success">Đã ghi nhận: {manualResult.status}</div>
              {manualResult.attention_note && (
                <div className="text-sm text-[#8A6D1A] font-semibold bg-warning-tint rounded-lg px-3 py-2">{manualResult.attention_note}</div>
              )}
            </>
          )}
        </div>
      </Modal>
    </div>
  );
}

export default Kiosk;

import { useState, useEffect } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import Select from '../components/forms/Select';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import Badge from '../components/feedback/Badge';
import Modal from '../components/overlays/Modal';
import Toast from '../components/feedback/Toast';
import Table from '../components/data-display/Table';
import DeviceStatusDot from '../components/data-display/DeviceStatusDot';
import { useDevices } from '../hooks/useDevices';
import { useOffices } from '../hooks/useOffices';
import { createDevice, updateDevice, pingDevice, syncDeviceTime, syncDeviceUsers, getDeviceEvents, createKioskToken } from '../api/devices';
import { useAuthStore } from '../store/authStore';
import { formatTime } from '../lib/time';

const EMPTY_DEVICE = { name: '', serial_number: '', office_id: '', ip_address: '', port: 4370, comm_key: 0 };

function DeviceListPanel({ devices, offices, refetch, currentRole, setActionMessage }) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_DEVICE);
  const [editingId, setEditingId] = useState(null);
  const [saveError, setSaveError] = useState('');
  const [kioskResult, setKioskResult] = useState(null);

  async function submit() {
    setSaveError('');
    const payload = {
      ...form,
      office_id: form.office_id || null,
      ip_address: form.ip_address || null,
    };
    try {
      if (editingId) {
        await updateDevice(editingId, payload);
      } else {
        await createDevice(payload);
      }
      setOpen(false);
      setEditingId(null);
      setForm(EMPTY_DEVICE);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được thiết bị');
    }
  }

  function openCreate() {
    setEditingId(null);
    setForm(EMPTY_DEVICE);
    setSaveError('');
    setOpen(true);
  }

  function openEdit(device) {
    setEditingId(device.id);
    setForm({
      name: device.name,
      serial_number: device.serial_number,
      office_id: device.office?.id || '',
      ip_address: device.ip_address || '',
      port: device.port,
      comm_key: device.comm_key,
    });
    setSaveError('');
    setOpen(true);
  }

  async function handlePing(id) {
    try {
      const result = await pingDevice(id);
      setActionMessage(result.reachable ? `Phản hồi sau ${result.latency_ms}ms` : 'Thiết bị không phản hồi');
    } catch {
      setActionMessage('Không kết nối được thiết bị');
    }
  }

  async function handleSyncTime(id) {
    try {
      await syncDeviceTime(id);
      setActionMessage('Đã xếp lệnh đồng bộ giờ vào hàng đợi');
    } catch (err) {
      setActionMessage(err.response?.data?.error?.message || 'Không thực hiện được thao tác');
    }
  }

  async function handleSyncUsers(id) {
    try {
      const result = await syncDeviceUsers(id);
      setActionMessage(result.message);
    } catch (err) {
      setActionMessage(err.response?.data?.error?.message || 'Không thực hiện được thao tác');
    }
  }

  async function handleCreateKioskToken(deviceId) {
    try {
      const result = await createKioskToken(deviceId);
      setKioskResult(result);
    } catch (err) {
      setActionMessage(err.response?.data?.error?.message || 'Không tạo được kiosk token');
    }
  }

  return (
    <div>
      <div className="flex justify-end mb-3.5">
        {currentRole === 'DIRECTOR' && <Button variant="primary" onClick={openCreate}>+ Thêm thiết bị</Button>}
      </div>
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (d) => <span className="font-semibold">{d.name}</span> },
          { key: 'serial_number', label: 'Serial', render: (d) => <span className="font-mono text-[12.5px]">{d.serial_number}</span> },
          { key: 'ip', label: 'IP:Port', render: (d) => <span className="font-mono text-[12.5px]">{d.ip_address ? `${d.ip_address}:${d.port}` : '—'}</span> },
          { key: 'office', label: 'Cơ sở', render: (d) => d.office?.name || '—' },
          { key: 'status', label: 'Trạng thái', render: (d) => <DeviceStatusDot online={d.status === 'online'} /> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (d) => (
              <div className="flex gap-1.5">
                {currentRole === 'DIRECTOR' && (
                  <button type="button" onClick={() => openEdit(d)} className="px-2.5 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Sửa</button>
                )}
                <button type="button" onClick={() => handlePing(d.id)} className="px-2.5 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Ping</button>
                <button type="button" onClick={() => handleSyncTime(d.id)} className="px-2.5 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Sync giờ</button>
                <button type="button" onClick={() => handleSyncUsers(d.id)} className="px-2.5 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Sync NV</button>
                {currentRole === 'DIRECTOR' && (
                  <button type="button" onClick={() => handleCreateKioskToken(d.id)} className="px-2.5 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Tạo Kiosk Token</button>
                )}
              </div>
            ),
          },
        ]}
        rows={devices}
      />
      <Modal
        open={open}
        title={editingId ? 'Sửa thiết bị' : 'Thêm thiết bị'}
        onClose={() => { setOpen(false); setEditingId(null); }}
        footer={
          <>
            <Button variant="secondary" onClick={() => { setOpen(false); setEditingId(null); }}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Lưu</Button>
          </>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <Input label="Tên thiết bị" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Serial number" value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} disabled={!!editingId} />
          <Select label="Cơ sở" value={form.office_id} onChange={(e) => setForm({ ...form, office_id: e.target.value })} options={[{ value: '', label: '—' }, ...offices.map((o) => ({ value: o.id, label: o.name }))]} />
          <Input label="Địa chỉ IP" value={form.ip_address} onChange={(e) => setForm({ ...form, ip_address: e.target.value })} />
          <Input label="Port" type="number" value={form.port} onChange={(e) => setForm({ ...form, port: Number(e.target.value) })} />
          <Input label="Mã số kết nối" type="number" value={form.comm_key} onChange={(e) => setForm({ ...form, comm_key: Number(e.target.value) })} />
        </div>
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
      </Modal>
      <Modal open={!!kioskResult} title="Kiosk Token đã tạo" onClose={() => setKioskResult(null)} footer={
        <Button variant="secondary" onClick={() => setKioskResult(null)}>Đóng</Button>
      }>
        {kioskResult && (
          <div className="flex flex-col gap-2">
            <div className="text-[13px] text-ink-400">Setup URL (mở trên trình duyệt màn hình kiosk):</div>
            <div className="text-[13px] font-mono break-all">{kioskResult.setup_url}</div>
          </div>
        )}
      </Modal>
    </div>
  );
}

function DeviceLogsPanel({ devices }) {
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  function loadEvents(deviceId) {
    setSelectedDeviceId(deviceId);
    if (!deviceId) {
      setEvents([]);
      return;
    }
    setLoading(true);
    setError('');
    getDeviceEvents(deviceId, { page: 1, per_page: 50 })
      .then(setEvents)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được nhật ký'))
      .finally(() => setLoading(false));
  }

  return (
    <div>
      <div className="mb-3.5 max-w-xs">
        <Select
          label="Chọn thiết bị"
          value={selectedDeviceId}
          onChange={(e) => loadEvents(e.target.value)}
          options={[{ value: '', label: '— Chọn thiết bị —' }, ...devices.map((d) => ({ value: d.id, label: d.name }))]}
        />
      </div>
      {loading && <div className="text-sm text-ink-400">Đang tải...</div>}
      {error && <div className="text-sm text-danger">{error}</div>}
      {!loading && selectedDeviceId && (
        <Table
          rowKey="id"
          columns={[
            { key: 'event_time', label: 'Giờ', render: (l) => formatTime(l.event_time) },
            { key: 'device_user_id', label: 'Mã NV', render: (l) => <span className="font-mono text-[12.5px]">{l.device_user_id}</span> },
            { key: 'employee_name', label: 'Nhân viên', render: (l) => l.employee_name || '—' },
            { key: 'event_type', label: 'Sự kiện' },
            { key: 'verify_mode', label: 'Xác thực', render: (l) => l.verify_mode || '—' },
            { key: 'processed', label: 'Xử lý', render: (l) => <Badge tone={l.processed ? 'success' : 'neutral'}>{l.processed ? 'Đã xử lý' : 'Chưa xử lý'}</Badge> },
          ]}
          rows={events}
        />
      )}
    </div>
  );
}

function Devices() {
  const { devices, error, refetch } = useDevices();
  const { offices } = useOffices();
  const currentRole = useAuthStore((s) => s.user?.role);
  const [sub, setSub] = useState('list');
  const [actionMessage, setActionMessage] = useState('');
  const [toastVisible, setToastVisible] = useState(false);
  const offlineCount = devices.filter((d) => d.status !== 'online').length;

  useEffect(() => {
    if (!actionMessage) return undefined;
    setToastVisible(true);
    const timer = setTimeout(() => setToastVisible(false), 3000);
    return () => clearTimeout(timer);
  }, [actionMessage]);

  return (
    <div>
      <div className="flex justify-between items-center mb-5">
        <div className="text-[22px] font-extrabold font-display">Thiết bị</div>
        {offlineCount > 0 && <div className="text-[12.5px] text-danger font-semibold">{offlineCount} thiết bị offline</div>}
      </div>
      <div className="mb-5">
        <PillTabs tabs={[{ id: 'list', label: 'Device List' }, { id: 'logs', label: 'Device Logs' }]} activeId={sub} onSelect={setSub} />
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {sub === 'list' && (
        <DeviceListPanel devices={devices} offices={offices} refetch={refetch} currentRole={currentRole} setActionMessage={setActionMessage} />
      )}
      {sub === 'logs' && <DeviceLogsPanel devices={devices} />}
      <Toast message={actionMessage} visible={toastVisible} />
    </div>
  );
}

export default Devices;

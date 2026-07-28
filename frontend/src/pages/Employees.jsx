import { useState, useEffect } from 'react';
import Input from '../components/forms/Input';
import Select from '../components/forms/Select';
import Checkbox from '../components/forms/Checkbox';
import Button from '../components/forms/Button';
import Badge from '../components/feedback/Badge';
import Modal from '../components/overlays/Modal';
import Table from '../components/data-display/Table';
import { useEmployees } from '../hooks/useEmployees';
import { useDepartments } from '../hooks/useDepartments';
import { useShifts } from '../hooks/useShifts';
import { useOffices } from '../hooks/useOffices';
import { useDevices } from '../hooks/useDevices';
import { createEmployee, updateEmployee, deleteEmployee, resetEmployeePassword, uploadEmployeePhoto, importEmployees, enrollBiometric, removeFromDevice } from '../api/employees';
import { getCalendar } from '../api/attendance';
import { getMonthlyReport } from '../api/reports';
import { STATUS_META } from '../lib/statusMeta';
import { useAuthStore } from '../store/authStore';

const ROLE_TONE = { DIRECTOR: 'info', HR: 'warning', EMPLOYEE: 'neutral', GUARD: 'neutral' };
const EMPTY_CREATE = {
  full_name: '', email: '', password: '', role: 'EMPLOYEE', job_title: '',
  department_id: '', office_id: '', shift_id: '', device_user_id: '', allow_remote: false,
};

function Employees() {
  const [q, setQ] = useState('');
  const [deptFilter, setDeptFilter] = useState('all');
  const [roleFilter, setRoleFilter] = useState('all');
  const currentRole = useAuthStore((s) => s.user?.role);

  const params = {
    q: q || undefined,
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
    role: roleFilter === 'all' ? undefined : roleFilter,
    page: 1,
  };
  const { employees, error, refetch } = useEmployees(params);
  const { departments } = useDepartments();
  const { shifts } = useShifts();
  const { offices } = useOffices();
  const { devices } = useDevices();

  const [open, setOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(EMPTY_CREATE);
  const [saveError, setSaveError] = useState('');
  const [resetMessage, setResetMessage] = useState('');
  const [actionError, setActionError] = useState('');
  const [photoError, setPhotoError] = useState('');
  const [importResult, setImportResult] = useState(null);
  const [importError, setImportError] = useState('');
  const [profileEmp, setProfileEmp] = useState(null);
  const [profileMonth, setProfileMonth] = useState(new Date().getMonth() + 1);
  const [profileYear, setProfileYear] = useState(new Date().getFullYear());
  const [profileCalendar, setProfileCalendar] = useState(null);
  const [profileReport, setProfileReport] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [enrollEmp, setEnrollEmp] = useState(null);
  const [enrollType, setEnrollType] = useState('fingerprint');
  const [enrollDeviceId, setEnrollDeviceId] = useState('');
  const [enrollError, setEnrollError] = useState('');
  const [enrollMessage, setEnrollMessage] = useState('');
  const [removeEmp, setRemoveEmp] = useState(null);
  const [removeDeviceId, setRemoveDeviceId] = useState('');
  const [removeError, setRemoveError] = useState('');
  const [removeMessage, setRemoveMessage] = useState('');

  function openCreate() {
    setEditingId(null);
    setForm(EMPTY_CREATE);
    setSaveError('');
    setOpen(true);
  }

  function openEdit(emp) {
    setEditingId(emp.id);
    setForm({
      full_name: emp.full_name,
      email: emp.email,
      password: '',
      role: emp.role,
      job_title: emp.job_title || '',
      department_id: emp.department?.id || '',
      office_id: emp.office?.id || '',
      shift_id: emp.shift?.id || '',
      device_user_id: emp.device_user_id || '',
      allow_remote: emp.allow_remote,
      photo_url: emp.photo_url || '',
      attention_note: emp.attention_note || '',
    });
    setSaveError('');
    setOpen(true);
  }

  async function submit() {
    setSaveError('');
    try {
      if (editingId) {
        await updateEmployee(editingId, {
          full_name: form.full_name,
          job_title: form.job_title || null,
          department_id: form.department_id || null,
          office_id: form.office_id || null,
          shift_id: form.shift_id || null,
          device_user_id: form.device_user_id || null,
          allow_remote: form.allow_remote,
          attention_note: form.attention_note || null,
        });
      } else {
        await createEmployee({
          full_name: form.full_name,
          email: form.email,
          password: form.password,
          role: form.role,
          job_title: form.job_title || null,
          department_id: form.department_id || null,
          office_id: form.office_id || null,
          shift_id: form.shift_id || null,
          device_user_id: form.device_user_id || null,
          allow_remote: form.allow_remote,
        });
      }
      setOpen(false);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được nhân viên');
    }
  }

  async function handleResetPassword(id) {
    setResetMessage('');
    try {
      const result = await resetEmployeePassword(id);
      setResetMessage(`Mật khẩu tạm thời: ${result.temp_password}`);
    } catch (err) {
      setResetMessage(err.response?.data?.error?.message || 'Không đặt lại được mật khẩu');
    }
  }

  async function handleDelete(id) {
    setActionError('');
    try {
      await deleteEmployee(id);
      refetch();
    } catch (err) {
      setActionError(err.response?.data?.error?.message || 'Không vô hiệu hóa được nhân viên');
    }
  }

  async function handlePhotoUpload(e) {
    const file = e.target.files[0];
    if (!file || !editingId) return;
    setPhotoError('');
    try {
      const result = await uploadEmployeePhoto(editingId, file);
      setForm((f) => ({ ...f, photo_url: result.photo_url }));
      refetch();
    } catch (err) {
      setPhotoError(err.response?.data?.error?.message || 'Không tải lên được ảnh');
    } finally {
      e.target.value = '';
    }
  }

  async function handleImportEmployees(e) {
    const file = e.target.files[0];
    if (!file) return;
    setImportError('');
    setImportResult(null);
    try {
      const result = await importEmployees(file);
      setImportResult(result);
      refetch();
    } catch (err) {
      setImportError(err.response?.data?.error?.message || 'Không import được file');
    } finally {
      e.target.value = '';
    }
  }

  function openProfile(emp) {
    const now = new Date();
    setProfileEmp(emp);
    setProfileMonth(now.getMonth() + 1);
    setProfileYear(now.getFullYear());
  }

  function closeProfile() {
    setProfileEmp(null);
    setProfileCalendar(null);
    setProfileReport(null);
  }

  function openEnroll(emp) {
    setEnrollEmp(emp);
    setEnrollType('fingerprint');
    setEnrollDeviceId('');
    setEnrollError('');
    setEnrollMessage('');
  }

  function closeEnroll() {
    setEnrollEmp(null);
  }

  async function submitEnroll() {
    setEnrollError('');
    try {
      const result = await enrollBiometric(enrollEmp.id, { device_id: enrollDeviceId, biometric_type: enrollType });
      setEnrollMessage(result.message);
    } catch (err) {
      setEnrollError(err.response?.data?.error?.message || 'Không gửi được lệnh đăng ký');
    }
  }

  function openRemove(emp) {
    setRemoveEmp(emp);
    setRemoveDeviceId('');
    setRemoveError('');
    setRemoveMessage('');
  }

  function closeRemove() {
    setRemoveEmp(null);
  }

  async function submitRemove() {
    setRemoveError('');
    try {
      const result = await removeFromDevice(removeEmp.id, { device_id: removeDeviceId });
      setRemoveMessage(result.message);
    } catch (err) {
      setRemoveError(err.response?.data?.error?.message || 'Không xoá được khỏi thiết bị');
    }
  }

  function shiftProfileMonth(delta) {
    let m = profileMonth + delta;
    let y = profileYear;
    if (m < 1) { m = 12; y -= 1; }
    if (m > 12) { m = 1; y += 1; }
    setProfileMonth(m);
    setProfileYear(y);
  }

  useEffect(() => {
    if (!profileEmp) return;
    setProfileLoading(true);
    Promise.all([
      getCalendar(profileMonth, profileYear, { emp_id: profileEmp.id }),
      getMonthlyReport({ month: profileMonth, year: profileYear, emp_id: profileEmp.id }),
    ])
      .then(([calendar, report]) => {
        setProfileCalendar(calendar);
        setProfileReport(report);
      })
      .finally(() => setProfileLoading(false));
  }, [profileEmp, profileMonth, profileYear]);

  return (
    <div>
      <div className="flex justify-between items-center mb-1">
        <div className="text-[22px] font-extrabold font-display">Nhân viên</div>
        <div className="flex items-center gap-3">
          <label className="px-4 py-2 bg-surface-sunken text-ink-600 rounded-lg text-sm font-semibold cursor-pointer">
            Import Excel
            <input type="file" accept=".xlsx" aria-label="Import Excel" onChange={handleImportEmployees} className="hidden" />
          </label>
          <Button variant="primary" onClick={openCreate}>+ Thêm nhân viên</Button>
        </div>
      </div>
      <div className="text-[11.5px] text-ink-400 mb-4">
        Cột file Excel: Họ tên, Email, Vai trò, Chức danh, Phòng ban, Ca làm, Cơ sở, Mã nhân viên (Device ID), Cho phép remote
      </div>

      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC</div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
          <Input label="Tìm kiếm" placeholder="Tên, chức danh..." value={q} onChange={(e) => setQ(e.target.value)} />
          <Select
            label="Phòng ban"
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]}
          />
          <Select
            label="Vai trò"
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            options={[{ value: 'all', label: 'Tất cả' }, { value: 'HR', label: 'HR' }, { value: 'EMPLOYEE', label: 'Employee' }, { value: 'DIRECTOR', label: 'Director' }, { value: 'GUARD', label: 'Guard' }]}
          />
        </div>
      </div>

      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {actionError && <div className="text-sm text-danger mb-2">{actionError}</div>}
      {importError && <div className="text-sm text-danger mb-2">{importError}</div>}
      {resetMessage && <div className="text-sm text-primary mb-2">{resetMessage}</div>}

      <Table
        rowKey="id"
        columns={[
          {
            key: 'photo',
            label: '',
            width: '48px',
            render: (e) => (
              e.photo_url
                ? <img src={e.photo_url} alt="" className="w-8 h-8 rounded-full object-cover" />
                : <div className="w-8 h-8 rounded-full bg-surface-sunken" />
            ),
          },
          {
            key: 'full_name',
            label: 'Họ tên',
            render: (e) => (
              <span className="flex items-center gap-2">
                <span className="font-semibold text-primary cursor-pointer" onClick={() => openProfile(e)}>
                  {e.full_name}
                </span>
                {e.attention_note && !e.attention_note_acknowledged_at && <Badge tone="warning">Chờ thông báo</Badge>}
              </span>
            ),
          },
          { key: 'department', label: 'Phòng ban', render: (e) => e.department?.name || '—' },
          { key: 'shift', label: 'Ca', render: (e) => e.shift?.name || '—' },
          { key: 'job_title', label: 'Chức danh', render: (e) => e.job_title || '—' },
          { key: 'allow_remote', label: 'Remote', render: (e) => (e.allow_remote ? <span className="text-primary font-semibold">Có</span> : <span className="text-ink-400">—</span>) },
          { key: 'role', label: 'Vai trò', render: (e) => <Badge tone={ROLE_TONE[e.role] || 'neutral'}>{e.role}</Badge> },
          {
            key: 'biometric',
            label: 'Sinh trắc học',
            render: (e) => (
              <div className="flex gap-1.5">
                {e.fingerprint_enrolled_at && <Badge tone="success">Vân tay ✓</Badge>}
                {e.face_enrolled_at && <Badge tone="success">Khuôn mặt ✓</Badge>}
              </div>
            ),
          },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (e) => (
              <div className="flex gap-2">
                <button type="button" onClick={() => openEdit(e)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Sửa</button>
                {e.device_user_id && (
                  <button type="button" onClick={() => openEnroll(e)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Đăng ký sinh trắc học</button>
                )}
                {e.device_user_id && (
                  <button type="button" onClick={() => openRemove(e)} className="px-3 py-1.5 bg-danger-tint text-danger rounded-md text-xs font-semibold">Xoá khỏi thiết bị</button>
                )}
                <button type="button" onClick={() => handleResetPassword(e.id)} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Đặt lại MK</button>
                {currentRole === 'DIRECTOR' && (
                  <button type="button" onClick={() => handleDelete(e.id)} className="px-3 py-1.5 bg-danger-tint text-danger rounded-md text-xs font-semibold">Vô hiệu hóa</button>
                )}
              </div>
            ),
          },
        ]}
        rows={employees}
      />

      <Modal
        open={open}
        title={editingId ? 'Sửa nhân viên' : 'Thêm nhân viên'}
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Lưu</Button>
          </>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <Input label="Họ tên" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          {editingId && (
            <div className="sm:col-span-2 flex items-center gap-3">
              {form.photo_url ? (
                <img src={form.photo_url} alt="" className="w-12 h-12 rounded-full object-cover border border-line" />
              ) : (
                <div className="w-12 h-12 rounded-full bg-surface-sunken" />
              )}
              <label className="text-[13px] font-semibold text-primary cursor-pointer">
                Đổi ảnh đại diện
                <input type="file" accept="image/jpeg,image/png" onChange={handlePhotoUpload} className="hidden" />
              </label>
            </div>
          )}
          {editingId && (
            <div className="sm:col-span-2">
              <Input
                label="Ghi chú cần chú ý"
                placeholder="VD: Nhắc gặp HR gấp"
                value={form.attention_note}
                onChange={(e) => setForm({ ...form, attention_note: e.target.value })}
              />
            </div>
          )}
          {!editingId && (
            <>
              <Input label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              <Input label="Mật khẩu" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              <Select
                label="Vai trò"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                options={[
                  { value: 'EMPLOYEE', label: 'Employee' },
                  { value: 'HR', label: 'HR' },
                  { value: 'GUARD', label: 'Guard' },
                  ...(currentRole === 'HR' ? [] : [{ value: 'DIRECTOR', label: 'Director' }]),
                ]}
              />
            </>
          )}
          <Input label="Mã nhân viên (Device ID)" value={form.device_user_id} onChange={(e) => setForm({ ...form, device_user_id: e.target.value })} />
          <Input label="Chức danh" value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} />
          <Select
            label="Phòng ban"
            value={form.department_id}
            onChange={(e) => setForm({ ...form, department_id: e.target.value })}
            options={[{ value: '', label: '—' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]}
          />
          <Select
            label="Ca làm"
            value={form.shift_id}
            onChange={(e) => setForm({ ...form, shift_id: e.target.value })}
            options={[{ value: '', label: '—' }, ...shifts.map((s) => ({ value: s.id, label: s.name }))]}
          />
          <Select
            label="Cơ sở"
            value={form.office_id}
            onChange={(e) => setForm({ ...form, office_id: e.target.value })}
            options={[{ value: '', label: '—' }, ...offices.map((o) => ({ value: o.id, label: o.name }))]}
          />
          <Checkbox label="Cho phép chấm công remote" checked={form.allow_remote} onChange={(e) => setForm({ ...form, allow_remote: e.target.checked })} />
        </div>
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
        {photoError && <div className="text-[13px] text-danger mt-2">{photoError}</div>}
      </Modal>

      <Modal
        open={!!profileEmp}
        title={profileEmp?.full_name || ''}
        onClose={closeProfile}
        footer={<Button variant="secondary" onClick={closeProfile}>Đóng</Button>}
      >
        {profileEmp && (
          <div>
            <div className="flex items-center justify-between mb-4">
              <button type="button" onClick={() => shiftProfileMonth(-1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">‹</button>
              <div className="font-bold text-sm">{String(profileMonth).padStart(2, '0')}/{profileYear}</div>
              <button type="button" onClick={() => shiftProfileMonth(1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">›</button>
            </div>

            {profileLoading && <div className="text-sm text-ink-400 mb-4">Đang tải...</div>}

            {!profileLoading && profileCalendar && (
              profileCalendar.employees.length === 0 ? (
                <div className="text-sm text-ink-400 mb-4">Chưa có dữ liệu chấm công tháng này</div>
              ) : (
                <div className="flex gap-1 flex-wrap mb-4">
                  {Array.from({ length: new Date(profileYear, profileMonth, 0).getDate() }, (_, i) => i + 1).map((d) => {
                    const dateKey = `${profileYear}-${String(profileMonth).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
                    const cell = profileCalendar.employees[0].calendar[dateKey];
                    const meta = cell ? STATUS_META[cell.status] : null;
                    return (
                      <div key={d} className="flex flex-col items-center gap-0.5">
                        <span className="text-[10px] text-ink-400">{d}</span>
                        <span className={`inline-flex w-6 h-5 rounded-[5px] items-center justify-center text-[10.5px] font-bold ${meta ? meta.className : 'bg-surface-sunken text-ink-400'}`}>
                          {meta ? meta.code : ''}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )
            )}

            {!profileLoading && profileReport && (
              profileReport.records.length === 0 ? (
                <div className="text-sm text-ink-400">Chưa có thống kê (nhân viên chưa được gán ca)</div>
              ) : (
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <span className="text-ink-400 text-xs">Đúng giờ</span>
                    <div className="font-bold text-lg">{profileReport.records[0].on_time}</div>
                  </div>
                  <div>
                    <span className="text-ink-400 text-xs">Muộn</span>
                    <div className="font-bold text-lg">{profileReport.records[0].late}</div>
                  </div>
                  <div>
                    <span className="text-ink-400 text-xs">Vắng</span>
                    <div className="font-bold text-lg">{profileReport.records[0].absent}</div>
                  </div>
                  <div>
                    <span className="text-ink-400 text-xs">Chưa hoàn tất</span>
                    <div className="font-bold text-lg">{profileReport.records[0].incomplete}</div>
                  </div>
                  <div>
                    <span className="text-ink-400 text-xs">Tổng ngày công</span>
                    <div className="font-bold text-lg">{profileReport.records[0].total_working_days}</div>
                  </div>
                </div>
              )
            )}
          </div>
        )}
      </Modal>

      <Modal
        open={!!enrollEmp}
        title={enrollEmp ? `Đăng ký sinh trắc học — ${enrollEmp.full_name}` : ''}
        onClose={closeEnroll}
        footer={
          enrollMessage ? (
            <Button variant="secondary" onClick={closeEnroll}>Đóng</Button>
          ) : (
            <>
              <Button variant="secondary" onClick={closeEnroll}>Huỷ</Button>
              <Button variant="primary" onClick={submitEnroll} disabled={!enrollDeviceId}>Gửi lệnh</Button>
            </>
          )
        }
      >
        {enrollMessage ? (
          <div className="text-sm text-success">{enrollMessage}</div>
        ) : (
          <div className="flex flex-col gap-3.5">
            <Select
              label="Loại"
              value={enrollType}
              onChange={(e) => setEnrollType(e.target.value)}
              options={[{ value: 'fingerprint', label: 'Vân tay' }, { value: 'face', label: 'Khuôn mặt' }]}
            />
            <Select
              label="Thiết bị"
              value={enrollDeviceId}
              onChange={(e) => setEnrollDeviceId(e.target.value)}
              options={[{ value: '', label: '— Chọn thiết bị —' }, ...devices.map((d) => ({ value: d.id, label: d.name }))]}
            />
            {enrollError && <div className="text-sm text-danger">{enrollError}</div>}
          </div>
        )}
      </Modal>

      <Modal
        open={!!removeEmp}
        title={removeEmp ? `Xoá khỏi thiết bị — ${removeEmp.full_name}` : ''}
        onClose={closeRemove}
        footer={
          removeMessage ? (
            <Button variant="secondary" onClick={closeRemove}>Đóng</Button>
          ) : (
            <>
              <Button variant="secondary" onClick={closeRemove}>Huỷ</Button>
              <Button variant="primary" onClick={submitRemove} disabled={!removeDeviceId}>Xác nhận xoá</Button>
            </>
          )
        }
      >
        {removeMessage ? (
          <div className="text-sm text-success">{removeMessage}</div>
        ) : (
          <div className="flex flex-col gap-3.5">
            <Select
              label="Thiết bị"
              value={removeDeviceId}
              onChange={(e) => setRemoveDeviceId(e.target.value)}
              options={[{ value: '', label: '— Chọn thiết bị —' }, ...devices.map((d) => ({ value: d.id, label: d.name }))]}
            />
            {removeError && <div className="text-sm text-danger">{removeError}</div>}
          </div>
        )}
      </Modal>

      <Modal
        open={!!importResult}
        title="Kết quả import"
        onClose={() => setImportResult(null)}
        footer={<Button variant="secondary" onClick={() => setImportResult(null)}>Đóng</Button>}
      >
        {importResult && (
          <div>
            <div className="text-[13.5px] mb-3">
              Đã tạo thành công <strong>{importResult.created.length}</strong> nhân viên.
            </div>
            {importResult.errors.length > 0 && (
              <div>
                <div className="text-[13px] font-semibold text-danger mb-2">{importResult.errors.length} dòng lỗi:</div>
                <ul className="text-[13px] text-danger flex flex-col gap-1">
                  {importResult.errors.map((err) => (
                    <li key={err.row}>Dòng {err.row}: {err.message}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}

export default Employees;

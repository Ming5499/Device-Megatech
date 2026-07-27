import { useState } from 'react';
import { MapPin } from 'lucide-react';
import Select from '../components/forms/Select';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import Badge from '../components/feedback/Badge';
import Modal from '../components/overlays/Modal';
import Table from '../components/data-display/Table';
import { useAttendanceDaily } from '../hooks/useAttendanceDaily';
import { useDepartments } from '../hooks/useDepartments';
import { useShifts } from '../hooks/useShifts';
import { useEmployees } from '../hooks/useEmployees';
import { postManualAttendance, getAttendanceDetail, patchAttendanceRecord, patchAttendanceReview } from '../api/attendance';
import AttendanceDetailModal from '../components/AttendanceDetailModal';
import { formatTime, fromLocalDatetimeInput } from '../lib/time';
import { STATUS_META } from '../lib/statusMeta';

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

const EMPTY_MANUAL = { employee_id: '', shift_id: '', date: todayIso(), check_in_time: '', check_out_time: '', note: '' };

function AttendanceDaily() {
  const [date, setDate] = useState(todayIso());
  const [deptFilter, setDeptFilter] = useState('all');
  const [shiftFilter, setShiftFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const params = {
    date,
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
    shift_id: shiftFilter === 'all' ? undefined : shiftFilter,
    status: statusFilter === 'all' ? undefined : statusFilter,
    page: 1,
  };
  const { rows, error, refetch } = useAttendanceDaily(params);
  const { departments } = useDepartments();
  const { shifts } = useShifts();
  const { employees } = useEmployees({ page: 1, per_page: 200 });

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_MANUAL);
  const [saveError, setSaveError] = useState('');

  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailSaveError, setDetailSaveError] = useState('');
  const [reviewError, setReviewError] = useState('');

  function openCreate() {
    setForm(EMPTY_MANUAL);
    setSaveError('');
    setOpen(true);
  }

  async function openDetail(recordId) {
    if (!recordId) return;
    setSelectedId(recordId);
    const d = await getAttendanceDetail(recordId);
    setDetail(d);
    setDetailSaveError('');
    setReviewError('');
  }

  function closeDetail() {
    setSelectedId(null);
    setDetail(null);
  }

  async function handleReview(recordId, reviewStatus) {
    setReviewError('');
    try {
      await patchAttendanceReview(recordId, reviewStatus);
      const d = await getAttendanceDetail(recordId);
      setDetail(d);
      refetch();
    } catch (err) {
      setReviewError(err.response?.data?.error?.message || 'Không cập nhật được trạng thái duyệt');
    }
  }

  async function saveDetail(payload) {
    setDetailSaveError('');
    try {
      await patchAttendanceRecord(selectedId, payload);
      closeDetail();
      refetch();
    } catch (err) {
      setDetailSaveError(err.response?.data?.error?.message || 'Không lưu được thay đổi');
    }
  }

  async function submit() {
    setSaveError('');
    try {
      await postManualAttendance({
        employee_id: form.employee_id,
        shift_id: form.shift_id,
        date: form.date,
        check_in_time: fromLocalDatetimeInput(form.check_in_time),
        check_out_time: fromLocalDatetimeInput(form.check_out_time),
        note: form.note || null,
      });
      setOpen(false);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được bản ghi');
    }
  }

  return (
    <div>
      <div className="flex justify-between items-center mb-5">
        <div className="text-[22px] font-extrabold font-display">Chấm công</div>
        <Button variant="primary" onClick={openCreate}>+ Tạo thủ công</Button>
      </div>

      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Ngày</span>
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <Select label="Phòng ban" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]} />
          <Select label="Ca làm" value={shiftFilter} onChange={(e) => setShiftFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...shifts.map((s) => ({ value: s.id, label: s.name }))]} />
          <Select
            label="Trạng thái"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            options={[
              { value: 'all', label: 'Tất cả' },
              { value: 'on_time', label: 'Đúng giờ' },
              { value: 'late', label: 'Muộn' },
              { value: 'absent', label: 'Vắng' },
              { value: 'incomplete', label: 'Chưa hoàn tất' },
              { value: 'manual', label: 'Chấm tay' },
            ]}
          />
        </div>
      </div>

      {error && <div className="text-sm text-danger mb-2">{error}</div>}

      <Table
        rowKey="_key"
        onRowClick={(r) => openDetail(r.id)}
        columns={[
          { key: 'employee', label: 'Nhân viên', render: (r) => <span className="font-semibold">{r.employee.full_name}</span> },
          { key: 'department', label: 'Phòng ban', render: (r) => r.employee.department || '—' },
          { key: 'shift', label: 'Ca', render: (r) => r.shift?.name || '—' },
          { key: 'check_in_time', label: 'Giờ vào', render: (r) => formatTime(r.check_in_time) || '—' },
          { key: 'check_out_time', label: 'Giờ ra', render: (r) => formatTime(r.check_out_time) || '—' },
          { key: 'status', label: 'Trạng thái', render: (r) => <Badge tone={(STATUS_META[r.status] || STATUS_META.incomplete).tone}>{(STATUS_META[r.status] || STATUS_META.incomplete).label}</Badge> },
          { key: 'type', label: 'Loại', render: (r) => (r.type === 'remote' ? <span className="inline-flex items-center gap-1"><MapPin size={13} /> Remote</span> : r.type ? 'Onsite' : '—') },
          {
            key: 'review_status',
            label: 'Duyệt',
            render: (r) =>
              r.review_status ? (
                <Badge tone={r.review_status === 'approved' ? 'success' : r.review_status === 'rejected' ? 'danger' : 'warning'}>
                  {{ approved: 'Đã duyệt', rejected: 'Từ chối', pending: 'Chờ duyệt' }[r.review_status]}
                </Badge>
              ) : null,
          },
        ]}
        rows={rows.map((r) => ({ ...r, _key: r.id || r.employee.id }))}
      />

      <Modal
        open={open}
        title="Tạo chấm công thủ công"
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Lưu</Button>
          </>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <Select label="Nhân viên" value={form.employee_id} onChange={(e) => setForm({ ...form, employee_id: e.target.value })} options={[{ value: '', label: '—' }, ...employees.map((e) => ({ value: e.id, label: e.full_name }))]} />
          <Select label="Ca làm" value={form.shift_id} onChange={(e) => setForm({ ...form, shift_id: e.target.value })} options={[{ value: '', label: '—' }, ...shifts.map((s) => ({ value: s.id, label: s.name }))]} />
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Ngày</span>
            <input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Giờ vào</span>
            <input type="datetime-local" value={form.check_in_time} onChange={(e) => setForm({ ...form, check_in_time: e.target.value })} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Giờ ra</span>
            <input type="datetime-local" value={form.check_out_time} onChange={(e) => setForm({ ...form, check_out_time: e.target.value })} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <Input label="Ghi chú" value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
        </div>
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
      </Modal>

      <AttendanceDetailModal
        open={!!selectedId && !!detail}
        detail={detail}
        onClose={closeDetail}
        onSave={saveDetail}
        onReview={handleReview}
        saveError={detailSaveError || reviewError}
      />
    </div>
  );
}

export default AttendanceDaily;

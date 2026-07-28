import { useState } from 'react';
import Button from '../../components/forms/Button';
import Select from '../../components/forms/Select';
import Input from '../../components/forms/Input';
import Modal from '../../components/overlays/Modal';
import Table from '../../components/data-display/Table';
import Badge from '../../components/feedback/Badge';
import { useLeaveRequests } from '../../hooks/useLeaveRequests';
import { useLeaveTypes } from '../../hooks/useLeaveTypes';
import { useEmployees } from '../../hooks/useEmployees';
import { createLeaveRequest } from '../../api/leaveRequests';
import { useAuthStore } from '../../store/authStore';

const STATUS_BADGE = {
  pending: { tone: 'warning', label: 'Chờ duyệt' },
  approved: { tone: 'success', label: 'Đã phê duyệt' },
  rejected: { tone: 'danger', label: 'Từ chối' },
};

const EMPTY_FORM = { employee_id: '', leave_type_id: '', date_from: '', date_to: '', half_day: '', reason: '' };

function MyLeaveRequestsPanel() {
  const user = useAuthStore((s) => s.user);
  const isHrOrDirector = user.role === 'HR' || user.role === 'DIRECTOR';
  const { requests, error, refetch } = useLeaveRequests({ emp_id: user.id });
  const { leaveTypes } = useLeaveTypes();
  const { employees } = useEmployees({ page: 1, per_page: 200 }, { enabled: isHrOrDirector });

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saveError, setSaveError] = useState('');

  function openCreate() {
    setForm({ ...EMPTY_FORM, employee_id: user.id });
    setSaveError('');
    setOpen(true);
  }

  const isSingleDay = form.date_from !== '' && form.date_from === form.date_to;

  async function submit() {
    setSaveError('');
    try {
      await createLeaveRequest({
        employee_id: isHrOrDirector ? form.employee_id : undefined,
        leave_type_id: form.leave_type_id,
        date_from: form.date_from,
        date_to: form.date_to,
        half_day: isSingleDay && form.half_day ? form.half_day : null,
        reason: form.reason || null,
      });
      setOpen(false);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không gửi được đơn nghỉ phép');
    }
  }

  return (
    <div>
      <div className="flex justify-end mb-4">
        <Button variant="primary" onClick={openCreate}>+ Tạo đơn nghỉ phép</Button>
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'leave_type', label: 'Loại ngày nghỉ', render: (r) => r.leave_type?.name || '—' },
          { key: 'date_from', label: 'Ngày bắt đầu' },
          { key: 'date_to', label: 'Ngày kết thúc' },
          { key: 'days_count', label: 'Tổng thời gian', render: (r) => `${r.days_count} ngày` },
          { key: 'status', label: 'Trạng thái', render: (r) => <Badge tone={STATUS_BADGE[r.status].tone}>{STATUS_BADGE[r.status].label}</Badge> },
        ]}
        rows={requests}
      />

      <Modal
        open={open}
        title="Tạo đơn nghỉ phép"
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Gửi đơn</Button>
          </>
        }
      >
        <div className="flex flex-col gap-3.5">
          {isHrOrDirector && (
            <Select
              label="Nhân viên"
              value={form.employee_id}
              onChange={(e) => setForm({ ...form, employee_id: e.target.value })}
              options={employees.map((e) => ({ value: e.id, label: e.full_name }))}
            />
          )}
          <Select
            label="Loại ngày nghỉ"
            value={form.leave_type_id}
            onChange={(e) => setForm({ ...form, leave_type_id: e.target.value })}
            options={[{ value: '', label: '—' }, ...leaveTypes.map((t) => ({ value: t.id, label: t.name }))]}
          />
          <div className="grid grid-cols-2 gap-3.5">
            <Input label="Ngày bắt đầu" type="date" value={form.date_from} onChange={(e) => setForm({ ...form, date_from: e.target.value, half_day: '' })} />
            <Input label="Ngày kết thúc" type="date" value={form.date_to} onChange={(e) => setForm({ ...form, date_to: e.target.value, half_day: '' })} />
          </div>
          {isSingleDay && (
            <Select
              label="Buổi"
              value={form.half_day}
              onChange={(e) => setForm({ ...form, half_day: e.target.value })}
              options={[{ value: '', label: 'Cả ngày' }, { value: 'morning', label: 'Sáng' }, { value: 'afternoon', label: 'Chiều' }]}
            />
          )}
          <Input label="Lý do" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
          {saveError && <div className="text-[13px] text-danger">{saveError}</div>}
        </div>
      </Modal>
    </div>
  );
}

export default MyLeaveRequestsPanel;

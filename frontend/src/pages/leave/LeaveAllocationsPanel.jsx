import { useState } from 'react';
import Button from '../../components/forms/Button';
import Select from '../../components/forms/Select';
import Input from '../../components/forms/Input';
import Modal from '../../components/overlays/Modal';
import Table from '../../components/data-display/Table';
import { useLeaveBalance } from '../../hooks/useLeaveBalance';
import { useLeaveTypes } from '../../hooks/useLeaveTypes';
import { useEmployees } from '../../hooks/useEmployees';
import { useDepartments } from '../../hooks/useDepartments';
import { createLeaveAllocations, exportLeaveBalance } from '../../api/leaveAllocations';

const EMPTY_FORM = { scope: 'employee', employee_id: '', department_id: '', leave_type_id: '', days_granted: '', valid_from: '', valid_to: '', note: '' };

function LeaveAllocationsPanel() {
  const { balance, error, refetch } = useLeaveBalance();
  const { leaveTypes } = useLeaveTypes();
  const { employees } = useEmployees({ page: 1, per_page: 200 });
  const { departments } = useDepartments();

  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saveError, setSaveError] = useState('');
  const [exportError, setExportError] = useState('');

  async function submit() {
    setSaveError('');
    try {
      const employeeIds = form.scope === 'department'
        ? employees.filter((e) => e.department?.id === form.department_id).map((e) => e.id)
        : [form.employee_id];
      await createLeaveAllocations({
        employee_ids: employeeIds,
        leave_type_id: form.leave_type_id,
        days_granted: Number(form.days_granted),
        valid_from: form.valid_from,
        valid_to: form.valid_to,
        note: form.note || null,
      });
      setOpen(false);
      setForm(EMPTY_FORM);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không cấp được ngày nghỉ');
    }
  }

  async function handleExport() {
    setExportError('');
    try {
      await exportLeaveBalance();
    } catch (err) {
      setExportError(err.response?.data?.error?.message || 'Không xuất được file Excel');
    }
  }

  return (
    <div>
      <div className="flex justify-end gap-2.5 mb-4">
        <Button variant="secondary" onClick={handleExport}>Xuất Excel</Button>
        <Button variant="primary" onClick={() => setOpen(true)}>+ Cấp ngày nghỉ</Button>
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {exportError && <div className="text-sm text-danger mb-2">{exportError}</div>}
      <Table
        rowKey="_key"
        columns={[
          { key: 'employee', label: 'Nhân viên', render: (r) => r.employee.full_name },
          { key: 'leave_type', label: 'Loại ngày nghỉ', render: (r) => r.leave_type.name },
          { key: 'days_granted', label: 'Đã phân bổ', render: (r) => `${r.days_granted} ngày` },
          { key: 'days_used', label: 'Đã dùng', render: (r) => `${r.days_used} ngày` },
          { key: 'days_remaining', label: 'Còn lại', render: (r) => `${r.days_remaining} ngày` },
        ]}
        rows={balance.map((r, i) => ({ ...r, _key: `${r.employee.id}-${r.leave_type.id}-${i}` }))}
      />

      <Modal
        open={open}
        title="Cấp ngày nghỉ"
        onClose={() => setOpen(false)}
        footer={
          <>
            <Button variant="secondary" onClick={() => setOpen(false)}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Cấp</Button>
          </>
        }
      >
        <div className="flex flex-col gap-3.5">
          <Select
            label="Cấp cho"
            value={form.scope}
            onChange={(e) => setForm({ ...form, scope: e.target.value })}
            options={[{ value: 'employee', label: 'Một nhân viên' }, { value: 'department', label: 'Cả phòng ban' }]}
          />
          {form.scope === 'employee' ? (
            <Select
              label="Nhân viên"
              value={form.employee_id}
              onChange={(e) => setForm({ ...form, employee_id: e.target.value })}
              options={[{ value: '', label: '—' }, ...employees.map((e) => ({ value: e.id, label: e.full_name }))]}
            />
          ) : (
            <Select
              label="Phòng ban"
              value={form.department_id}
              onChange={(e) => setForm({ ...form, department_id: e.target.value })}
              options={[{ value: '', label: '—' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]}
            />
          )}
          <Select
            label="Loại ngày nghỉ"
            value={form.leave_type_id}
            onChange={(e) => setForm({ ...form, leave_type_id: e.target.value })}
            options={[{ value: '', label: '—' }, ...leaveTypes.map((t) => ({ value: t.id, label: t.name }))]}
          />
          <Input label="Số ngày cấp" type="number" value={form.days_granted} onChange={(e) => setForm({ ...form, days_granted: e.target.value })} />
          <div className="grid grid-cols-2 gap-3.5">
            <Input label="Hiệu lực từ" type="date" value={form.valid_from} onChange={(e) => setForm({ ...form, valid_from: e.target.value })} />
            <Input label="Hiệu lực đến" type="date" value={form.valid_to} onChange={(e) => setForm({ ...form, valid_to: e.target.value })} />
          </div>
          <Input label="Ghi chú" value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
          {saveError && <div className="text-[13px] text-danger">{saveError}</div>}
        </div>
      </Modal>
    </div>
  );
}

export default LeaveAllocationsPanel;

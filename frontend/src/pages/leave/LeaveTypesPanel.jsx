import { useState } from 'react';
import Input from '../../components/forms/Input';
import Checkbox from '../../components/forms/Checkbox';
import Button from '../../components/forms/Button';
import Table from '../../components/data-display/Table';
import { useLeaveTypes } from '../../hooks/useLeaveTypes';
import { createLeaveType, updateLeaveType } from '../../api/leaveTypes';

const EMPTY_FORM = { name: '', color: '#2E6FF2', requires_allocation: true };

function LeaveTypesPanel() {
  const { leaveTypes, error, refetch } = useLeaveTypes();
  const [form, setForm] = useState(EMPTY_FORM);
  const [saveError, setSaveError] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState(EMPTY_FORM);

  async function submit() {
    setSaveError('');
    try {
      await createLeaveType(form);
      setForm(EMPTY_FORM);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không tạo được loại ngày nghỉ');
    }
  }

  async function remove(id) {
    await updateLeaveType(id, { is_active: false });
    refetch();
  }

  function startEdit(t) {
    setEditingId(t.id);
    setEditForm({ name: t.name, color: t.color, requires_allocation: t.requires_allocation });
  }

  async function saveEdit(id) {
    await updateLeaveType(id, editForm);
    setEditingId(null);
    refetch();
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">Tạo loại ngày nghỉ mới</div>
        <div className="flex items-end gap-3.5 flex-wrap mb-3.5">
          <Input label="Tên loại ngày nghỉ" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Màu" type="color" value={form.color} onChange={(e) => setForm({ ...form, color: e.target.value })} />
          <Checkbox
            label="Yêu cầu phân bổ trước"
            checked={form.requires_allocation}
            onChange={(e) => setForm({ ...form, requires_allocation: e.target.checked })}
          />
        </div>
        <div className="flex justify-end">
          <Button variant="primary" onClick={submit}>Tạo mới</Button>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      <Table
        rowKey="id"
        columns={[
          {
            key: 'name',
            label: 'Tên',
            render: (t) =>
              editingId === t.id ? (
                <Input value={editForm.name} onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
              ) : (
                <span className="font-semibold">{t.name}</span>
              ),
          },
          {
            key: 'requires_allocation',
            label: 'Yêu cầu phân bổ',
            render: (t) =>
              editingId === t.id ? (
                <Checkbox
                  label="Yêu cầu phân bổ trước"
                  checked={editForm.requires_allocation}
                  onChange={(e) => setEditForm({ ...editForm, requires_allocation: e.target.checked })}
                />
              ) : t.requires_allocation ? (
                'Có'
              ) : (
                'Không'
              ),
          },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (t) =>
              editingId === t.id ? (
                <div className="flex gap-2">
                  <button type="button" onClick={() => saveEdit(t.id)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">
                    Lưu
                  </button>
                  <button type="button" onClick={() => setEditingId(null)} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">
                    Huỷ
                  </button>
                </div>
              ) : (
                <div className="flex gap-2">
                  <button type="button" onClick={() => startEdit(t)} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">
                    Sửa
                  </button>
                  <button type="button" onClick={() => remove(t.id)} className="px-3 py-1.5 bg-danger-tint text-danger rounded-md text-xs font-semibold">
                    Xoá
                  </button>
                </div>
              ),
          },
        ]}
        rows={leaveTypes}
      />
    </div>
  );
}

export default LeaveTypesPanel;

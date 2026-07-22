import { useState } from 'react';
import Input from '../../components/forms/Input';
import Button from '../../components/forms/Button';
import Badge from '../../components/feedback/Badge';
import Table from '../../components/data-display/Table';
import { useDepartments } from '../../hooks/useDepartments';
import { createDepartment, updateDepartment } from '../../api/departments';

const EMPTY_DEPT = { name: '' };

function DepartmentsPanel() {
  const { departments, error, refetch } = useDepartments();
  const [form, setForm] = useState(EMPTY_DEPT);
  const [editingId, setEditingId] = useState(null);
  const [saveError, setSaveError] = useState('');
  const [actionError, setActionError] = useState('');

  async function toggleActive(dept) {
    setActionError('');
    try {
      await updateDepartment(dept.id, { is_active: !dept.is_active });
      refetch();
    } catch (err) {
      setActionError(err.response?.data?.error?.message || 'Không cập nhật được trạng thái');
    }
  }

  async function submit() {
    setSaveError('');
    try {
      if (editingId) {
        await updateDepartment(editingId, form);
      } else {
        await createDepartment(form);
      }
      setForm(EMPTY_DEPT);
      setEditingId(null);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được phòng ban');
    }
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">{editingId ? 'Sửa phòng ban' : 'Thêm phòng ban'}</div>
        <div className="mb-3.5">
          <Input label="Tên phòng ban" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </div>
        <div className="flex justify-end gap-2.5">
          {editingId && <Button variant="secondary" onClick={() => { setEditingId(null); setForm(EMPTY_DEPT); }}>Huỷ</Button>}
          <Button variant="primary" onClick={submit}>{editingId ? 'Lưu' : 'Thêm phòng ban'}</Button>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {actionError && <div className="text-sm text-danger mb-2">{actionError}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (d) => <span className="font-semibold">{d.name}</span> },
          { key: 'employee_count', label: 'Số NV' },
          { key: 'status', label: 'Trạng thái', render: (d) => <Badge tone={d.is_active ? 'success' : 'neutral'}>{d.is_active ? 'Hoạt động' : 'Ngừng'}</Badge> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (d) => (
              <div className="flex gap-2">
                <button type="button" onClick={() => { setEditingId(d.id); setForm({ name: d.name }); }} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Sửa</button>
                <button
                  type="button"
                  onClick={() => toggleActive(d)}
                  className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold"
                >
                  {d.is_active ? 'Ngừng' : 'Kích hoạt'}
                </button>
              </div>
            ),
          },
        ]}
        rows={departments}
      />
    </div>
  );
}

export default DepartmentsPanel;

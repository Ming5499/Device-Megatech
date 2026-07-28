import { useState } from 'react';
import Input from '../../components/forms/Input';
import Button from '../../components/forms/Button';
import Table from '../../components/data-display/Table';
import { useHolidays } from '../../hooks/useHolidays';
import { createHoliday, updateHoliday } from '../../api/holidays';

const EMPTY_FORM = { name: '', date_from: '', date_to: '' };

function HolidaysPanel() {
  const { holidays, error, refetch } = useHolidays();
  const [form, setForm] = useState(EMPTY_FORM);
  const [saveError, setSaveError] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState(EMPTY_FORM);

  async function submit() {
    setSaveError('');
    try {
      await createHoliday(form);
      setForm(EMPTY_FORM);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không tạo được ngày lễ');
    }
  }

  async function remove(id) {
    await updateHoliday(id, { is_active: false });
    refetch();
  }

  function startEdit(h) {
    setEditingId(h.id);
    setEditForm({ name: h.name, date_from: h.date_from, date_to: h.date_to });
  }

  async function saveEdit(id) {
    await updateHoliday(id, editForm);
    setEditingId(null);
    refetch();
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">Thêm ngày lễ mới</div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5 mb-3.5">
          <Input label="Tên ngày lễ" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Ngày bắt đầu" type="date" value={form.date_from} onChange={(e) => setForm({ ...form, date_from: e.target.value })} />
          <Input label="Ngày kết thúc" type="date" value={form.date_to} onChange={(e) => setForm({ ...form, date_to: e.target.value })} />
        </div>
        <div className="flex justify-end">
          <Button variant="primary" onClick={submit}>Thêm</Button>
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
            render: (h) =>
              editingId === h.id ? (
                <Input value={editForm.name} onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
              ) : (
                <span className="font-semibold">{h.name}</span>
              ),
          },
          {
            key: 'date_from',
            label: 'Bắt đầu',
            render: (h) =>
              editingId === h.id ? (
                <Input type="date" value={editForm.date_from} onChange={(e) => setEditForm({ ...editForm, date_from: e.target.value })} />
              ) : (
                h.date_from
              ),
          },
          {
            key: 'date_to',
            label: 'Kết thúc',
            render: (h) =>
              editingId === h.id ? (
                <Input type="date" value={editForm.date_to} onChange={(e) => setEditForm({ ...editForm, date_to: e.target.value })} />
              ) : (
                h.date_to
              ),
          },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (h) =>
              editingId === h.id ? (
                <div className="flex gap-2">
                  <button type="button" onClick={() => saveEdit(h.id)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">
                    Lưu
                  </button>
                  <button type="button" onClick={() => setEditingId(null)} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">
                    Huỷ
                  </button>
                </div>
              ) : (
                <div className="flex gap-2">
                  <button type="button" onClick={() => startEdit(h)} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">
                    Sửa
                  </button>
                  <button type="button" onClick={() => remove(h.id)} className="px-3 py-1.5 bg-danger-tint text-danger rounded-md text-xs font-semibold">
                    Xoá
                  </button>
                </div>
              ),
          },
        ]}
        rows={holidays}
      />
    </div>
  );
}

export default HolidaysPanel;

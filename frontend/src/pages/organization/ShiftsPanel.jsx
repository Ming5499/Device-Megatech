import { useState } from 'react';
import Input from '../../components/forms/Input';
import Checkbox from '../../components/forms/Checkbox';
import DayChip from '../../components/forms/DayChip';
import Button from '../../components/forms/Button';
import Badge from '../../components/feedback/Badge';
import Table from '../../components/data-display/Table';
import { useShifts } from '../../hooks/useShifts';
import { createShift, updateShift } from '../../api/shifts';

const WEEKDAY_LABELS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
const EMPTY_SHIFT = { name: '', start_time: '', end_time: '', tolerance_minutes: 10, working_days: [1, 2, 3, 4, 5], is_default: false };

function ShiftsPanel() {
  const { shifts, error, refetch } = useShifts();
  const [form, setForm] = useState(EMPTY_SHIFT);
  const [editingId, setEditingId] = useState(null);
  const [saveError, setSaveError] = useState('');
  const [actionError, setActionError] = useState('');

  function toggleDay(day) {
    setForm((f) => ({
      ...f,
      working_days: f.working_days.includes(day) ? f.working_days.filter((d) => d !== day) : [...f.working_days, day].sort(),
    }));
  }

  async function submit() {
    setSaveError('');
    try {
      if (editingId) {
        await updateShift(editingId, form);
      } else {
        await createShift(form);
      }
      setForm(EMPTY_SHIFT);
      setEditingId(null);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được ca làm');
    }
  }

  function startEdit(shift) {
    setEditingId(shift.id);
    setForm({
      name: shift.name,
      start_time: shift.start_time,
      end_time: shift.end_time,
      tolerance_minutes: shift.tolerance_minutes,
      working_days: shift.working_days,
      is_default: shift.is_default,
    });
  }

  async function toggleActive(shift) {
    setActionError('');
    try {
      await updateShift(shift.id, { is_active: !shift.is_active });
      refetch();
    } catch (err) {
      setActionError(err.response?.data?.error?.message || 'Không cập nhật được trạng thái');
    }
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">{editingId ? 'Sửa ca làm' : 'Thêm ca làm'}</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-3.5">
          <Input label="Tên ca" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Giờ vào (HH:MM)" value={form.start_time} onChange={(e) => setForm({ ...form, start_time: e.target.value })} placeholder="08:30" />
          <Input label="Giờ ra (HH:MM)" value={form.end_time} onChange={(e) => setForm({ ...form, end_time: e.target.value })} placeholder="17:30" />
          <Input
            label="Cho phép trễ (phút)"
            type="number"
            value={form.tolerance_minutes}
            onChange={(e) => setForm({ ...form, tolerance_minutes: Number(e.target.value) })}
          />
        </div>
        <div className="mb-3.5">
          <div className="text-[12.5px] text-ink-400 mb-2 font-semibold">Ngày làm việc</div>
          <div className="flex gap-2">
            {WEEKDAY_LABELS.map((label, i) => (
              <DayChip key={label} label={label} active={form.working_days.includes(i + 1)} onClick={() => toggleDay(i + 1)} />
            ))}
          </div>
        </div>
        <div className="flex items-center justify-between">
          <Checkbox label="Ca mặc định" checked={form.is_default} onChange={(e) => setForm({ ...form, is_default: e.target.checked })} />
          <div className="flex gap-2.5">
            {editingId && (
              <Button variant="secondary" onClick={() => { setEditingId(null); setForm(EMPTY_SHIFT); }}>Huỷ</Button>
            )}
            <Button variant="primary" onClick={submit}>{editingId ? 'Lưu' : 'Thêm ca làm'}</Button>
          </div>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {actionError && <div className="text-sm text-danger mb-2">{actionError}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (s) => <span className="font-semibold">{s.name}</span> },
          { key: 'range', label: 'Giờ', render: (s) => `${s.start_time} - ${s.end_time}` },
          { key: 'tolerance_minutes', label: 'Trễ', render: (s) => `${s.tolerance_minutes}p` },
          { key: 'is_default', label: 'Mặc định', render: (s) => (s.is_default ? 'Có' : '—') },
          { key: 'status', label: 'Trạng thái', render: (s) => <Badge tone={s.is_active ? 'success' : 'neutral'}>{s.is_active ? 'Hoạt động' : 'Ngừng'}</Badge> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (s) => (
              <div className="flex gap-2">
                <button type="button" onClick={() => startEdit(s)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Sửa</button>
                <button
                  type="button"
                  onClick={() => toggleActive(s)}
                  className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold"
                >
                  {s.is_active ? 'Ngừng' : 'Kích hoạt'}
                </button>
              </div>
            ),
          },
        ]}
        rows={shifts}
      />
    </div>
  );
}

export default ShiftsPanel;

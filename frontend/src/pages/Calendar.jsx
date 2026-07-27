import { useState } from 'react';
import Select from '../components/forms/Select';
import { useAttendanceCalendar } from '../hooks/useAttendanceCalendar';
import { useDepartments } from '../hooks/useDepartments';
import { useShifts } from '../hooks/useShifts';
import { useEmployees } from '../hooks/useEmployees';
import { getAttendanceDetail, patchAttendanceRecord, patchAttendanceReview } from '../api/attendance';
import AttendanceDetailModal from '../components/AttendanceDetailModal';
import { STATUS_META } from '../lib/statusMeta';

function daysInMonth(month, year) {
  return new Date(year, month, 0).getDate();
}

function Calendar() {
  const today = new Date();
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [year, setYear] = useState(today.getFullYear());
  const [deptFilter, setDeptFilter] = useState('all');
  const [shiftFilter, setShiftFilter] = useState('all');
  const [empFilter, setEmpFilter] = useState('all');
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [saveError, setSaveError] = useState('');

  const filters = {
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
    shift_id: shiftFilter === 'all' ? undefined : shiftFilter,
    emp_id: empFilter === 'all' ? undefined : empFilter,
  };
  const { data, loading, error, refetch } = useAttendanceCalendar(month, year, filters);
  const { departments } = useDepartments();
  const { shifts } = useShifts();
  const { employees } = useEmployees({ page: 1, per_page: 200 });

  const totalDays = data ? daysInMonth(month, year) : 0;
  const dayHeaders = Array.from({ length: totalDays }, (_, i) => i + 1);

  function shiftMonth(delta) {
    let m = month + delta;
    let y = year;
    if (m < 1) { m = 12; y -= 1; }
    if (m > 12) { m = 1; y += 1; }
    setMonth(m);
    setYear(y);
  }

  async function openCell(recordId) {
    if (!recordId) return;
    setSelectedId(recordId);
    const d = await getAttendanceDetail(recordId);
    setDetail(d);
    setSaveError('');
  }

  function closeModal() {
    setSelectedId(null);
    setDetail(null);
  }

  async function handleSave(payload) {
    setSaveError('');
    try {
      await patchAttendanceRecord(selectedId, payload);
      closeModal();
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được thay đổi');
    }
  }

  async function handleReview(recordId, reviewStatus) {
    await patchAttendanceReview(recordId, reviewStatus);
    const d = await getAttendanceDetail(recordId);
    setDetail(d);
    refetch();
  }

  if (loading || !data) return <div className="text-sm text-ink-400">Đang tải...</div>;
  if (error) return <div className="text-sm text-danger">{error}</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="text-[22px] font-extrabold font-display">Lịch chấm công</div>
        <div className="flex items-center gap-2.5">
          <button type="button" onClick={() => shiftMonth(-1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">‹</button>
          <div className="font-bold text-sm w-[70px] text-center">{month.toString().padStart(2, '0')}/{year}</div>
          <button type="button" onClick={() => shiftMonth(1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">›</button>
        </div>
      </div>

      <div className="bg-white border border-line rounded-xl p-5 mb-3.5">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC</div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
          <Select label="Phòng ban" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]} />
          <Select label="Ca làm" value={shiftFilter} onChange={(e) => setShiftFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...shifts.map((s) => ({ value: s.id, label: s.name }))]} />
          <Select label="Nhân viên" value={empFilter} onChange={(e) => setEmpFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...employees.map((e) => ({ value: e.id, label: e.full_name }))]} />
        </div>
      </div>

      <div className="flex items-center gap-4 mb-3 flex-wrap">
        {Object.values(STATUS_META).map((m) => (
          <div key={m.code} className="flex items-center gap-1.5 text-xs text-ink-600">
            <span className={`w-5 h-[18px] rounded-[5px] flex items-center justify-center font-bold text-[11px] ${m.className}`}>{m.code}</span>
            <span>{m.label}</span>
          </div>
        ))}
      </div>

      <div className="bg-white border border-line rounded-xl overflow-auto">
        <div className="min-w-max">
          <div className="grid sticky top-0 bg-white z-10 border-b border-surface-sunken" style={{ gridTemplateColumns: `190px repeat(${totalDays}, 32px)` }}>
            <div className="px-3.5 py-2.5 text-xs font-bold text-ink-400">Nhân viên</div>
            {dayHeaders.map((d) => (
              <div key={d} className="py-2.5 text-[11.5px] font-semibold text-ink-400 text-center">{d}</div>
            ))}
          </div>
          {data.employees.map((emp) => (
            <div key={emp.id} className="grid border-b border-surface-sunken items-center" style={{ gridTemplateColumns: `190px repeat(${totalDays}, 32px)` }}>
              <div className="px-3.5 py-2.5">
                <div className="font-semibold text-[13px]">{emp.full_name}</div>
                <div className="text-[11.5px] text-ink-400">{emp.department || '—'} · {emp.shift || '—'}</div>
              </div>
              {dayHeaders.map((d) => {
                const dateKey = `${year}-${String(month).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
                const cell = emp.calendar[dateKey];
                const meta = cell ? STATUS_META[cell.status] : null;
                return (
                  <div key={d} onClick={() => cell?.id && openCell(cell.id)} className={`text-center py-1.5 ${cell?.id ? 'cursor-pointer' : ''}`}>
                    {meta && (
                      <span className={`inline-flex w-6 h-5 rounded-[5px] items-center justify-center text-[10.5px] font-bold ${meta.className}`}>{meta.code}</span>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      </div>

      <AttendanceDetailModal
        open={!!selectedId && !!detail}
        detail={detail}
        onClose={closeModal}
        onSave={handleSave}
        onReview={handleReview}
        saveError={saveError}
      />
    </div>
  );
}

export default Calendar;

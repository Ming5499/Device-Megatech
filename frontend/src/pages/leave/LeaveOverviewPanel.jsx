import { useState, useMemo } from 'react';
import { useLeaveOverview } from '../../hooks/useLeaveOverview';

const STATUS_COLOR = {
  approved: 'bg-info-tint text-info',
  pending: 'bg-warning-tint text-[#8A6D1A]',
  rejected: 'bg-danger-tint text-danger',
};

const MONTH_NAMES = [
  'Tháng 1', 'Tháng 2', 'Tháng 3', 'Tháng 4', 'Tháng 5', 'Tháng 6',
  'Tháng 7', 'Tháng 8', 'Tháng 9', 'Tháng 10', 'Tháng 11', 'Tháng 12',
];

function daysInMonth(year, month) {
  return new Date(year, month + 1, 0).getDate();
}

function LeaveOverviewPanel() {
  const [year, setYear] = useState(new Date().getFullYear());
  const { days, error } = useLeaveOverview(year);

  const byDate = useMemo(() => {
    const map = {};
    for (const d of days) map[d.date] = d.status;
    return map;
  }, [days]);

  return (
    <div>
      <div className="flex items-center gap-3 mb-4">
        <button type="button" onClick={() => setYear(year - 1)} className="w-[30px] h-[30px] rounded-lg border border-line bg-white">‹</button>
        <div className="font-bold text-lg">Năm {year}</div>
        <button type="button" onClick={() => setYear(year + 1)} className="w-[30px] h-[30px] rounded-lg border border-line bg-white">›</button>
        <div className="flex items-center gap-4 ml-4 text-[12.5px]">
          <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-info-tint" /> Đã phê duyệt</span>
          <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-warning-tint" /> Cần phê duyệt</span>
          <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded-full bg-danger-tint" /> Bị từ chối</span>
        </div>
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {MONTH_NAMES.map((name, month) => (
          <div key={month} className="bg-white border border-line rounded-xl p-4">
            <div className="font-bold text-sm mb-2.5">{name} năm {year}</div>
            <div className="grid grid-cols-7 gap-1 text-[11px] text-center">
              {Array.from({ length: daysInMonth(year, month) }, (_, i) => {
                const day = i + 1;
                const iso = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
                const status = byDate[iso];
                return (
                  <div key={day} className={`rounded py-1 ${status ? STATUS_COLOR[status] : 'text-ink-600'}`}>
                    {day}
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default LeaveOverviewPanel;

import KpiCard from '../components/data-display/KpiCard';
import Badge from '../components/feedback/Badge';
import { useDashboardSummary } from '../hooks/useDashboardSummary';

const STATUS_BADGE = {
  on_time: { tone: 'success', label: 'Đúng giờ' },
  late: { tone: 'warning', label: 'Muộn' },
  incomplete: { tone: 'neutral', label: 'Chưa hoàn tất' },
  absent: { tone: 'danger', label: 'Vắng' },
  manual: { tone: 'info', label: 'Chấm tay' },
};

function initials(fullName) {
  return fullName.split(' ').slice(-2).map((w) => w[0]).join('').toUpperCase();
}

function Dashboard() {
  const { data, loading, error } = useDashboardSummary();

  if (loading) return <div className="text-sm text-ink-400">Đang tải...</div>;
  if (error) return <div className="text-sm text-danger">{error}</div>;

  return (
    <div>
      <div className="mb-6">
        <div className="text-[22px] font-extrabold font-display">Tổng quan</div>
        <div className="text-[13px] text-ink-400 mt-0.5">{data.date}</div>
      </div>

      <div className="grid grid-cols-4 gap-4 mb-6">
        <KpiCard label="Tổng nhân viên" value={data.stats.total_employees} colorClassName="text-primary" />
        <KpiCard label="Đúng giờ hôm nay" value={data.stats.on_time} colorClassName="text-success" />
        <KpiCard label="Đi muộn hôm nay" value={data.stats.late} colorClassName="text-secondary" />
        <KpiCard label="Làm remote hôm nay" value={data.stats.remote} colorClassName="text-ink-600" />
      </div>

      <div className="grid grid-cols-[1.4fr_1fr] gap-4 mb-4 items-start">
        <div className="bg-white border border-line rounded-xl p-5 shadow-sm">
          <div className="text-[15.5px] font-bold font-display mb-3.5">Chấm công hôm nay</div>
          {data.recent_checkins.length === 0 && <div className="text-[13px] text-ink-400">Chưa có ai chấm công hôm nay</div>}
          {data.recent_checkins.map((r, i) => {
            const meta = STATUS_BADGE[r.status] || STATUS_BADGE.incomplete;
            return (
              <div
                key={r.employee_id + i}
                className={`flex items-center gap-3 py-2.5 ${i < data.recent_checkins.length - 1 ? 'border-b border-surface-sunken' : ''}`}
              >
                <div className="w-8 h-8 rounded-full bg-primary-tint-strong text-primary font-bold text-[12.5px] flex items-center justify-center shrink-0">
                  {initials(r.full_name)}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="font-semibold text-[13.5px] truncate">{r.full_name}</div>
                  <div className="text-xs text-ink-400 truncate">{r.department || '—'}</div>
                </div>
                <div className="text-[13px] text-ink-600 w-14 text-right">{r.check_in_time.slice(11, 16)}</div>
                <Badge tone={meta.tone}>{meta.label}</Badge>
              </div>
            );
          })}
        </div>

        <div className="bg-white border border-line rounded-xl p-5 shadow-sm">
          <div className="text-[15.5px] font-bold font-display mb-3.5">Nhân sự theo phòng ban</div>
          {data.by_department.map((d) => {
            const pct = data.stats.total_employees > 0 ? Math.round((d.count / data.stats.total_employees) * 100) : 0;
            return (
              <div key={d.department} className="mb-3.5">
                <div className="flex justify-between text-[13px] mb-1.5">
                  <span className="font-semibold">{d.department}</span>
                  <span className="text-ink-400">{d.count} người</span>
                </div>
                <div className="h-[7px] bg-surface-sunken rounded-pill overflow-hidden">
                  <div className="h-full bg-primary rounded-pill" style={{ width: `${pct}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="bg-white border border-line rounded-xl p-5 shadow-sm">
        <div className="text-[15.5px] font-bold font-display mb-3.5">Ca làm đang áp dụng</div>
        <div className="grid grid-cols-4 gap-3.5">
          {data.shifts_today.map((s) => (
            <div key={s.name} className="border border-surface-sunken rounded-lg p-3.5">
              <div className="font-bold text-sm">{s.name}</div>
              <div className="text-[12.5px] text-ink-400 mt-1">{s.start} - {s.end}</div>
              <div className="text-[12.5px] text-primary font-semibold mt-2">{s.count} nhân viên</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default Dashboard;

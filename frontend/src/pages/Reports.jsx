import { useState, useMemo } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import Select from '../components/forms/Select';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import Table from '../components/data-display/Table';
import Card from '../components/data-display/Card';
import { useDepartments } from '../hooks/useDepartments';
import { useEmployees } from '../hooks/useEmployees';
import { useMonthlyReport } from '../hooks/useMonthlyReport';
import { useOvertimeReport } from '../hooks/useOvertimeReport';
import { exportMonthlyReport } from '../api/reports';
import { ResponsiveContainer, BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, LabelList } from 'recharts';
import { useReportTrend } from '../hooks/useReportTrend';

const SUMMARY_COLUMNS = [
  { key: 'full_name', label: 'Họ tên', render: (r) => <span className="font-semibold">{r.employee.full_name}</span> },
  { key: 'department', label: 'Phòng ban', render: (r) => r.department || '—' },
  { key: 'shift', label: 'Ca', render: (r) => r.shift || '—' },
  { key: 'on_time', label: 'Đúng giờ' },
  { key: 'late', label: 'Muộn' },
  { key: 'absent', label: 'Vắng' },
  { key: 'incomplete', label: 'Chưa hoàn tất' },
  { key: 'total_working_days', label: 'Tổng công' },
];

const OVERTIME_COLUMNS = [
  { key: 'full_name', label: 'Họ tên', render: (r) => <span className="font-semibold">{r.employee.full_name}</span> },
  { key: 'department', label: 'Phòng ban', render: (r) => r.department || '—' },
  { key: 'shift', label: 'Ca', render: (r) => r.shift || '—' },
  { key: 'days', label: 'Số ngày OT' },
  { key: 'hours', label: 'Tổng giờ OT', render: (r) => `${r.hours}h` },
];

const TREND_COLUMNS = [
  { key: 'label', label: 'Tháng', render: (r) => <span className="font-semibold">{r.label}</span> },
  { key: 'on_time', label: 'Đúng giờ' },
  { key: 'late', label: 'Muộn' },
  { key: 'absent', label: 'Vắng' },
  { key: 'overtime_hours', label: 'Giờ OT', render: (r) => `${r.overtime_hours}h` },
];

function Reports() {
  const today = new Date();
  const [tab, setTab] = useState('summary');
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [year, setYear] = useState(today.getFullYear());
  const [customRange, setCustomRange] = useState(false);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [deptFilter, setDeptFilter] = useState('all');
  const [empFilter, setEmpFilter] = useState('all');
  const [exportError, setExportError] = useState('');

  const { departments } = useDepartments();
  const { employees } = useEmployees({ page: 1, per_page: 200 });

  const filters = useMemo(() => {
    const period = customRange && startDate && endDate ? { start_date: startDate, end_date: endDate } : { month, year };
    return {
      ...period,
      dept_id: deptFilter === 'all' ? undefined : deptFilter,
      emp_id: empFilter === 'all' ? undefined : empFilter,
    };
  }, [customRange, startDate, endDate, month, year, deptFilter, empFilter]);

  const { data: summary, loading: summaryLoading, error: summaryError } = useMonthlyReport(filters);
  const { data: overtime, loading: overtimeLoading, error: overtimeError } = useOvertimeReport(filters);
  const { data: trend, loading: trendLoading, error: trendError } = useReportTrend({
    months: 6,
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
    emp_id: empFilter === 'all' ? undefined : empFilter,
  });

  const byDepartment = useMemo(() => {
    if (!summary) return [];
    const groups = {};
    for (const r of summary.records) {
      const name = r.department || 'Chưa gán';
      if (!groups[name]) groups[name] = { department: name, count: 0, on_time: 0, late: 0, absent: 0 };
      groups[name].count += 1;
      groups[name].on_time += r.on_time;
      groups[name].late += r.late;
      groups[name].absent += r.absent;
    }
    return Object.values(groups);
  }, [summary]);

  function shiftMonth(delta) {
    let m = month + delta;
    let y = year;
    if (m < 1) { m = 12; y -= 1; }
    if (m > 12) { m = 1; y += 1; }
    setMonth(m);
    setYear(y);
  }

  async function handleExport() {
    setExportError('');
    try {
      await exportMonthlyReport(filters);
    } catch (err) {
      setExportError(err.response?.data?.error?.message || 'Không xuất được file Excel');
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-5">
        <div className="text-[22px] font-extrabold font-display">Báo cáo</div>
        <Button variant="primary" onClick={handleExport}>Xuất Excel</Button>
      </div>
      {exportError && <div className="text-[13px] text-danger mb-3">{exportError}</div>}

      <div className="mb-5">
        <PillTabs
          tabs={[
            { id: 'summary', label: 'Tổng hợp' },
            { id: 'department', label: 'Theo phòng ban' },
            { id: 'overtime', label: 'Overtime' },
            { id: 'trend', label: 'Biểu đồ' },
          ]}
          activeId={tab}
          onSelect={setTab}
        />
      </div>

      <div className="bg-white border border-line rounded-xl p-5 mb-3.5">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC · KỲ BÁO CÁO</div>
        <div className="flex items-end gap-3.5 mb-3.5 flex-wrap">
          {!customRange ? (
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => shiftMonth(-1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">‹</button>
              <div className="font-bold text-sm w-[70px] text-center">{month.toString().padStart(2, '0')}/{year}</div>
              <button type="button" onClick={() => shiftMonth(1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">›</button>
            </div>
          ) : (
            <>
              <Input label="Từ ngày" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
              <Input label="Đến ngày" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
            </>
          )}
          <button type="button" onClick={() => setCustomRange((v) => !v)} className="text-[13px] font-semibold text-primary">
            {customRange ? 'Dùng tháng/năm' : 'Kỳ tùy chỉnh'}
          </button>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <Select label="Phòng ban" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]} />
          <Select label="Nhân viên" value={empFilter} onChange={(e) => setEmpFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...employees.map((e) => ({ value: e.id, label: e.full_name }))]} />
        </div>
      </div>

      {tab === 'summary' && (
        summaryLoading ? <div className="text-sm text-ink-400">Đang tải...</div> :
        summaryError ? <div className="text-sm text-danger">{summaryError}</div> :
        !summary ? <div className="text-sm text-ink-400">Đang tải...</div> :
        <Table rowKey="_key" columns={SUMMARY_COLUMNS} rows={summary.records.map((r) => ({ ...r, _key: r.employee.id }))} />
      )}

      {tab === 'department' && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {byDepartment.map((d) => (
            <Card key={d.department}>
              <div className="font-bold text-[15px]">{d.department}</div>
              <div className="text-xs text-ink-400 mb-3">{d.count} nhân viên</div>
              <div className="flex justify-between text-[13px] mb-1.5"><span className="text-success">Đúng giờ</span><strong>{d.on_time}</strong></div>
              <div className="flex justify-between text-[13px] mb-1.5"><span className="text-warning">Muộn</span><strong>{d.late}</strong></div>
              <div className="flex justify-between text-[13px]"><span className="text-danger">Vắng</span><strong>{d.absent}</strong></div>
            </Card>
          ))}
        </div>
      )}

      {tab === 'overtime' && (
        overtimeLoading ? <div className="text-sm text-ink-400">Đang tải...</div> :
        overtimeError ? <div className="text-sm text-danger">{overtimeError}</div> :
        !overtime ? <div className="text-sm text-ink-400">Đang tải...</div> :
        <Table rowKey="_key" columns={OVERTIME_COLUMNS} rows={overtime.records.map((r) => ({ ...r, _key: r.employee.id }))} />
      )}

      {tab === 'trend' && (
        trendLoading ? <div className="text-sm text-ink-400">Đang tải...</div> :
        trendError ? <div className="text-sm text-danger">{trendError}</div> :
        !trend ? <div className="text-sm text-ink-400">Đang tải...</div> :
        <div className="flex flex-col gap-4">
          <div className="bg-white border border-line rounded-xl p-5 overflow-x-auto">
            <div className="text-[15.5px] font-bold font-display mb-3.5">Đúng giờ / Muộn / Vắng theo tháng</div>
            <ResponsiveContainer width="100%" height={300} minWidth={280}>
              <BarChart data={trend.months}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="on_time" name="Đúng giờ" fill="#43A047" radius={[4, 4, 0, 0]} />
                <Bar dataKey="late" name="Muộn" fill="#FBC02D" radius={[4, 4, 0, 0]}>
                  <LabelList dataKey="late" position="top" fill="#1A2226" fontSize={11} />
                </Bar>
                <Bar dataKey="absent" name="Vắng" fill="#E53935" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-white border border-line rounded-xl p-5 overflow-x-auto">
            <div className="text-[15.5px] font-bold font-display mb-3.5">Giờ tăng ca theo tháng</div>
            <ResponsiveContainer width="100%" height={300} minWidth={280}>
              <LineChart data={trend.months}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Line type="monotone" dataKey="overtime_hours" name="Giờ OT" stroke="#2E7D32" strokeWidth={2} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-white border border-line rounded-xl overflow-x-auto">
            <Table rowKey="label" columns={TREND_COLUMNS} rows={trend.months} />
          </div>
        </div>
      )}
    </div>
  );
}

export default Reports;

import { useState, useMemo } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import Select from '../components/forms/Select';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import Table from '../components/data-display/Table';
import { useDepartments } from '../hooks/useDepartments';
import { useEmployees } from '../hooks/useEmployees';
import { useMonthlyReport } from '../hooks/useMonthlyReport';
import { exportMonthlyReport } from '../api/reports';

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
        <div className="grid grid-cols-2 gap-3.5">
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
    </div>
  );
}

export default Reports;

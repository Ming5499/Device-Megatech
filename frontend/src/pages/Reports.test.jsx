import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Reports from './Reports';

vi.mock('../api/reports', () => ({
  getMonthlyReport: vi.fn(),
  getOvertimeReport: vi.fn(),
  exportMonthlyReport: vi.fn(),
  getReportTrend: vi.fn(),
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/employees', () => ({ getEmployees: vi.fn() }));

import { getMonthlyReport, getOvertimeReport, exportMonthlyReport, getReportTrend } from '../api/reports';
import { getDepartments } from '../api/departments';
import { getEmployees } from '../api/employees';

describe('Reports', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getDepartments.mockResolvedValue([{ id: 'd1', name: 'IT' }]);
    getEmployees.mockResolvedValue({ employees: [{ id: 'e1', full_name: 'Nguyen Van A' }], meta: { total: 1, page: 1, per_page: 200 } });
    getMonthlyReport.mockResolvedValue({
      period: '01/07/2026 - 31/07/2026',
      records: [
        { employee: { id: 'e1', full_name: 'Nguyen Van A' }, department: 'IT', shift: 'Ca sáng', on_time: 20, late: 1, absent: 0, incomplete: 1, total_working_days: 22 },
      ],
    });
    getOvertimeReport.mockResolvedValue({ period: '01/07/2026 - 31/07/2026', records: [] });
    getReportTrend.mockResolvedValue({ months: [] });
  });

  it('renders the summary table', async () => {
    render(<Reports />);
    // NOTE: 'Nguyen Van A' and 'IT' each match two elements once data loads: the
    // employee/department filter dropdown's <option> (mocked with the same name)
    // and the summary table's cell. getByText/findByText throw on multiple
    // matches, so assert both are present via getAllByText, mirroring the
    // collision workaround already used in Calendar.test.jsx (see its 'ĐG' note).
    expect((await screen.findAllByText('Nguyen Van A')).length).toBe(2);
    expect(screen.getAllByText('IT').length).toBe(2);
  });

  it('calls getMonthlyReport with the current month/year by default', async () => {
    render(<Reports />);
    await screen.findAllByText('Nguyen Van A');
    expect(getMonthlyReport).toHaveBeenCalledWith(expect.objectContaining({ month: expect.any(Number), year: expect.any(Number) }));
  });

  it('exports Excel with the current filters', async () => {
    render(<Reports />);
    await screen.findAllByText('Nguyen Van A');
    fireEvent.click(screen.getByRole('button', { name: 'Xuất Excel' }));
    await waitFor(() => {
      expect(exportMonthlyReport).toHaveBeenCalledWith(expect.objectContaining({ month: expect.any(Number), year: expect.any(Number) }));
    });
  });

  it('shows the error message when the initial summary fetch fails', async () => {
    getMonthlyReport.mockRejectedValue({ response: { data: { error: { message: 'Không tải được báo cáo' } } } });
    render(<Reports />);
    expect(await screen.findByText('Không tải được báo cáo')).toBeInTheDocument();
    expect(screen.queryByText('Đang tải...')).not.toBeInTheDocument();
  });

  it('renders the department tab grouped from summary data', async () => {
    render(<Reports />);
    // As with the 'renders the summary table' test above, 'Nguyen Van A' collides
    // with the employee filter dropdown's <option>, so wait via findAllByText.
    // After switching to the department tab, 'IT' likewise collides with the
    // department filter dropdown's <option> and the department Card heading.
    await screen.findAllByText('Nguyen Van A');
    fireEvent.click(screen.getByRole('button', { name: 'Theo phòng ban' }));
    expect((await screen.findAllByText('IT')).length).toBe(2);
    expect(screen.getByText('1 nhân viên')).toBeInTheDocument();
  });

  it('renders the overtime tab', async () => {
    getOvertimeReport.mockResolvedValue({
      period: '01/07/2026 - 31/07/2026',
      records: [
        { employee: { id: 'e1', full_name: 'Nguyen Van A' }, department: 'IT', shift: 'Ca sáng', days: 3, hours: 6.5 },
      ],
    });
    render(<Reports />);
    await screen.findAllByText('Nguyen Van A');
    fireEvent.click(screen.getByRole('button', { name: 'Overtime' }));
    expect(await screen.findByText('6.5h')).toBeInTheDocument();
  });

  it('renders the trend tab with the summary table from fetched data', async () => {
    getReportTrend.mockResolvedValue({
      months: [
        { month: 6, year: 2026, label: '06/2026', on_time: 18, late: 2, absent: 1, incomplete: 0, overtime_hours: 4.5 },
        { month: 7, year: 2026, label: '07/2026', on_time: 20, late: 1, absent: 0, incomplete: 1, overtime_hours: 6.5 },
      ],
    });
    render(<Reports />);
    await screen.findAllByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'Biểu đồ' }));

    expect(await screen.findByText('4.5h')).toBeInTheDocument();
    expect(screen.getByText('6.5h')).toBeInTheDocument();
  });

  it('calls getReportTrend with the current department/employee filters', async () => {
    render(<Reports />);
    await screen.findAllByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'Biểu đồ' }));

    await waitFor(() => {
      expect(getReportTrend).toHaveBeenCalledWith(expect.objectContaining({ months: 6 }));
    });
  });
});

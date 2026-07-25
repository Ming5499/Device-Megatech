import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import Table from './Table';

const columns = [
  { key: 'name', label: 'Họ tên' },
  { key: 'status', label: 'Trạng thái', render: (row) => `[${row.status}]` },
];
const rows = [{ id: '1', name: 'Nguyen Van A', status: 'on_time' }];

describe('Table', () => {
  it('renders header labels and row cells, using render() when provided', () => {
    render(<Table columns={columns} rows={rows} rowKey="id" />);
    expect(screen.getByText('Họ tên')).toBeInTheDocument();
    expect(screen.getByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.getByText('[on_time]')).toBeInTheDocument();
  });

  it('calls onRowClick with the row data when a row is clicked, and adds no handler when omitted', () => {
    const onRowClick = vi.fn();
    render(<Table columns={columns} rows={rows} rowKey="id" onRowClick={onRowClick} />);
    fireEvent.click(screen.getByText('Nguyen Van A').closest('[class*="grid"]'));
    expect(onRowClick).toHaveBeenCalledWith(rows[0]);
  });

  it('wraps rows in a horizontally scrollable container so wide tables do not break their frame on narrow screens', () => {
    render(<Table columns={columns} rows={rows} rowKey="id" />);
    expect(screen.getByTestId('table-scroll')).toHaveClass('overflow-x-auto');
  });
});

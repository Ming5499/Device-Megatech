import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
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
});

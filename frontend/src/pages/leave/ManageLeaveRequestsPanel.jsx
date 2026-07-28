import { useState } from 'react';
import Select from '../../components/forms/Select';
import Table from '../../components/data-display/Table';
import Badge from '../../components/feedback/Badge';
import { useLeaveRequests } from '../../hooks/useLeaveRequests';
import { useDepartments } from '../../hooks/useDepartments';
import { reviewLeaveRequest } from '../../api/leaveRequests';

const STATUS_BADGE = {
  pending: { tone: 'warning', label: 'Chờ duyệt' },
  approved: { tone: 'success', label: 'Đã phê duyệt' },
  rejected: { tone: 'danger', label: 'Từ chối' },
};

function ManageLeaveRequestsPanel() {
  const [statusFilter, setStatusFilter] = useState('pending');
  const [deptFilter, setDeptFilter] = useState('all');
  const { departments } = useDepartments();
  const { requests, error, refetch } = useLeaveRequests({
    status: statusFilter === 'all' ? undefined : statusFilter,
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
  });
  const [actionError, setActionError] = useState('');

  async function handleReview(id, status) {
    setActionError('');
    try {
      await reviewLeaveRequest(id, status);
      refetch();
    } catch (err) {
      setActionError(err.response?.data?.error?.message || 'Không cập nhật được đơn');
    }
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <Select
            label="Trạng thái"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            options={[
              { value: 'all', label: 'Tất cả' },
              { value: 'pending', label: 'Cần phê duyệt' },
              { value: 'approved', label: 'Đã phê duyệt' },
              { value: 'rejected', label: 'Bị từ chối' },
            ]}
          />
          <Select
            label="Phòng ban"
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]}
          />
        </div>
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {actionError && <div className="text-sm text-danger mb-2">{actionError}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'employee', label: 'Nhân viên', render: (r) => r.employee?.full_name || '—' },
          { key: 'department', label: 'Phòng ban', render: (r) => r.department || '—' },
          { key: 'leave_type', label: 'Loại ngày nghỉ', render: (r) => r.leave_type?.name || '—' },
          { key: 'date_from', label: 'Bắt đầu' },
          { key: 'date_to', label: 'Kết thúc' },
          { key: 'status', label: 'Trạng thái', render: (r) => <Badge tone={STATUS_BADGE[r.status].tone}>{STATUS_BADGE[r.status].label}</Badge> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (r) =>
              r.status === 'pending' ? (
                <div className="flex gap-2">
                  <button type="button" onClick={() => handleReview(r.id, 'approved')} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">
                    Xác thực
                  </button>
                  <button type="button" onClick={() => handleReview(r.id, 'rejected')} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">
                    Từ chối
                  </button>
                </div>
              ) : null,
          },
        ]}
        rows={requests}
      />
    </div>
  );
}

export default ManageLeaveRequestsPanel;

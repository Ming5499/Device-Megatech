export const STATUS_META = {
  on_time: { code: 'ĐG', label: 'Đúng giờ', tone: 'success', className: 'bg-success-tint text-[#1B7A34]' },
  late: { code: 'M', label: 'Muộn', tone: 'warning', className: 'bg-warning-tint text-[#8A6D1A]' },
  absent: { code: 'V', label: 'Vắng', tone: 'danger', className: 'bg-danger-tint text-danger' },
  incomplete: { code: '!', label: 'Chưa hoàn tất', tone: 'neutral', className: 'bg-surface-sunken text-ink-600' },
  manual: { code: 'T', label: 'Chấm tay', tone: 'info', className: 'bg-info-tint text-info' },
  on_leave: { code: 'N', label: 'Nghỉ phép', tone: 'info', className: 'bg-info-tint text-info' },
  holiday: { code: 'L', label: 'Ngày lễ', tone: 'neutral', className: 'bg-surface-sunken text-ink-600' },
};

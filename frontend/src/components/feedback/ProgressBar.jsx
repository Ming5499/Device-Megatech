const TONE_COLORS = {
  success: 'bg-primary',
  warning: 'bg-warning',
  danger: 'bg-danger',
};

function ProgressBar({ value = 0, tone = 'success' }) {
  return (
    <div
      className={`h-[7px] bg-surface-sunken rounded-pill overflow-hidden transition-[width] duration-250 block ${TONE_COLORS[tone] || TONE_COLORS.success}`}
      style={{ width: `${value}%` }}
    />
  );
}

export default ProgressBar;

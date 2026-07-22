const TONE_COLORS = {
  success: 'bg-primary',
  warning: 'bg-warning',
  danger: 'bg-danger',
};

function ProgressBar({ value = 0, tone = 'success' }) {
  return (
    <div className="h-[7px] bg-surface-sunken rounded-pill overflow-hidden">
      <div
        className={`h-full rounded-pill transition-[width] duration-250 ${TONE_COLORS[tone] || TONE_COLORS.success}`}
        style={{ width: `${value}%` }}
      />
    </div>
  );
}

export default ProgressBar;

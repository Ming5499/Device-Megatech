const TONES = {
  success: 'bg-success-tint text-[#1B7A34]',
  warning: 'bg-warning-tint text-[#8A6D1A]',
  danger: 'bg-danger-tint text-danger',
  neutral: 'bg-surface-sunken text-ink-600',
  info: 'bg-info-tint text-info',
};

function Badge({ tone = 'neutral', children }) {
  return (
    <span className={`inline-block px-[10px] py-[3px] rounded-pill text-xs font-semibold font-body ${TONES[tone] || TONES.neutral}`}>
      {children}
    </span>
  );
}

export default Badge;

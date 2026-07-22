const VARIANT_CLASSES = {
  primary: 'bg-primary hover:bg-primary-hover text-white border-transparent shadow-sm',
  secondary: 'bg-white hover:bg-surface-sunken text-ink-800 border-line',
  warning: 'bg-warning hover:bg-secondary-hover text-ink-900 border-transparent',
  danger: 'bg-danger hover:bg-danger-hover text-white border-transparent',
  ghost: 'bg-transparent hover:bg-primary-tint text-primary border-transparent',
};

const SIZE_CLASSES = {
  md: 'px-[18px] py-[10px] text-[13.5px]',
  lg: 'px-[22px] py-[13px] text-[13.5px]',
};

function Button({ variant = 'primary', size = 'md', disabled, icon, children, onClick, type = 'button' }) {
  const variantClass = disabled
    ? 'bg-surface-sunken text-ink-400 border-transparent cursor-not-allowed'
    : VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary;
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg border font-body font-semibold transition-colors duration-150 ${variantClass} ${SIZE_CLASSES[size] || SIZE_CLASSES.md}`}
    >
      {icon}
      {children}
    </button>
  );
}

export default Button;

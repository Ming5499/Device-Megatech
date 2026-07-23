function DayChip({ label, active, onClick, disabled }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={`w-[42px] h-[34px] rounded-lg flex items-center justify-center text-[12.5px] font-semibold font-body border transition-colors duration-150 disabled:opacity-50 disabled:cursor-not-allowed ${
        active ? 'bg-primary-tint-strong text-primary border-primary' : 'bg-white text-ink-600 border-line'
      }`}
    >
      {label}
    </button>
  );
}

export default DayChip;

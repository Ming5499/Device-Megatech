function DayChip({ label, active, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`w-[42px] h-[34px] rounded-lg flex items-center justify-center text-[12.5px] font-semibold font-body border transition-colors duration-150 ${
        active ? 'bg-primary-tint-strong text-primary border-primary' : 'bg-white text-ink-600 border-line'
      }`}
    >
      {label}
    </button>
  );
}

export default DayChip;

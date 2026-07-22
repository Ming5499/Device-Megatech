function Checkbox({ label, checked, onChange }) {
  return (
    <label className="flex items-center gap-2 font-body text-[13px] text-ink-800 cursor-pointer">
      <input type="checkbox" checked={checked} onChange={onChange} className="w-4 h-4 accent-primary" />
      {label}
    </label>
  );
}

export default Checkbox;

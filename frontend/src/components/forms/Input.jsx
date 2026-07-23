import { useId } from 'react';

function Input({ label, placeholder, value, onChange, type = 'text', required, disabled }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5 font-body">
      {label && (
        <label htmlFor={id} className="text-[12.5px] font-semibold text-ink-400">
          {label}
        </label>
      )}
      <input
        id={id}
        type={type}
        placeholder={placeholder}
        value={value}
        onChange={onChange}
        required={required}
        disabled={disabled}
        className="px-[12px] py-[10px] rounded-lg border border-line text-[13.5px] font-body outline-none transition-shadow duration-150 focus:border-primary focus:shadow-focus disabled:bg-surface-sunken disabled:text-ink-400"
      />
    </div>
  );
}

export default Input;

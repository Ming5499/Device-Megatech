import { useId } from 'react';

function Select({ label, value, onChange, options = [] }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5 font-body">
      {label && (
        <label htmlFor={id} className="text-[12.5px] font-semibold text-ink-400">
          {label}
        </label>
      )}
      <select
        id={id}
        value={value}
        onChange={onChange}
        className="px-[12px] py-[10px] rounded-lg border border-line text-[13.5px] font-body bg-white outline-none focus:border-primary focus:shadow-focus"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export default Select;

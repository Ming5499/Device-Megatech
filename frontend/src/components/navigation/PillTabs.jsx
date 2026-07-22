function PillTabs({ tabs, activeId, onSelect }) {
  return (
    <div className="inline-flex flex-wrap bg-surface-sunken rounded-lg p-1 gap-0.5 font-body">
      {tabs.map((t) => {
        const active = t.id === activeId;
        return (
          <button
            key={t.id}
            type="button"
            onClick={() => onSelect && onSelect(t.id)}
            className={`px-4 py-2 rounded-md text-[13px] font-semibold transition-all duration-150 ${
              active ? 'bg-white text-primary shadow-xs' : 'bg-transparent text-ink-600'
            }`}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}

export default PillTabs;

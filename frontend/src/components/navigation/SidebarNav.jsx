function SidebarNav({ items, activeId, onSelect, companyName = 'FUWA', userLine = '' }) {
  return (
    <div className="w-sidebar shrink-0 bg-white border-r border-line flex flex-col h-full font-body">
      <div className="px-[18px] py-5 flex items-center gap-2.5 border-b border-surface-sunken">
        <div className="w-[38px] h-[38px] rounded-lg bg-primary text-white flex items-center justify-center font-extrabold text-base font-display shrink-0">
          F
        </div>
        <div className="min-w-0">
          <div className="font-bold text-sm truncate">{companyName}</div>
          {userLine && <div className="text-xs text-ink-400 truncate">{userLine}</div>}
        </div>
      </div>
      <div className="flex-1 px-3 py-3.5 flex flex-col gap-0.5 overflow-y-auto">
        {items.map((item) => {
          const active = item.id === activeId;
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelect && onSelect(item.id)}
              className={`flex items-center gap-2.5 px-3 py-[9px] rounded-md text-[13.5px] transition-colors duration-150 text-left ${
                active ? 'font-bold text-primary bg-primary-tint-strong' : 'font-medium text-ink-600 hover:bg-surface-app'
              }`}
            >
              {Icon && <Icon size={17} className="shrink-0" />}
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default SidebarNav;

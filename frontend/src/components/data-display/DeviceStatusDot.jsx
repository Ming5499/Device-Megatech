function DeviceStatusDot({ online, label }) {
  return (
    <div className={`inline-flex items-center gap-1.5 text-[13px] font-semibold font-body ${online ? 'text-success' : 'text-danger'}`}>
      <span className={`w-[7px] h-[7px] rounded-full ${online ? 'bg-success' : 'bg-danger'}`} />
      {label || (online ? 'Online' : 'Offline')}
    </div>
  );
}

export default DeviceStatusDot;

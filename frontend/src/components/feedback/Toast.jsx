function Toast({ message, visible }) {
  return (
    <div
      className={`fixed bottom-6 left-1/2 -translate-x-1/2 z-[60] bg-ink-900 text-white px-5 py-3 rounded-lg text-[13.5px] font-body shadow-lg transition-all duration-250 pointer-events-none ${
        visible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-3'
      }`}
    >
      {message}
    </div>
  );
}

export default Toast;

function Modal({ open, title, children, onClose, footer }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 bg-[rgba(26,34,38,0.35)] flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-white rounded-2xl p-6 w-full max-w-[420px] max-h-[90vh] overflow-y-auto shadow-lg font-body" onClick={(e) => e.stopPropagation()}>
        {title && <div className="text-[15.5px] font-bold font-display mb-4">{title}</div>}
        {children}
        {footer && <div className="flex justify-end gap-2.5 mt-5">{footer}</div>}
      </div>
    </div>
  );
}

export default Modal;

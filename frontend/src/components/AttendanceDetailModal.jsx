import { useEffect, useState } from 'react';
import Modal from './overlays/Modal';
import Button from './forms/Button';
import AttendanceLocationMap from './AttendanceLocationMap';
import { toLocalDatetimeInput, fromLocalDatetimeInput } from '../lib/time';

function AttendanceDetailModal({ open, detail, onClose, onSave, saveError }) {
  const [checkIn, setCheckIn] = useState('');
  const [checkOut, setCheckOut] = useState('');
  const [note, setNote] = useState('');

  useEffect(() => {
    if (detail) {
      setCheckIn(toLocalDatetimeInput(detail.check_in_time));
      setCheckOut(toLocalDatetimeInput(detail.check_out_time));
      setNote(detail.note || '');
    }
  }, [detail]);

  function handleSave() {
    onSave({
      check_in_time: fromLocalDatetimeInput(checkIn),
      check_out_time: fromLocalDatetimeInput(checkOut),
      note,
    });
  }

  return (
    <Modal
      open={open}
      title="Chi tiết chấm công"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Đóng</Button>
          <Button variant="primary" onClick={handleSave}>Lưu</Button>
        </>
      }
    >
      {detail && (
        <div className="flex flex-col gap-3.5 min-w-[380px]">
          <div className="text-[13.5px]">
            <span className="font-semibold">{detail.employee.full_name}</span>
            <span className="text-ink-400"> · {detail.shift?.name}</span>
          </div>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Giờ vào</span>
            <input type="datetime-local" value={checkIn} onChange={(e) => setCheckIn(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Giờ ra</span>
            <input type="datetime-local" value={checkOut} onChange={(e) => setCheckOut(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Ghi chú</span>
            <input type="text" value={note} onChange={(e) => setNote(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          {detail.location && <AttendanceLocationMap location={detail.location} />}
          {saveError && <div className="text-[13px] text-danger">{saveError}</div>}
        </div>
      )}
    </Modal>
  );
}

export default AttendanceDetailModal;

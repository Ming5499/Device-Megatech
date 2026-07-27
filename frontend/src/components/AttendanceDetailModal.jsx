import { useEffect, useState } from 'react';
import Modal from './overlays/Modal';
import Button from './forms/Button';
import AttendanceLocationMap from './AttendanceLocationMap';
import { toLocalDatetimeInput, fromLocalDatetimeInput } from '../lib/time';

function AttendanceDetailModal({ open, detail, onClose, onSave, onReview, saveError }) {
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
        <div className="flex flex-col gap-3.5">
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
          {detail.type === 'remote' && (detail.check_in_photo_url || detail.check_out_photo_url) && (
            <div className="flex gap-3">
              {detail.check_in_photo_url && (
                <img src={detail.check_in_photo_url} alt="Selfie check-in" className="w-20 h-20 object-cover rounded-lg border border-line" />
              )}
              {detail.check_out_photo_url && (
                <img src={detail.check_out_photo_url} alt="Selfie check-out" className="w-20 h-20 object-cover rounded-lg border border-line" />
              )}
            </div>
          )}
          {detail.review_status === 'pending' && (
            <div className="flex gap-2">
              <Button variant="primary" onClick={() => onReview(detail.id, 'approved')}>Duyệt</Button>
              <Button variant="secondary" onClick={() => onReview(detail.id, 'rejected')}>Từ chối</Button>
            </div>
          )}
          {saveError && <div className="text-[13px] text-danger">{saveError}</div>}
        </div>
      )}
    </Modal>
  );
}

export default AttendanceDetailModal;

const VN_OFFSET_MS = 7 * 60 * 60 * 1000; // Asia/Ho_Chi_Minh is a fixed UTC+7, no DST

export function formatTime(utcIso) {
  if (!utcIso) return null;
  const d = new Date(new Date(utcIso).getTime() + VN_OFFSET_MS);
  return `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`;
}

export function toLocalDatetimeInput(utcIso) {
  if (!utcIso) return '';
  const d = new Date(new Date(utcIso).getTime() + VN_OFFSET_MS);
  return d.toISOString().slice(0, 16);
}

export function fromLocalDatetimeInput(value) {
  if (!value) return null;
  const asUtc = new Date(`${value}:00.000Z`);
  return new Date(asUtc.getTime() - VN_OFFSET_MS).toISOString();
}

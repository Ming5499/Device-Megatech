import { useState } from 'react';
import Button from '../components/forms/Button';
import { postRemoteCheckin } from '../api/attendance';
import { formatTime } from '../lib/time';

function RemoteCheckin() {
  const [status, setStatus] = useState('idle');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  function handleCheckin() {
    setStatus('loading');
    setError('');
    if (!navigator.geolocation) {
      setStatus('error');
      setError('Trình duyệt không hỗ trợ định vị GPS');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        try {
          const data = await postRemoteCheckin({
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            accuracy: position.coords.accuracy,
          });
          setResult(data);
          setStatus('done');
        } catch (err) {
          setStatus('error');
          setError(err.response?.data?.error?.message || 'Không chấm công được, vui lòng thử lại');
        }
      },
      () => {
        setStatus('error');
        setError('Không lấy được vị trí — vui lòng cho phép quyền định vị trong trình duyệt');
      }
    );
  }

  return (
    <div className="min-h-screen bg-surface-app flex items-center justify-center px-5">
      <div className="bg-surface border border-line rounded-2xl shadow-md p-8 w-full max-w-sm text-center">
        <div className="text-2xl font-display font-extrabold text-primary mb-1">FUWA AMS</div>
        <div className="text-sm text-ink-400 mb-6">Chấm công từ xa</div>

        {status !== 'done' && (
          <Button variant="primary" size="lg" onClick={handleCheckin} disabled={status === 'loading'}>
            {status === 'loading' ? 'Đang lấy vị trí...' : 'Chấm công'}
          </Button>
        )}

        {status === 'error' && <div className="text-sm text-danger mt-4">{error}</div>}

        {status === 'done' && result && (
          <div className="text-left mt-2">
            <div className="text-sm text-ink-600 mb-2">
              {result.action === 'check_in' ? 'Đã check-in' : 'Đã check-out'} tại{' '}
              <span className="font-semibold">{result.office}</span>
            </div>
            <div className="text-xs text-ink-400">Giờ vào: {formatTime(result.check_in_time) || '—'}</div>
            <div className="text-xs text-ink-400">Giờ ra: {formatTime(result.check_out_time) || '—'}</div>
            <div className="text-xs text-ink-400">Cách cơ sở: {result.distance_meters}m</div>
          </div>
        )}
      </div>
    </div>
  );
}

export default RemoteCheckin;

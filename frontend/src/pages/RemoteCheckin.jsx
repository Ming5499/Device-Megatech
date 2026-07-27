import { useEffect, useRef, useState } from 'react';
import Button from '../components/forms/Button';
import Input from '../components/forms/Input';
import { postRemoteCheckin, postRegisterLocation } from '../api/attendance';
import { formatTime } from '../lib/time';

function RemoteCheckin() {
  const [status, setStatus] = useState('idle'); // idle | camera | loading | done | error
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [position, setPosition] = useState(null);
  const [photoBlob, setPhotoBlob] = useState(null);
  const [registerForm, setRegisterForm] = useState(null); // null | { name: '' }
  const [registerDone, setRegisterDone] = useState(false);
  const [registerError, setRegisterError] = useState('');

  const videoRef = useRef(null);
  const streamRef = useRef(null);

  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  function handleCheckin() {
    setStatus('loading');
    setError('');
    setPhotoBlob(null);
    if (!navigator.geolocation) {
      setStatus('error');
      setError('Trình duyệt không hỗ trợ định vị GPS');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        setPosition({ latitude: pos.coords.latitude, longitude: pos.coords.longitude, accuracy: pos.coords.accuracy });
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ video: true });
          streamRef.current = stream;
          setStatus('camera');
          if (videoRef.current) videoRef.current.srcObject = stream;
        } catch {
          setStatus('error');
          setError('Không truy cập được camera — vui lòng cho phép quyền camera trong trình duyệt');
        }
      },
      () => {
        setStatus('error');
        setError('Không lấy được vị trí — vui lòng cho phép quyền định vị trong trình duyệt');
      }
    );
  }

  function capturePhoto() {
    const video = videoRef.current;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 320;
    canvas.height = video.videoHeight || 240;
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      setStatus('error');
      setError('Không chụp được ảnh, vui lòng thử lại');
      return;
    }
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) {
        setStatus('error');
        setError('Không chụp được ảnh, vui lòng thử lại');
        return;
      }
      setPhotoBlob(blob);
    }, 'image/jpeg');
  }

  function stopCamera() {
    streamRef.current?.getTracks().forEach((t) => t.stop());
  }

  async function submitCheckin() {
    setStatus('loading');
    try {
      const data = await postRemoteCheckin({ ...position, photo: photoBlob });
      setResult(data);
      setStatus('done');
      stopCamera();
    } catch (err) {
      stopCamera();
      setStatus('error');
      setError(err.response?.data?.error?.message || 'Không chấm công được, vui lòng thử lại');
    }
  }

  async function submitRegisterLocation() {
    setRegisterError('');
    try {
      await postRegisterLocation({
        name: registerForm.name,
        latitude: position.latitude,
        longitude: position.longitude,
      });
      setRegisterDone(true);
    } catch (err) {
      setRegisterError(err.response?.data?.error?.message || 'Không gửi đăng ký được, vui lòng thử lại');
    }
  }

  return (
    <div className="min-h-screen bg-surface-app flex items-center justify-center px-5">
      <div className="bg-surface border border-line rounded-2xl shadow-md p-8 w-full max-w-sm text-center">
        <div className="text-2xl font-display font-extrabold text-primary mb-1">FUWA AMS</div>
        <div className="text-sm text-ink-400 mb-6">Chấm công từ xa</div>

        {(status === 'idle' || status === 'error') && (
          <Button variant="primary" size="lg" onClick={handleCheckin}>Chấm công</Button>
        )}
        {status === 'loading' && <div className="text-sm text-ink-400">Đang xử lý...</div>}
        {status === 'error' && <div className="text-sm text-danger mt-4">{error}</div>}

        {status === 'camera' && (
          <div className="flex flex-col gap-3">
            {/* eslint-disable-next-line jsx-a11y/media-has-caption */}
            <video ref={videoRef} autoPlay playsInline className="w-full rounded-lg bg-black" />
            {!photoBlob && <Button variant="primary" onClick={capturePhoto}>Chụp ảnh</Button>}
            {photoBlob && (
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => setPhotoBlob(null)}>Chụp lại</Button>
                <Button variant="primary" onClick={submitCheckin}>Gửi</Button>
              </div>
            )}
          </div>
        )}

        {status === 'done' && result && (
          <div className="text-left mt-2">
            <div className="text-sm text-ink-600 mb-2">
              {result.action === 'check_in' ? 'Đã check-in' : 'Đã check-out'}
              {result.matched_location && <> tại <span className="font-semibold">{result.matched_location.name}</span></>}
            </div>
            <div className="text-xs text-ink-400">Giờ vào: {formatTime(result.check_in_time) || '—'}</div>
            <div className="text-xs text-ink-400">Giờ ra: {formatTime(result.check_out_time) || '—'}</div>
            {result.distance_meters != null && (
              <div className="text-xs text-ink-400 mb-3">Cách địa điểm gần nhất: {result.distance_meters}m</div>
            )}

            {result.review_status === 'pending' && !registerDone && (
              <div className="bg-warning-tint text-[#8A6D1A] rounded-lg p-3 text-[13px] mb-3">
                Đã ghi nhận, ngoài bán kính cho phép. HR sẽ xem xét.
                {!registerForm && (
                  <div className="mt-2">
                    <Button variant="secondary" onClick={() => setRegisterForm({ name: '' })}>
                      Đăng ký địa điểm này
                    </Button>
                  </div>
                )}
              </div>
            )}

            {registerForm && !registerDone && (
              <div className="flex flex-col gap-2">
                <Input label="Tên địa điểm" value={registerForm.name} onChange={(e) => setRegisterForm({ name: e.target.value })} />
                <Button variant="primary" onClick={submitRegisterLocation}>Gửi đăng ký</Button>
                {registerError && <div className="text-[13px] text-danger">{registerError}</div>}
              </div>
            )}

            {registerDone && <div className="text-[13px] text-success">Đã gửi, chờ HR duyệt.</div>}
          </div>
        )}
      </div>
    </div>
  );
}

export default RemoteCheckin;

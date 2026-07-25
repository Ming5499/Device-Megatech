import { useState, useEffect } from 'react';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import DayChip from '../components/forms/DayChip';
import { useAuthStore } from '../store/authStore';
import { getSettings, updateSettings, uploadCompanyLogo } from '../api/settings';

const WEEKDAY_LABELS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
const FIELD_KEYS = [
  'company_name', 'address', 'gps_radius_meters',
  'default_start_time', 'default_end_time', 'default_tolerance_minutes', 'default_work_days',
];

function Settings() {
  const currentRole = useAuthStore((s) => s.user?.role);
  const canEdit = currentRole === 'DIRECTOR';

  const [original, setOriginal] = useState(null);
  const [form, setForm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [saveError, setSaveError] = useState('');
  const [saveMessage, setSaveMessage] = useState('');
  const [logoError, setLogoError] = useState('');

  useEffect(() => {
    getSettings()
      .then((data) => {
        setOriginal(data);
        setForm(data);
      })
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được cài đặt'))
      .finally(() => setLoading(false));
  }, []);

  function toggleDay(day) {
    setForm((f) => ({
      ...f,
      default_work_days: f.default_work_days.includes(day)
        ? f.default_work_days.filter((d) => d !== day)
        : [...f.default_work_days, day].sort(),
    }));
  }

  async function submit() {
    setSaveError('');
    setSaveMessage('');
    const changed = {};
    for (const key of FIELD_KEYS) {
      const same = key === 'default_work_days'
        ? JSON.stringify(form[key]) === JSON.stringify(original[key])
        : form[key] === original[key];
      if (!same) changed[key] = form[key];
    }
    if (Object.keys(changed).length === 0) return;
    try {
      await updateSettings(changed);
      setOriginal({ ...original, ...changed });
      setSaveMessage('Đã lưu cài đặt');
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được cài đặt');
    }
  }

  async function handleLogoUpload(e) {
    const file = e.target.files[0];
    if (!file) return;
    setLogoError('');
    try {
      const result = await uploadCompanyLogo(file);
      const bustedUrl = result.logo_url + '?t=' + Date.now();
      setOriginal((o) => ({ ...o, logo_url: bustedUrl }));
      setForm((f) => ({ ...f, logo_url: bustedUrl }));
    } catch (err) {
      setLogoError(err.response?.data?.error?.message || 'Không tải lên được logo');
    } finally {
      e.target.value = '';
    }
  }

  if (loading || !form) return <div className="text-sm text-ink-400">Đang tải...</div>;
  if (error) return <div className="text-sm text-danger">{error}</div>;

  return (
    <div>
      <div className="text-[22px] font-extrabold font-display mb-5">Cài đặt</div>

      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">Thông tin công ty</div>

        <div className="flex items-center gap-4 mb-4">
          {form.logo_url ? (
            <img src={form.logo_url} alt="Logo" className="w-16 h-16 rounded-xl object-cover border border-line" />
          ) : (
            <div className="w-16 h-16 rounded-xl bg-surface-sunken flex items-center justify-center text-xs text-ink-400">Logo</div>
          )}
          {canEdit && (
            <label className="text-[13px] font-semibold text-primary cursor-pointer">
              Đổi logo
              <input type="file" accept="image/jpeg,image/png" onChange={handleLogoUpload} className="hidden" />
            </label>
          )}
        </div>
        {logoError && <div className="text-[13px] text-danger mb-3">{logoError}</div>}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5 mb-3.5">
          <Input label="Tên công ty" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} disabled={!canEdit} />
          <Input label="Địa chỉ" value={form.address || ''} onChange={(e) => setForm({ ...form, address: e.target.value })} disabled={!canEdit} />
          <Input label="Bán kính GPS (m)" type="number" value={form.gps_radius_meters} onChange={(e) => setForm({ ...form, gps_radius_meters: Number(e.target.value) })} disabled={!canEdit} />
          <Input label="Giờ vào mặc định" value={form.default_start_time} onChange={(e) => setForm({ ...form, default_start_time: e.target.value })} disabled={!canEdit} />
          <Input label="Giờ ra mặc định" value={form.default_end_time} onChange={(e) => setForm({ ...form, default_end_time: e.target.value })} disabled={!canEdit} />
          <Input label="Số phút cho phép trễ" type="number" value={form.default_tolerance_minutes} onChange={(e) => setForm({ ...form, default_tolerance_minutes: Number(e.target.value) })} disabled={!canEdit} />
        </div>

        <div className="mb-4">
          <div className="text-[12.5px] text-ink-400 mb-2 font-semibold">Ngày làm việc mặc định</div>
          <div className="flex gap-2">
            {WEEKDAY_LABELS.map((label, i) => (
              <DayChip
                key={label}
                label={label}
                active={form.default_work_days.includes(i + 1)}
                onClick={canEdit ? () => toggleDay(i + 1) : undefined}
                disabled={!canEdit}
              />
            ))}
          </div>
        </div>

        {canEdit && <Button variant="primary" onClick={submit}>Lưu thay đổi</Button>}
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
        {saveMessage && <div className="text-[13px] text-success mt-3">{saveMessage}</div>}
      </div>
    </div>
  );
}

export default Settings;

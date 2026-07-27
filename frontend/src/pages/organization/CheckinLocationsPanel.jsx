import { useState } from 'react';
import Input from '../../components/forms/Input';
import Button from '../../components/forms/Button';
import Badge from '../../components/feedback/Badge';
import Table from '../../components/data-display/Table';
import { useCheckinLocations } from '../../hooks/useCheckinLocations';
import { createCheckinLocation, reviewCheckinLocation } from '../../api/checkinLocations';

const EMPTY_LOCATION = { name: '', address: '', latitude: '', longitude: '' };

const APPROVAL_BADGE = {
  pending: { tone: 'warning', label: 'Chờ duyệt' },
  approved: { tone: 'success', label: 'Đã duyệt' },
  rejected: { tone: 'danger', label: 'Từ chối' },
};

function CheckinLocationsPanel() {
  const { locations, error, refetch } = useCheckinLocations();
  const [form, setForm] = useState(EMPTY_LOCATION);
  const [saveError, setSaveError] = useState('');
  const [actionError, setActionError] = useState('');

  // Guard against Number('') === 0 silently creating an approved location at (0°, 0°) --
  // an empty coordinate field must block submit, not be coerced into a "real" value.
  const hasEmptyRequiredField = form.name.trim() === '' || form.latitude === '' || form.longitude === '';

  async function submit() {
    setSaveError('');
    if (hasEmptyRequiredField) {
      setSaveError('Vui lòng nhập đầy đủ Tên, Vĩ độ và Kinh độ');
      return;
    }
    try {
      await createCheckinLocation({
        name: form.name,
        address: form.address || null,
        latitude: Number(form.latitude),
        longitude: Number(form.longitude),
      });
      setForm(EMPTY_LOCATION);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được địa điểm');
    }
  }

  async function review(id, approvalStatus) {
    setActionError('');
    try {
      await reviewCheckinLocation(id, approvalStatus);
      refetch();
    } catch (err) {
      setActionError(err.response?.data?.error?.message || 'Không cập nhật được trạng thái');
    }
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">Thêm địa điểm</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-3.5">
          <Input label="Tên địa điểm" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Địa chỉ" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          <Input label="Vĩ độ (lat)" value={form.latitude} onChange={(e) => setForm({ ...form, latitude: e.target.value })} />
          <Input label="Kinh độ (lng)" value={form.longitude} onChange={(e) => setForm({ ...form, longitude: e.target.value })} />
        </div>
        <div className="flex justify-end">
          <Button variant="primary" onClick={submit} disabled={hasEmptyRequiredField}>Thêm địa điểm</Button>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {actionError && <div className="text-sm text-danger mb-2">{actionError}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (l) => <span className="font-semibold">{l.name}</span> },
          { key: 'address', label: 'Địa chỉ' },
          {
            key: 'status',
            label: 'Trạng thái',
            render: (l) => <Badge tone={APPROVAL_BADGE[l.approval_status].tone}>{APPROVAL_BADGE[l.approval_status].label}</Badge>,
          },
          { key: 'created_by', label: 'Người đăng ký', render: (l) => (l.created_by ? 'Nhân viên' : '—') },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (l) =>
              l.approval_status === 'pending' ? (
                <div className="flex gap-2">
                  <button type="button" onClick={() => review(l.id, 'approved')} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">
                    Duyệt
                  </button>
                  <button type="button" onClick={() => review(l.id, 'rejected')} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">
                    Từ chối
                  </button>
                </div>
              ) : null,
          },
        ]}
        rows={locations}
      />
    </div>
  );
}

export default CheckinLocationsPanel;

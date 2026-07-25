import { useState } from 'react';
import Input from '../../components/forms/Input';
import Button from '../../components/forms/Button';
import Badge from '../../components/feedback/Badge';
import Table from '../../components/data-display/Table';
import { useOffices } from '../../hooks/useOffices';
import { createOffice, updateOffice } from '../../api/offices';

const EMPTY_OFFICE = { name: '', address: '', latitude: '', longitude: '', gps_radius_meters: '' };

function OfficesPanel() {
  const { offices, error, refetch } = useOffices();
  const [form, setForm] = useState(EMPTY_OFFICE);
  const [editingId, setEditingId] = useState(null);
  const [saveError, setSaveError] = useState('');
  const [actionError, setActionError] = useState('');

  async function toggleActive(office) {
    setActionError('');
    try {
      await updateOffice(office.id, { is_active: !office.is_active });
      refetch();
    } catch (err) {
      setActionError(err.response?.data?.error?.message || 'Không cập nhật được trạng thái');
    }
  }

  async function submit() {
    setSaveError('');
    try {
      const payload = {
        ...form,
        latitude: form.latitude === '' ? null : Number(form.latitude),
        longitude: form.longitude === '' ? null : Number(form.longitude),
        gps_radius_meters: form.gps_radius_meters === '' ? null : Number(form.gps_radius_meters),
      };
      if (editingId) {
        await updateOffice(editingId, payload);
      } else {
        await createOffice(payload);
      }
      setForm(EMPTY_OFFICE);
      setEditingId(null);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được cơ sở');
    }
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">{editingId ? 'Sửa cơ sở' : 'Thêm cơ sở'}</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-3.5">
          <Input label="Tên cơ sở" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Địa chỉ" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          <Input label="Vĩ độ (lat)" value={form.latitude} onChange={(e) => setForm({ ...form, latitude: e.target.value })} />
          <Input label="Kinh độ (lng)" value={form.longitude} onChange={(e) => setForm({ ...form, longitude: e.target.value })} />
          <Input label="Bán kính GPS (m)" type="number" value={form.gps_radius_meters} onChange={(e) => setForm({ ...form, gps_radius_meters: e.target.value })} />
        </div>
        <div className="flex justify-end gap-2.5">
          {editingId && <Button variant="secondary" onClick={() => { setEditingId(null); setForm(EMPTY_OFFICE); }}>Huỷ</Button>}
          <Button variant="primary" onClick={submit}>{editingId ? 'Lưu' : 'Thêm cơ sở'}</Button>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {actionError && <div className="text-sm text-danger mb-2">{actionError}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (o) => <span className="font-semibold">{o.name}</span> },
          { key: 'address', label: 'Địa chỉ' },
          { key: 'gps_radius_meters', label: 'Bán kính (m)' },
          { key: 'status', label: 'Trạng thái', render: (o) => <Badge tone={o.is_active ? 'success' : 'neutral'}>{o.is_active ? 'Hoạt động' : 'Ngừng'}</Badge> },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (o) => (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setEditingId(o.id);
                    setForm({
                      name: o.name,
                      address: o.address || '',
                      latitude: o.latitude ?? '',
                      longitude: o.longitude ?? '',
                      gps_radius_meters: o.gps_radius_meters ?? '',
                    });
                  }}
                  className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold"
                >
                  Sửa
                </button>
                <button
                  type="button"
                  onClick={() => toggleActive(o)}
                  className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold"
                >
                  {o.is_active ? 'Ngừng' : 'Kích hoạt'}
                </button>
              </div>
            ),
          },
        ]}
        rows={offices}
      />
    </div>
  );
}

export default OfficesPanel;

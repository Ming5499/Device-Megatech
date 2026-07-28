import { useState } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import { useAuthStore } from '../store/authStore';
import MyLeaveRequestsPanel from './leave/MyLeaveRequestsPanel';
import ManageLeaveRequestsPanel from './leave/ManageLeaveRequestsPanel';
import LeaveOverviewPanel from './leave/LeaveOverviewPanel';
import LeaveAllocationsPanel from './leave/LeaveAllocationsPanel';
import LeaveTypesPanel from './leave/LeaveTypesPanel';
import HolidaysPanel from './leave/HolidaysPanel';

function Leave() {
  const user = useAuthStore((s) => s.user);
  const isHrOrDirector = user.role === 'HR' || user.role === 'DIRECTOR';
  const [tab, setTab] = useState('mine');
  const [configSub, setConfigSub] = useState('types');

  const tabs = [
    { id: 'mine', label: 'Đơn của tôi' },
    ...(isHrOrDirector
      ? [
          { id: 'manage', label: 'Quản lý' },
          { id: 'overview', label: 'Báo cáo tổng quan' },
          { id: 'allocations', label: 'Phân bổ ngày nghỉ' },
          { id: 'config', label: 'Cấu hình' },
        ]
      : []),
  ];

  return (
    <div>
      <div className="text-[22px] font-extrabold font-display mb-5">Nghỉ phép</div>
      <div className="mb-5">
        <PillTabs tabs={tabs} activeId={tab} onSelect={setTab} />
      </div>
      {tab === 'mine' && <MyLeaveRequestsPanel />}
      {tab === 'manage' && <ManageLeaveRequestsPanel />}
      {tab === 'overview' && <LeaveOverviewPanel />}
      {tab === 'allocations' && <LeaveAllocationsPanel />}
      {tab === 'config' && (
        <div>
          <div className="mb-4">
            <PillTabs
              tabs={[{ id: 'types', label: 'Loại ngày nghỉ' }, { id: 'holidays', label: 'Ngày lễ' }]}
              activeId={configSub}
              onSelect={setConfigSub}
            />
          </div>
          {configSub === 'types' && <LeaveTypesPanel />}
          {configSub === 'holidays' && <HolidaysPanel />}
        </div>
      )}
    </div>
  );
}

export default Leave;

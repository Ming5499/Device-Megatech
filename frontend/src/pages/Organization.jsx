import { useState } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import ShiftsPanel from './organization/ShiftsPanel';
import DepartmentsPanel from './organization/DepartmentsPanel';
import OfficesPanel from './organization/OfficesPanel';

function Organization() {
  const [sub, setSub] = useState('shifts');
  return (
    <div>
      <div className="text-[22px] font-extrabold font-display mb-4.5">Ca làm, Phòng ban & Cơ sở</div>
      <div className="mb-5">
        <PillTabs
          tabs={[
            { id: 'shifts', label: 'Ca làm' },
            { id: 'departments', label: 'Phòng ban' },
            { id: 'offices', label: 'Cơ sở' },
          ]}
          activeId={sub}
          onSelect={setSub}
        />
      </div>
      {sub === 'shifts' && <ShiftsPanel />}
      {sub === 'departments' && <DepartmentsPanel />}
      {sub === 'offices' && <OfficesPanel />}
    </div>
  );
}

export default Organization;

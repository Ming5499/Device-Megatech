import { useEffect, useState, useCallback } from 'react';
import { getLeaveOverview } from '../api/leaveRequests';

export function useLeaveOverview(year) {
  const [days, setDays] = useState([]);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setError(null);
    getLeaveOverview(year)
      .then(setDays)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được báo cáo tổng quan'));
  }, [year]);

  useEffect(() => { refetch(); }, [refetch]);

  return { days, error, refetch };
}

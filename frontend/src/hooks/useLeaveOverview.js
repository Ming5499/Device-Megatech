import { useEffect, useState, useCallback } from 'react';
import { getLeaveOverview } from '../api/leaveRequests';

export function useLeaveOverview(year) {
  const [days, setDays] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getLeaveOverview(year)
      .then(setDays)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được báo cáo tổng quan'))
      .finally(() => setLoading(false));
  }, [year]);

  useEffect(() => { refetch(); }, [refetch]);

  return { days, loading, error, refetch };
}

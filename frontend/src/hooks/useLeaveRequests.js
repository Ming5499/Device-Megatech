import { useEffect, useState, useCallback } from 'react';
import { getLeaveRequests } from '../api/leaveRequests';

export function useLeaveRequests(params = {}) {
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const paramsKey = JSON.stringify(params);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getLeaveRequests(params)
      .then(setRequests)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được đơn nghỉ phép'))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [paramsKey]);

  useEffect(() => { refetch(); }, [refetch]);

  return { requests, loading, error, refetch };
}

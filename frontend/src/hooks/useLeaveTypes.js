import { useEffect, useState, useCallback } from 'react';
import { getLeaveTypes } from '../api/leaveTypes';

export function useLeaveTypes() {
  const [leaveTypes, setLeaveTypes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getLeaveTypes()
      .then(setLeaveTypes)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được loại ngày nghỉ'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { refetch(); }, [refetch]);

  return { leaveTypes, loading, error, refetch };
}

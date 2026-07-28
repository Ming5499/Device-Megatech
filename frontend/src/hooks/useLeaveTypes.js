import { useEffect, useState, useCallback } from 'react';
import { getLeaveTypes } from '../api/leaveTypes';

export function useLeaveTypes() {
  const [leaveTypes, setLeaveTypes] = useState([]);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setError(null);
    getLeaveTypes()
      .then(setLeaveTypes)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được loại ngày nghỉ'));
  }, []);

  useEffect(() => { refetch(); }, [refetch]);

  return { leaveTypes, error, refetch };
}

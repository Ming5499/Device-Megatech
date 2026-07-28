import { useEffect, useState, useCallback } from 'react';
import { getLeaveBalance } from '../api/leaveAllocations';

export function useLeaveBalance() {
  const [balance, setBalance] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getLeaveBalance()
      .then(setBalance)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được số dư ngày nghỉ'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { refetch(); }, [refetch]);

  return { balance, loading, error, refetch };
}

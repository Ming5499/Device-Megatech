import { useEffect, useState, useCallback } from 'react';
import { getLeaveBalance } from '../api/leaveAllocations';

export function useLeaveBalance() {
  const [balance, setBalance] = useState([]);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setError(null);
    getLeaveBalance()
      .then(setBalance)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được số dư ngày nghỉ'));
  }, []);

  useEffect(() => { refetch(); }, [refetch]);

  return { balance, error, refetch };
}

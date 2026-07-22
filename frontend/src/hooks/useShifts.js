import { useEffect, useState, useCallback } from 'react';
import { getShifts } from '../api/shifts';

export function useShifts() {
  const [shifts, setShifts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getShifts()
      .then(setShifts)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được ca làm'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { shifts, loading, error, refetch };
}

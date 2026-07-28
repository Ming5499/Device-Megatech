import { useEffect, useState, useCallback } from 'react';
import { getHolidays } from '../api/holidays';

export function useHolidays() {
  const [holidays, setHolidays] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getHolidays()
      .then(setHolidays)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được ngày lễ'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { refetch(); }, [refetch]);

  return { holidays, loading, error, refetch };
}

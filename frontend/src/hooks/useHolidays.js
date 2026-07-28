import { useEffect, useState, useCallback } from 'react';
import { getHolidays } from '../api/holidays';

export function useHolidays() {
  const [holidays, setHolidays] = useState([]);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setError(null);
    getHolidays()
      .then(setHolidays)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được ngày lễ'));
  }, []);

  useEffect(() => { refetch(); }, [refetch]);

  return { holidays, error, refetch };
}

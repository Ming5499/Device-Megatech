import { useEffect, useState, useCallback } from 'react';
import { getOffices } from '../api/offices';

export function useOffices() {
  const [offices, setOffices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getOffices()
      .then(setOffices)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được cơ sở'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { offices, loading, error, refetch };
}

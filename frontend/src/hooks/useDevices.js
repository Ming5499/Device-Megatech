import { useEffect, useState, useCallback } from 'react';
import { getDevices } from '../api/devices';

export function useDevices() {
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getDevices()
      .then(setDevices)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được thiết bị'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { devices, loading, error, refetch };
}

import { useEffect, useState, useCallback } from 'react';
import { getCheckinLocations } from '../api/checkinLocations';

export function useCheckinLocations() {
  const [locations, setLocations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getCheckinLocations()
      .then(setLocations)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được địa điểm'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { locations, loading, error, refetch };
}

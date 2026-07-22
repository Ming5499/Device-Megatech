import { useEffect, useState, useCallback } from 'react';
import { getDepartments } from '../api/departments';

export function useDepartments() {
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getDepartments()
      .then(setDepartments)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được phòng ban'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { departments, loading, error, refetch };
}

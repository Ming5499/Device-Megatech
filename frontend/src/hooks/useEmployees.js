import { useEffect, useState, useCallback } from 'react';
import { getEmployees } from '../api/employees';

export function useEmployees(params, { enabled = true } = {}) {
  const [employees, setEmployees] = useState([]);
  const [meta, setMeta] = useState({ total: 0, page: 1, per_page: 50 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    if (!enabled) return;
    setLoading(true);
    setError(null);
    getEmployees(params)
      .then(({ employees, meta }) => {
        setEmployees(employees);
        setMeta(meta);
      })
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được nhân viên'))
      .finally(() => setLoading(false));
  }, [enabled, params.q, params.dept_id, params.role, params.page]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { employees, meta, loading, error, refetch };
}

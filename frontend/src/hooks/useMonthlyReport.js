import { useEffect, useState, useCallback } from 'react';
import { getMonthlyReport } from '../api/reports';

export function useMonthlyReport(filters) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getMonthlyReport(filters)
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được báo cáo'))
      .finally(() => setLoading(false));
  }, [filters.month, filters.year, filters.start_date, filters.end_date, filters.dept_id, filters.emp_id]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}

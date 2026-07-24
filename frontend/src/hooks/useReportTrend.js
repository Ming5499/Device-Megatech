import { useEffect, useState, useCallback } from 'react';
import { getReportTrend } from '../api/reports';

export function useReportTrend(filters) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getReportTrend(filters)
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được biểu đồ xu hướng'))
      .finally(() => setLoading(false));
  }, [filters.months, filters.dept_id, filters.emp_id]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}

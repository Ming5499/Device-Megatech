import { useEffect, useState, useCallback } from 'react';
import { getOvertimeReport } from '../api/reports';

export function useOvertimeReport(filters) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getOvertimeReport(filters)
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được báo cáo overtime'))
      .finally(() => setLoading(false));
  }, [filters.month, filters.year, filters.start_date, filters.end_date, filters.dept_id, filters.emp_id]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}

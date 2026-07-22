import { useEffect, useState, useCallback } from 'react';
import { getDailyAttendance } from '../api/attendance';

export function useAttendanceDaily(params) {
  const [rows, setRows] = useState([]);
  const [meta, setMeta] = useState({ total: 0, page: 1, per_page: 50 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getDailyAttendance(params)
      .then(({ rows, meta }) => {
        setRows(rows);
        setMeta(meta);
      })
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được chấm công'))
      .finally(() => setLoading(false));
  }, [params.date, params.dept_id, params.shift_id, params.status, params.page]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { rows, meta, loading, error, refetch };
}

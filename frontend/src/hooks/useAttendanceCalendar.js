import { useEffect, useState, useCallback } from 'react';
import { getCalendar } from '../api/attendance';

export function useAttendanceCalendar(month, year, filters) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getCalendar(month, year, filters)
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được lịch chấm công'))
      .finally(() => setLoading(false));
  }, [month, year, filters.dept_id, filters.shift_id, filters.emp_id]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}

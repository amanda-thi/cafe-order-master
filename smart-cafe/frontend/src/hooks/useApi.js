import { useCallback, useEffect, useRef, useState } from 'react';
import { apiRequest } from '../services/apiClient.js';

/**
 * Small fetch hook around apiRequest for staff pages.
 * Pass `path = null` to stay idle (e.g. while a required id is missing).
 * The last request wins: stale responses after a reload are ignored.
 */
export function useApi(path, { auth = true } = {}) {
  const [data, setData] = useState(null);
  const [status, setStatus] = useState(path ? 'loading' : 'idle'); // idle | loading | ready | error
  const [error, setError] = useState(null);
  const requestId = useRef(0);

  const load = useCallback(
    async (options = {}) => {
      const request = ++requestId.current;
      if (!path) {
        setStatus('idle');
        return null;
      }
      if (!options.silent) setStatus('loading');
      setError(null);
      try {
        const result = await apiRequest(path, { auth });
        if (request === requestId.current) {
          setData(result);
          setStatus('ready');
        }
        return result;
      } catch (err) {
        if (request === requestId.current) {
          setError(err);
          setStatus('error');
        }
        return null;
      }
    },
    [path, auth],
  );

  useEffect(() => {
    load();
  }, [load]);

  return { data, status, error, reload: load, setData };
}

/** Extract a user-facing message from an apiRequest error. */
export function errorMessage(err, fallback = 'Terjadi kesalahan. Coba lagi.') {
  return err?.message || fallback;
}

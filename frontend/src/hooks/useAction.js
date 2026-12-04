import { useCallback, useState } from 'react';
import { errorMessage } from '../api/client.js';
import { useToast } from '../context/ToastContext.jsx';
import { useAppData } from '../context/AppDataContext.jsx';

/**
 * Run a write operation (POST/PUT/PATCH/DELETE) with busy state, success/error
 * toasts, and a refresh of the sidebar alert counter (writes can raise alerts).
 */
export function useAction() {
  const { notify } = useToast();
  const { refreshCounts } = useAppData();
  const [busy, setBusy] = useState(false);

  const run = useCallback(async (fn, successMessage) => {
    setBusy(true);
    try {
      const data = await fn();
      if (successMessage) notify.success(typeof successMessage === 'function' ? successMessage(data) : successMessage);
      refreshCounts();
      return { ok: true, data };
    } catch (err) {
      const message = errorMessage(err);
      notify.error(message);
      return { ok: false, error: message };
    } finally {
      setBusy(false);
    }
  }, [notify, refreshCounts]);

  return { run, busy };
}

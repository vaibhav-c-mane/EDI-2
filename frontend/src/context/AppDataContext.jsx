import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../api/endpoints.js';

/** Data shared by every page: dropdown options, hospital list, open-alert counts,
 *  and whether the backend is reachable. */
const AppDataContext = createContext(null);

export function AppDataProvider({ children }) {
  const [options, setOptions] = useState(null);
  const [hospitals, setHospitals] = useState([]);
  const [alertCounts, setAlertCounts] = useState(null);
  const [backendOk, setBackendOk] = useState(null);

  const refreshHospitals = useCallback(async () => {
    try { setHospitals(await api.hospitals.list()); } catch { /* pages show their own errors */ }
  }, []);

  const refreshCounts = useCallback(async () => {
    try {
      setAlertCounts(await api.alerts.counts());
      setBackendOk(true);
    } catch {
      setBackendOk(false);
    }
  }, []);

  const loadAll = useCallback(async () => {
    try {
      const [opts, hosp] = await Promise.all([api.options(), api.hospitals.list()]);
      setOptions(opts);
      setHospitals(hosp);
      setBackendOk(true);
    } catch {
      setBackendOk(false);
    }
    refreshCounts();
  }, [refreshCounts]);

  useEffect(() => {
    loadAll();
    const timer = setInterval(refreshCounts, 30000);
    return () => clearInterval(timer);
  }, [loadAll, refreshCounts]);

  return (
    <AppDataContext.Provider value={{
      options, hospitals, alertCounts, backendOk, refreshHospitals, refreshCounts, retry: loadAll,
    }}>
      {children}
    </AppDataContext.Provider>
  );
}

export function useAppData() {
  return useContext(AppDataContext);
}

import { useCallback, useState } from 'react';
import { Route, Routes } from 'react-router-dom';
import Layout from './components/Layout.jsx';
import Dashboard from './pages/Dashboard.jsx';
import Hospitals from './pages/Hospitals.jsx';
import HospitalDetail from './pages/HospitalDetail.jsx';
import Patients from './pages/Patients.jsx';
import Beds from './pages/Beds.jsx';
import Staff from './pages/Staff.jsx';
import Ambulances from './pages/Ambulances.jsx';
import Resources from './pages/Resources.jsx';
import Allocation from './pages/Allocation.jsx';
import Alerts from './pages/Alerts.jsx';
import Coordination from './pages/Coordination.jsx';
import Reports from './pages/Reports.jsx';
import Prediction from './pages/Prediction.jsx';
import ResearchResults from './pages/ResearchResults.jsx';
import NotFound from './pages/NotFound.jsx';
import Users from './pages/Users.jsx';
import Login from './pages/Login.jsx';
import EnterDoors from './components/EnterDoors.jsx';
import { useAuth } from './context/AuthContext.jsx';
import { AppDataProvider } from './context/AppDataContext.jsx';

export default function App() {
  const { token } = useAuth();
  const [entering, setEntering] = useState(false);
  const done = useCallback(() => setEntering(false), []);
  if (!token) return <Login onEnter={() => setEntering(true)} />;
  return (
    <AppDataProvider>
    {entering && <EnterDoors onDone={done} />}
    <div className={entering ? 'app-enter' : undefined}>
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="hospitals" element={<Hospitals />} />
        <Route path="hospitals/:id" element={<HospitalDetail />} />
        <Route path="patients" element={<Patients />} />
        <Route path="beds" element={<Beds />} />
        <Route path="staff" element={<Staff />} />
        <Route path="ambulances" element={<Ambulances />} />
        <Route path="resources" element={<Resources />} />
        <Route path="allocation" element={<Allocation />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="coordination" element={<Coordination />} />
        <Route path="reports" element={<Reports />} />
        <Route path="prediction" element={<Prediction />} />
        <Route path="research" element={<ResearchResults />} />
        <Route path="users" element={<Users />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
    </div>
    </AppDataProvider>
  );
}

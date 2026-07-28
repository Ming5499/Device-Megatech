import { createBrowserRouter, Navigate } from 'react-router-dom';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Organization from './pages/Organization';
import Employees from './pages/Employees';
import Calendar from './pages/Calendar';
import AttendanceDaily from './pages/AttendanceDaily';
import Leave from './pages/Leave';
import Devices from './pages/Devices';
import Reports from './pages/Reports';
import Settings from './pages/Settings';
import ProtectedRoute from './components/ProtectedRoute';
import AppShell from './components/layout/AppShell';
import RemoteCheckin from './pages/RemoteCheckin';
import Kiosk from './pages/Kiosk';

export const router = createBrowserRouter([
  { path: '/login', element: <Login /> },
  { path: '/kiosk', element: <Kiosk /> },
  {
    element: <ProtectedRoute />,
    children: [
      { path: '/remote-checkin', element: <RemoteCheckin /> },
      {
        element: <AppShell />,
        children: [
          { path: '/', element: <Navigate to="/dashboard" replace /> },
          { path: '/dashboard', element: <Dashboard /> },
          { path: '/organization', element: <Organization /> },
          { path: '/employees', element: <Employees /> },
          { path: '/calendar', element: <Calendar /> },
          { path: '/attendance', element: <AttendanceDaily /> },
          { path: '/leave', element: <Leave /> },
          { path: '/devices', element: <Devices /> },
          { path: '/reports', element: <Reports /> },
          { path: '/settings', element: <Settings /> },
        ],
      },
    ],
  },
]);

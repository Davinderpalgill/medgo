import { Navigate, Route, Routes } from 'react-router-dom'
import { HOME, useAuth } from './auth/AuthContext'
import RequireRole from './auth/RequireRole'
import Layout from './components/Layout'
import AdminDashboard from './pages/AdminDashboard'
import Locations from './pages/Locations'
import Login from './pages/Login'
import ManagerDetail from './pages/ManagerDetail'
import MyPlace from './pages/MyPlace'
import NotificationsPage from './pages/NotificationsPage'
import People from './pages/People'
import SetPassword from './pages/SetPassword'
import TaskChat from './pages/TaskChat'
import TasksShell from './pages/TasksShell'
import TeamDashboard from './pages/TeamDashboard'

function Landing() {
  const { user, loading } = useAuth()
  if (loading) return <div className="splash">Loading…</div>
  return <Navigate to={user ? HOME[user.role] : '/login'} replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/setup" element={<SetPassword />} />
      <Route path="/" element={<Landing />} />

      <Route element={<RequireRole />}>
        <Route element={<Layout />}>
          {/* Admin → place admin → manager → floor staff: each level sees its own part of the hierarchy */}
          <Route element={<RequireRole roles={['admin']} />}>
            <Route path="/admin" element={<AdminDashboard />} />
            <Route path="/locations" element={<Locations />} />
          </Route>
          <Route element={<RequireRole roles={['place_admin']} />}>
            <Route path="/my-place" element={<MyPlace />} />
            <Route path="/my-place/managers/:id" element={<ManagerDetail />} />
          </Route>
          <Route element={<RequireRole roles={['place_admin', 'manager']} />}>
            <Route path="/dashboard" element={<TeamDashboard />} />
          </Route>
          <Route element={<RequireRole roles={['admin', 'place_admin', 'manager']} />}>
            <Route path="/people" element={<People />} />
          </Route>

          {/* Shared by all roles; the API scopes what each role sees */}
          <Route path="/tasks" element={<TasksShell />}>
            <Route path=":id" element={<TaskChat />} />
          </Route>
          <Route path="/notifications" element={<NotificationsPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Landing />} />
    </Routes>
  )
}

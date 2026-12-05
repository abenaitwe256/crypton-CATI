import { BrowserRouter as Router, Routes, Route, NavLink, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "../contexts/AuthContext";
import { Login } from "../pages/Login";
import { Register } from "../pages/Register";
import { Dashboard } from "../pages/Dashboard";
import { Settings } from "../pages/Settings";
import { ExchangeConnections } from "../pages/ExchangeConnections";
import { Notifications } from "../pages/Notifications";
import { Positions } from "../pages/Positions";
import { Signals } from "../pages/Signals";
import { Button } from "../components/Button";

function NavBar() {
  const { user, logout, isAuthenticated } = useAuth();
  return (
    <nav className="bg-gray-900 p-4">
      <div className="max-w-7xl mx-auto flex justify-between items-center">
        <div className="text-xl font-bold text-white">CRYPTON CATI</div>
        <div className="flex gap-4">
          {isAuthenticated ? (
            <>
              <NavLink to="/dashboard" className={({ isActive }) => `px-3 py-2 rounded text-sm font-medium transition-colors ${isActive ? "bg-blue-600 text-white" : "text-gray-300 hover:bg-gray-800"}`}>
                Dashboard
              </NavLink>
              <NavLink to="/positions" className={({ isActive }) => `px-3 py-2 rounded text-sm font-medium transition-colors ${isActive ? "bg-blue-600 text-white" : "text-gray-300 hover:bg-gray-800"}`}>
                Positions
              </NavLink>
              <NavLink to="/signals" className={({ isActive }) => `px-3 py-2 rounded text-sm font-medium transition-colors ${isActive ? "bg-blue-600 text-white" : "text-gray-300 hover:bg-gray-800"}`}>
                Signals
              </NavLink>
              <NavLink to="/notifications" className={({ isActive }) => `px-3 py-2 rounded text-sm font-medium transition-colors ${isActive ? "bg-blue-600 text-white" : "text-gray-300 hover:bg-gray-800"}`}>
                Notifications
              </NavLink>
              <NavLink to="/exchange-connections" className={({ isActive }) => `px-3 py-2 rounded text-sm font-medium transition-colors ${isActive ? "bg-blue-600 text-white" : "text-gray-300 hover:bg-gray-800"}`}>
                Exchange
              </NavLink>
              <NavLink to="/settings" className={({ isActive }) => `px-3 py-2 rounded text-sm font-medium transition-colors ${isActive ? "bg-blue-600 text-white" : "text-gray-300 hover:bg-gray-800"}`}>
                Settings
              </NavLink>
              <Button onClick={logout} variant="danger" className="text-sm px-3 py-2">
                Sign out
              </Button>
            </>
          ) : (
            <>
              <NavLink to="/login" className={({ isActive }) => `px-3 py-2 rounded text-sm font-medium transition-colors ${isActive ? "bg-blue-600 text-white" : "text-gray-300 hover:bg-gray-800"}`}>
                Login
              </NavLink>
              <NavLink to="/register" className={({ isActive }) => `px-3 py-2 rounded text-sm font-medium transition-colors ${isActive ? "bg-blue-600 text-white" : "text-gray-300 hover:bg-gray-800"}`}>
                Register
              </NavLink>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}

function AppRoutes() {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return <div className="p-8">Loading...</div>;
  }

  return (
    <Routes>
      {!isAuthenticated ? (
        <>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/" element={<Navigate to="/login" />} />
        </>
      ) : (
        <>
          <Route path="/" element={<Navigate to="/dashboard" />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/positions" element={<Positions />} />
          <Route path="/signals" element={<Signals />} />
          <Route path="/notifications" element={<Notifications />} />
          <Route path="/exchange-connections" element={<ExchangeConnections />} />
          <Route path="/settings" element={<Settings />} />
        </>
      )}
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Router>
        <NavBar />
        <AppRoutes />
      </Router>
    </AuthProvider>
  );
}

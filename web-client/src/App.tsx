import { BrowserRouter as Router, Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { AuthProvider, useAuth } from "./auth";
import AuthForm from "./components/AuthForm";
import AppLayout from "./components/AppLayout";
import Dashboard from "./pages/Dashboard";
import Upload from "./pages/Upload";
import Analysis from "./pages/Analysis";
import Progress from "./pages/Progress";
import Drills from "./pages/Drills";
import HowItWorks from "./pages/HowItWorks";
import WatchSwims from "./pages/WatchSwims";

function Protected({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}

function AppRoutes() {
  const { user } = useAuth();
  return (
    <AppLayout>
      <Routes>
        <Route path="/" element={user ? <Navigate to="/dashboard" replace /> : <AuthForm />} />
        <Route path="/dashboard" element={<Protected><Dashboard /></Protected>} />
        <Route path="/upload" element={<Protected><Upload /></Protected>} />
        <Route path="/analysis/:videoId" element={<Protected><Analysis /></Protected>} />
        <Route path="/progress" element={<Protected><Progress /></Protected>} />
        <Route path="/drills" element={<Protected><Drills /></Protected>} />
        <Route path="/watch" element={<Protected><WatchSwims /></Protected>} />
        <Route path="/how-it-works" element={<HowItWorks />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <Router>
        <AppRoutes />
      </Router>
    </AuthProvider>
  );
}

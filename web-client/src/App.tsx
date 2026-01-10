import { useState } from "react";
import { BrowserRouter as Router, Routes, Route, Navigate } from "react-router-dom";
import AuthForm from "./components/AuthForm";
import AppLayout from "./components/AppLayout";
import Dashboard from "./pages/Dashboard";
import Upload from "./pages/Upload";
import Progress from "./pages/Progress";
import Drills from "./pages/Drills";
import React, { ReactNode } from "react";

function ProtectedRoute({
  user,
  children,
}: {
  user: any;
  children: ReactNode;   // ✅ instead of JSX.Element
}) {
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

function App() {
  const [user, setUser] = useState<{ name: string; email: string } | null>(null);

  return (
    <Router>
      <AppLayout user={user} setUser={setUser}>
        <Routes>
          {/* Public route */}
          <Route
            path="/"
            element={
              !user ? (
                <AuthForm onAuthSuccess={(name, email) => setUser({ name, email })} />
              ) : (
                <Navigate to="/dashboard" replace />
              )
            }
          />

          {/* Protected routes */}
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute user={user}>
                <Dashboard user={user!} />
              </ProtectedRoute>
            }
          />
          <Route
            path="/upload"
            element={
              <ProtectedRoute user={user}>
                <Upload />
              </ProtectedRoute>
            }
          />
          <Route
            path="/progress"
            element={
              <ProtectedRoute user={user}>
                <Progress />
              </ProtectedRoute>
            }
          />
          <Route
            path="/drills"
            element={
              <ProtectedRoute user={user}>
                <Drills />
              </ProtectedRoute>
            }
          />

          {/* Catch-all */}
          <Route path="*" element={<p>Page not found</p>} />
        </Routes>
      </AppLayout>
    </Router>
  );
}

export default App;

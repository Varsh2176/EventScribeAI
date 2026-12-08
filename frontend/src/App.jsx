import React, { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import Sidebar from "./components/Sidebar";
import TopBar from "./components/TopBar";
import Toast from "./components/Toast";
import LandingPage from "./pages/LandingPage";
import DashboardPage from "./pages/DashboardPage";
import NewEventPage from "./pages/NewEventPage";
import WorkspacePage from "./pages/WorkspacePage";
import TemplateStudioPage from "./pages/TemplateStudioPage";
import ReportEditorPage from "./pages/ReportEditorPage";
import ArchivePage from "./pages/ArchivePage";
import SettingsPage from "./pages/SettingsPage";
import SignInPage from "./pages/SignInPage";
import SignUpPage from "./pages/SignUpPage";
import ProfilePage from "./pages/ProfilePage";
import { api, clearSession, getToken } from "./api/client";

const TITLE_MAP = {
  "/dashboard": "Dashboard",
  "/events/new": "New Event Report",
  "/templates": "Smart Template Studio",
  "/archive": "Report Archive",
  "/settings": "Settings & Usage",
  "/profile": "Profile",
};

function isAuthPath(pathname) {
  return pathname === "/signin" || pathname === "/signup";
}

function isPublicPath(pathname) {
  return pathname === "/" || isAuthPath(pathname);
}

function AppShell() {
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [providerMode, setProviderMode] = useState("mock");
  const [toast, setToast] = useState(null);
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  const notify = (message, type = "success") => {
    setToast({ message, type });
    window.clearTimeout(window.__esToastTimer);
    window.__esToastTimer = window.setTimeout(() => setToast(null), 4200);
  };

  useEffect(() => {
    if (!getToken()) {
      setReady(true);
      return;
    }
    api
      .me()
      .then((res) => setUser(res.user))
      .catch(() => {
        clearSession();
        setUser(null);
      })
      .finally(() => setReady(true));
  }, []);

  useEffect(() => {
    if (!user) return;
    api
      .getSettings()
      .then((res) => setProviderMode(res.llm_provider || "mock"))
      .catch(() => {});
  }, [user]);

  const logout = async () => {
    try {
      await api.logout();
    } catch {
      // The session is cleared locally even if the server is unreachable.
    }
    clearSession();
    setUser(null);
    navigate("/", { replace: true });
  };

  const title =
    TITLE_MAP[location.pathname] ||
    (location.pathname.startsWith("/reports/") ? "Report Editor & Evidence" : "Event Workspace");

  if (!ready) {
    return <div className="page-content"><div className="card">Checking your session...</div></div>;
  }

  if (isPublicPath(location.pathname)) {
    if (user && isAuthPath(location.pathname)) {
      return <Navigate to="/dashboard" replace />;
    }
    return (
      <div className="public-shell">
        <Routes>
          <Route path="/" element={<LandingPage authed={Boolean(user)} onLogout={logout} />} />
          <Route path="/signin" element={<SignInPage notify={notify} onSignedIn={setUser} />} />
          <Route path="/signup" element={<SignUpPage notify={notify} onSignedIn={setUser} />} />
        </Routes>
        <Toast toast={toast} onDismiss={() => setToast(null)} />
      </div>
    );
  }

  if (!user) {
    const next = `${location.pathname}${location.search}`;
    return <Navigate to={`/signin?next=${encodeURIComponent(next)}`} replace />;
  }

  return (
    <div className={`app-shell${location.pathname.startsWith("/reports/") ? " editor-focus" : ""}`}>
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} user={user} onLogout={logout} />
      <div className="main-area">
        <TopBar
          title={title}
          providerMode={providerMode}
          onToggleSidebar={() => setSidebarOpen((o) => !o)}
        />
        <main className="page-content">
          <Routes>
            <Route path="/dashboard" element={<DashboardPage notify={notify} />} />
            <Route path="/events/new" element={<NewEventPage notify={notify} />} />
            <Route path="/events/:eventId" element={<WorkspacePage notify={notify} />} />
            <Route path="/templates" element={<TemplateStudioPage notify={notify} />} />
            <Route path="/reports/:reportId" element={<ReportEditorPage notify={notify} />} />
            <Route path="/archive" element={<ArchivePage notify={notify} />} />
            <Route
              path="/settings"
              element={<SettingsPage notify={notify} onSettingsChanged={setProviderMode} user={user} />}
            />
            <Route path="/profile" element={<ProfilePage user={user} notify={notify} onUserChanged={setUser} />} />
          </Routes>
        </main>
      </div>
      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppShell />
    </BrowserRouter>
  );
}

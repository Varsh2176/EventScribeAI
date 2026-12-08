import React from "react";
import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  PlusCircle,
  Layers,
  History,
  Settings,
  FileText,
  Home,
  LogOut,
  UserRound,
} from "lucide-react";

const NAV_LINKS = [
  { to: "/", label: "Overview", icon: Home, end: true },
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/events/new", label: "New Event Report", icon: PlusCircle },
  { to: "/templates", label: "Template Studio", icon: Layers },
  { to: "/archive", label: "Report Archive", icon: History },
  { to: "/settings", label: "Settings & Usage", icon: Settings },
];

export default function Sidebar({ open, onClose, user, onLogout }) {
  return (
    <aside className={`sidebar ${open ? "open" : ""}`}>
      <div className="sidebar-brand">
        <div className="sidebar-brand-mark">
          <FileText size={18} />
        </div>
        <div className="sidebar-brand-text">
          <h1>EventScribe AI</h1>
          <span>Evidence-Grounded Reports</span>
        </div>
      </div>

      <nav className="sidebar-nav">
        {NAV_LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={onClose}
              className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
            >
              <Icon size={17} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div style={{ marginTop: "auto", display: "flex", flexDirection: "column", gap: 8 }}>
        <NavLink to="/profile" onClick={onClose} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
          <UserRound size={17} />
          <span>{user?.name || "Profile"}</span>
        </NavLink>
        <button
          type="button"
          className="nav-item"
          onClick={() => {
            onClose?.();
            onLogout?.();
          }}
        >
          <LogOut size={17} />
          <span>Log out</span>
        </button>
      <div
        style={{
          padding: "12px",
          borderRadius: 8,
          background: "rgba(255,255,255,0.06)",
          fontSize: 11.5,
          color: "#94a3b8",
        }}
      >
        <div style={{ fontWeight: 600, color: "#e2e8f0", marginBottom: 4 }}>
          No-Fabrication Guarantee
        </div>
        Python computes stats; RAG grounds every paragraph in your uploaded files.
      </div>
      </div>
    </aside>
  );
}

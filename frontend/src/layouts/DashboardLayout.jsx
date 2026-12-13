import React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  Bookmark,
  Bot,
  Briefcase,
  Compass,
  Home,
  LogIn,
  LogOut,
  Search,
  Sliders,
  Sparkles,
  User,
} from "lucide-react";
import { useAuth } from "../hooks/useAuth";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: Home },
  { to: "/assistant", label: "AI Career Assistant", icon: Bot },
  { to: "/search", label: "Semantic Job Search", icon: Search },
  { to: "/recommendations", label: "Recommendations", icon: Sparkles },
  { to: "/profile", label: "Candidate Profile", icon: User },
  { to: "/preferences", label: "Career Preferences", icon: Sliders },
  { to: "/saved-jobs", label: "Saved Jobs", icon: Bookmark },
  { to: "/applications", label: "Application Tracker", icon: Briefcase },
  { to: "/evaluation", label: "Eval & Monitoring", icon: Activity },
];

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/auth");
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div>
          <div className="brand">
            <div className="brand-badge">C</div>
            <div>
              <div>CareerOS AI</div>
              <div style={{ fontSize: "0.72rem", color: "#94a3b8", fontWeight: 400 }}>
                Career Intelligence
              </div>
            </div>
          </div>

          <nav className="nav-group">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
              >
                <Icon size={17} />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div style={{ borderTop: "1px solid rgba(255,255,255,0.1)", paddingTop: "14px" }}>
          {user ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              <div style={{ fontSize: "0.82rem", color: "#cbd5e1", padding: "0 8px" }}>
                <div style={{ fontWeight: 600, color: "#fff" }}>{user.full_name}</div>
                <div style={{ fontSize: "0.75rem", color: "#94a3b8" }}>{user.email}</div>
              </div>
              <button className="btn btn-secondary btn-sm" onClick={handleLogout}>
                <LogOut size={15} />
                Sign Out
              </button>
            </div>
          ) : (
            <NavLink to="/auth" className="nav-link">
              <LogIn size={17} />
              <span>Sign In / Register</span>
            </NavLink>
          )}
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "0.88rem", color: "var(--text-muted)" }}>
            <Compass size={16} color="var(--primary)" />
            <span>Autonomous Career Agent • Hybrid Semantic Retrieval • Grounded RAG</span>
          </div>
          <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
            {!user ? (
              <NavLink to="/auth" className="btn btn-primary btn-sm">
                Sign In / Register
              </NavLink>
            ) : (
              <span className="badge badge-success">Authenticated</span>
            )}
          </div>
        </header>

        <main className="page-container">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

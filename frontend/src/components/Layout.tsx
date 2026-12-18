import { NavLink, Outlet } from "react-router-dom";

import { config } from "@/lib/config";

export function Layout() {
  return (
    <div className="shell">
      <header className="topbar">
        <span className="brand">Mock Sentry</span>
        <span className="org">org: {config.org}</span>
        <nav>
          <NavLink to="/issues" end>
            Issues
          </NavLink>
          <NavLink to="/post-error">Post error</NavLink>
        </nav>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}

import { useEffect, useState } from "react";

import pkg from "../../package.json";
import { BoardIcon, ChartIcon, MenuIcon, UserIcon, WheelIcon } from "./icons";

export const VIEWS = [
  { id: "hr", label: "HR dashboard", icon: BoardIcon },
  { id: "analytics", label: "Analytics", icon: ChartIcon },
  { id: "employee", label: "Employee", icon: UserIcon },
  { id: "driver", label: "Driver", icon: WheelIcon },
] as const;

export type ViewId = (typeof VIEWS)[number]["id"];

const STORAGE_KEY = "shuttle.sidebar.collapsed";

function storedCollapsed(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

/** Collapsible navigation (hamburger), with the app version at the bottom. */
export function Sidebar({ current }: { current: ViewId }) {
  const [collapsed, setCollapsed] = useState(storedCollapsed);

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, collapsed ? "1" : "0");
    } catch {
      // Storage can be unavailable (private mode); the toggle still works.
    }
  }, [collapsed]);

  return (
    <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
      <div className="sidebar-head">
        <button
          className="icon-button"
          onClick={() => setCollapsed((c) => !c)}
          aria-label={collapsed ? "Expand menu" : "Collapse menu"}
          aria-expanded={!collapsed}
        >
          <MenuIcon />
        </button>
        <div className="brand-text">
          <strong>Shuttle Reliability</strong>
          <span>No live tracking</span>
        </div>
      </div>

      <nav aria-label="Views">
        {VIEWS.map(({ id, label, icon: Icon }) => (
          <a
            key={id}
            href={`#${id}`}
            className={id === current ? "active" : undefined}
            title={collapsed ? label : undefined}
            aria-current={id === current ? "page" : undefined}
          >
            <Icon />
            <span className="nav-label">{label}</span>
          </a>
        ))}
      </nav>

      <footer className="sidebar-foot">
        <span className="nav-label">Event-based verification</span>
        <span className="version">v{pkg.version}</span>
      </footer>
    </aside>
  );
}

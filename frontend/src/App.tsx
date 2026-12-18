import { useEffect, useState } from "react";

import { ErrorBanner } from "./components/ui";
import { loadDirectory } from "./lib/directory";
import { useResource } from "./lib/useResource";
import { DriverView } from "./views/DriverView";
import { EmployeeView } from "./views/EmployeeView";
import { HrDashboard } from "./views/HrDashboard";

const TABS = [
  { id: "hr", label: "HR dashboard" },
  { id: "employee", label: "Employee" },
  { id: "driver", label: "Driver" },
] as const;

type Tab = (typeof TABS)[number]["id"];

function tabFromHash(): Tab {
  const hash = window.location.hash.slice(1);
  return TABS.some((t) => t.id === hash) ? (hash as Tab) : "hr";
}

function App() {
  const [tab, setTab] = useState<Tab>(tabFromHash);
  // Routes, schedules, cabs and drivers change rarely: load once per tab switch.
  const directory = useResource(loadDirectory, `directory:${tab}`);

  useEffect(() => {
    const onHash = () => setTab(tabFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo" aria-hidden>
            ⬢
          </span>
          <div>
            <strong>Shuttle Reliability</strong>
            <span className="muted small">Event-based verification · no live tracking</span>
          </div>
        </div>
        <nav className="tabs" aria-label="Views">
          {TABS.map((t) => (
            <a key={t.id} href={`#${t.id}`} className={t.id === tab ? "active" : undefined}>
              {t.label}
            </a>
          ))}
        </nav>
      </header>

      <main className="content">
        <ErrorBanner message={directory.error} />
        {directory.data ? (
          <>
            {tab === "hr" && <HrDashboard directory={directory.data} />}
            {tab === "employee" && <EmployeeView directory={directory.data} />}
            {tab === "driver" && <DriverView directory={directory.data} />}
          </>
        ) : (
          !directory.error && <p className="empty">Loading…</p>
        )}
      </main>
    </div>
  );
}

export default App;

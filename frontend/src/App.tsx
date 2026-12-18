import { useEffect, useState } from "react";

import { DemoBanner, DemoWelcome, IS_DEMO } from "./components/Demo";
import { Sidebar, VIEWS, type ViewId } from "./components/Sidebar";
import { ErrorBanner } from "./components/ui";
import { loadDirectory } from "./lib/directory";
import { useResource } from "./lib/useResource";
import { AnalyticsView } from "./views/AnalyticsView";
import { DriverView } from "./views/DriverView";
import { EmployeeView } from "./views/EmployeeView";
import { HrDashboard } from "./views/HrDashboard";

function viewFromHash(): ViewId {
  const hash = window.location.hash.slice(1);
  return VIEWS.some((v) => v.id === hash) ? (hash as ViewId) : "hr";
}

function App() {
  const [view, setView] = useState<ViewId>(viewFromHash);
  // Routes, schedules, cabs and drivers change rarely: load once per view switch.
  const directory = useResource(loadDirectory, `directory:${view}`);

  useEffect(() => {
    const onHash = () => setView(viewFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  return (
    <div className="app">
      <Sidebar current={view} />
      <main className="content">
        {IS_DEMO && <DemoBanner />}
        {IS_DEMO && <DemoWelcome />}
        <ErrorBanner message={directory.error} />
        {directory.data ? (
          <>
            {view === "hr" && <HrDashboard directory={directory.data} />}
            {view === "analytics" && <AnalyticsView />}
            {view === "employee" && <EmployeeView directory={directory.data} />}
            {view === "driver" && <DriverView directory={directory.data} />}
          </>
        ) : (
          !directory.error && <p className="empty">Loading…</p>
        )}
      </main>
    </div>
  );
}

export default App;

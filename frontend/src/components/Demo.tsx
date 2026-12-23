import { useRef, useState } from "react";

import { useDialog } from "../lib/useDialog";

import { CloseIcon } from "./icons";

export const IS_DEMO = import.meta.env.VITE_DEMO === "1";

const SEEN_KEY = "shuttle.demo.welcomed";

function seen(): boolean {
  try {
    return window.localStorage.getItem(SEEN_KEY) === "1";
  } catch {
    return false;
  }
}

/** Thin strip at the top of every view in the public demo. */
export function DemoBanner() {
  return (
    <div className="demo-banner" role="note">
      <strong>Public demo</strong> · sample data shared by everyone with the link, reset when the
      app has been idle · no real people or vehicles are tracked
    </div>
  );
}

/** First-visit welcome with a short tour; shown once per browser. */
export function DemoWelcome() {
  const [open, setOpen] = useState(() => !seen());

  function close() {
    setOpen(false);
    try {
      window.localStorage.setItem(SEEN_KEY, "1");
    } catch {
      // Private mode: it shows again next time, which is fine.
    }
  }

  if (!open) return null;
  return <WelcomeDialog onClose={close} />;
}

function WelcomeDialog({ onClose: close }: { onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useDialog(ref, close);
  return (
    <>
      <div className="scrim" onClick={close} aria-hidden />
      <div
        ref={ref}
        tabIndex={-1}
        className="welcome"
        role="dialog"
        aria-modal="true"
        aria-labelledby="welcome-title"
      >
        <button className="icon-button welcome-close" onClick={close} aria-label="Close">
          <CloseIcon />
        </button>
        <h2 id="welcome-title">Welcome to the Shuttle Reliability demo</h2>
        <p className="muted">
          A privacy-first platform for office shuttles: drivers record a few key events, the system
          spots late cabs and missed pickups by itself, and employees and HR are kept informed. There
          is no live GPS tracking.
        </p>
        <ol className="tour">
          <li>
            <a href="#driver" onClick={close}>
              <strong>Driver</strong>
            </a>{" "}
            : check in, arrive and depart a trip. Then watch it move on the HR board.
          </li>
          <li>
            <a href="#hr" onClick={close}>
              <strong>HR dashboard</strong>
            </a>{" "}
            : live board with timers. Click a trip for its full timeline.
          </li>
          <li>
            <a href="#employee" onClick={close}>
              <strong>Employee</strong>
            </a>{" "}
            : see your shuttles and report a problem; HR can resolve it.
          </li>
          <li>
            <a href="#analytics" onClick={close}>
              <strong>Analytics</strong>
            </a>{" "}
            : four weeks of on-time and missed-pickup history.
          </li>
        </ol>
        <p className="small muted">
          Everything is sample data, shared with everyone who has the link, and it resets when the
          app has been idle. If it was asleep, the first load takes about a minute.
        </p>
        <button onClick={close}>Start exploring</button>
      </div>
    </>
  );
}

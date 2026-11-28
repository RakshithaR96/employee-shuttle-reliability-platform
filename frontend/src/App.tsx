const features = [
  {
    title: "Scheduled",
    description: "Trips are driven by configured schedules and routes.",
  },
  {
    title: "Verified",
    description: "Location is checked only when a driver records a key event.",
  },
  {
    title: "Observable",
    description: "HR gets reliable trip history and exception signals.",
  },
];

function App() {
  return (
    <main className="shell">
      <section className="hero">
        <p className="eyebrow">Employee Shuttle Reliability Platform</p>
        <h1>Reliable transport, without continuous tracking.</h1>
        <p className="subtitle">
          Privacy-first shuttle scheduling, event-based pickup verification,
          alerts, and operational insights.
        </p>
        <div className="cards">
          {features.map((feature, index) => (
            <article key={feature.title}>
              <span>{String(index + 1).padStart(2, "0")}</span>
              <h2>{feature.title}</h2>
              <p>{feature.description}</p>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}

export default App;

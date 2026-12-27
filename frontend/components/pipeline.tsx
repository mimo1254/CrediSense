export type Step = { title: string; detail: string; state: "done" | "idle" | "warn" };

export function Pipeline({ steps }: { steps: Step[] }) {
  return (
    <ol className="pipeline">
      {steps.map((step) => (
        <li key={step.title} className={step.state}>
          <span aria-hidden="true">
            <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
              {step.state === "done" && <path d="M3 8.5l3.2 3L13 5" />}
              {step.state === "warn" && <path d="M8 3.5v5.5M8 12v.5" />}
              {step.state === "idle" && <circle cx="8" cy="8" r="2" />}
            </svg>
          </span>
          <div>
            <strong>{step.title}</strong>
            <p className="muted">{step.detail}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

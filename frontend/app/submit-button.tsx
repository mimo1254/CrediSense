"use client";

import { useFormStatus } from "react-dom";

export function SubmitButton({ label, pending }: { label: string; pending: string }) {
  const { pending: busy } = useFormStatus();
  return (
    <button className="btn full" disabled={busy} aria-live="polite">
      {busy ? pending : label}
    </button>
  );
}

import Link from "next/link";

/** Onglets par URL : partageables, et sans JavaScript côté client. */
export function Tabs({ base, current, tabs }: { base: string; current: string; tabs: [string, string][] }) {
  return (
    <nav className="tabs" aria-label="Sections du dossier">
      {tabs.map(([key, label]) => (
        <Link key={key} href={`${base}?tab=${key}`} scroll={false} aria-current={key === current ? "page" : undefined}>
          {label}
        </Link>
      ))}
    </nav>
  );
}

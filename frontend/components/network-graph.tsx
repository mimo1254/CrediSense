import type { Network } from "@/lib/dossiers";

/** Dossiers en cercle, une arête par donnée partagée. */
export function NetworkGraph({ groups }: Network) {
  const ids = [...new Set(groups.flatMap((g) => g.applications))].slice(0, 40);
  const point = (id: string) => {
    const angle = (ids.indexOf(id) / ids.length) * 2 * Math.PI - Math.PI / 2;
    return { x: 300 + Math.cos(angle) * 180, y: 230 + Math.sin(angle) * 180, angle };
  };
  return (
    <svg viewBox="0 0 600 460" className="graph" role="img" aria-label={`${ids.length} dossiers reliés`}>
      {groups.flatMap((group, g) =>
        group.applications.slice(1).map((id) => {
          const [a, b] = [group.applications[0], id];
          if (!ids.includes(a) || !ids.includes(b)) return null;
          return <line key={`${g}-${id}`} x1={point(a).x} y1={point(a).y} x2={point(b).x} y2={point(b).y} />;
        }),
      )}
      {ids.map((id) => {
        const { x, y, angle } = point(id);
        const right = Math.cos(angle) >= 0;
        return (
          <a key={id} href={`/applications/${id}`}>
            <circle cx={x} cy={y} r="9" />
            <text x={x + (right ? 15 : -15)} y={y + 4} textAnchor={right ? "start" : "end"}>{id}</text>
          </a>
        );
      })}
    </svg>
  );
}

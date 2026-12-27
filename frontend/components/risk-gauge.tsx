// Demi-cercle 0 à 100 % avec les seuils de décision (40 % : examen, 70 % : refus).
const R = 70;
const ARC = "M 20 90 A 70 70 0 0 1 160 90";

const point = (t: number, radius: number) => ({
  x: 90 - Math.cos(Math.PI * t) * radius,
  y: 90 - Math.sin(Math.PI * t) * radius,
});

export function RiskGauge({ score }: { score: number }) {
  const percent = Math.round(score * 100);
  const tone = score >= 0.7 ? "var(--no-ink)" : score >= 0.4 ? "var(--wait-ink)" : "var(--ok-ink)";
  return (
    <figure className="gauge">
      <svg viewBox="0 0 180 104" role="img" aria-label={`Risque ${percent} sur 100. Examen à partir de 40, refus à partir de 70.`}>
        <path d={ARC} fill="none" stroke="var(--line)" strokeWidth="12" strokeLinecap="round" />
        <path
          className="gauge-value"
          d={ARC} fill="none" stroke={tone} strokeWidth="12" strokeLinecap="round"
          strokeDasharray={Math.PI * R} strokeDashoffset={Math.PI * R * (1 - score)}
        />
        {[0.4, 0.7].map((t) => {
          const from = point(t, R - 9);
          const to = point(t, R + 9);
          return <line key={t} x1={from.x} y1={from.y} x2={to.x} y2={to.y} stroke="var(--muted)" strokeWidth="1.5" />;
        })}
        <text x="90" y="82" textAnchor="middle" fill={tone} className="gauge-number">{percent} %</text>
        <text x="90" y="99" textAnchor="middle" fill="var(--muted)" fontSize="9">risque du modèle</text>
      </svg>
      <figcaption className="muted">Examen à 40 %, refus à 70 %</figcaption>
    </figure>
  );
}

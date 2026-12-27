import Link from "next/link";

const STEPS = [
  ["Le modèle estime le risque", "Un modèle d'apprentissage donne une probabilité de défaut, avec les variables qui ont pesé."],
  ["Les règles de politique vérifient", "Endettement, incidents passés, dossier mince : chaque règle déclenchée affiche la donnée en cause."],
  ["La décision suit des seuils fixes", "Le même dossier donne toujours la même décision. Un modèle de langage local, facultatif, ne fait que rédiger le rapport."],
  ["La fiche de paie peut la remettre en cause", "Le revenu déclaré est confronté au net lu sur le PDF. Le fichier n'est pas conservé."],
];

export default function Landing() {
  return (
    <>
      <section className="hero">
        <div>
          <h1>Chaque décision de crédit montre ses preuves.</h1>
          <p className="lead">
            CrediSense évalue une demande de prêt, compare la fiche de paie au revenu déclaré et
            explique ce qui l&apos;a fait basculer.
          </p>
          <div className="actions">
            <Link href="/applications" className="btn">Ouvrir l&apos;outil analyste</Link>
            <a href="#fonctionnement" className="btn ghost">Voir comment ça marche</a>
          </div>
        </div>
        <div className="stage">
          <article className="card" aria-label="Exemple fictif de dossier">
            <div className="row">
              <h2>Dossier d&apos;exemple (fictif)</h2>
              <span className="flip">
                <span className="badge approved before" aria-hidden="true">Approuvée</span>
                <span className="badge manual_review after">Examen manuel</span>
              </span>
            </div>
            <div className="compare">
              <div><strong>5 000 DT</strong><span>revenu déclaré</span></div>
              <div className="flag"><strong>2 800 DT</strong><span>net lu sur la fiche de paie</span></div>
            </div>
            <p>
              Le revenu déclaré dépasse la fiche de paie de plus de 10 %. Le dossier passe en
              examen manuel : un document ne provoque jamais un refus automatique.
            </p>
          </article>
        </div>
      </section>

      <section id="fonctionnement" style={{ scrollMarginTop: "6rem" }}>
        <h2>Ce qui se passe entre la demande et la décision</h2>
        <ol className="flow">
          {STEPS.map(([title, text]) => (
            <li key={title}><h3>{title}</h3><p>{text}</p></li>
          ))}
        </ol>
      </section>

      <section className="band">
        <h2>Un projet de démonstration</h2>
        <p>
          Le modèle est entraîné sur des données synthétiques. Il illustre une architecture
          explicable et ne doit pas servir à décider pour de vraies personnes.
        </p>
        <Link href="/login" className="btn">Essayer avec un token de démo</Link>
      </section>
    </>
  );
}

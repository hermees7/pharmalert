import Link from "next/link";

import { Logo } from "@/components/Logo";
import { STATUSES } from "@/components/StatusBadge";

const FEATURES = [
  {
    title: "Ajout en quelques secondes",
    text: "Recherchez par nom, code CIP ou EAN-13, ou scannez la boîte avec votre smartphone. Les informations viennent de la base publique des médicaments.",
  },
  {
    title: "Surveillance automatique",
    text: "Vos grossistes sont interrogés toutes les 2 heures par défaut, chacun indépendamment, dans le respect de leurs conditions d'accès.",
  },
  {
    title: "Email au retour en stock",
    text: "Dès qu'un médicament redevient commandable, vous recevez un email avec le grossiste, le statut et l'heure. Une seule alerte par retour.",
  },
  {
    title: "Historique complet",
    text: "Chaque vérification est enregistrée : date, grossiste, statut, quantité si elle est connue, date de retour en stock.",
  },
];

export default function Home() {
  return (
    <div className="flex flex-1 flex-col bg-white">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-4 py-4">
        <Logo />
        <div className="flex gap-2">
          <Link href="/connexion" className="btn-secondary">
            Connexion
          </Link>
          <Link href="/inscription" className="btn-primary">
            Créer un compte
          </Link>
        </div>
      </header>

      <section className="bg-gradient-to-b from-blue-50 to-white">
        <div className="mx-auto max-w-6xl px-4 py-16 md:py-24">
          <h1 className="max-w-3xl text-4xl font-bold tracking-tight text-slate-900 md:text-5xl">
            Soyez prévenu dès qu&apos;un médicament en rupture revient chez vos grossistes.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-slate-600">
            PharmAlerte surveille pour votre officine la disponibilité des médicaments introuvables chez les
            grossistes-répartiteurs et vous envoie un email dès qu&apos;ils redeviennent commandables.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/inscription" className="btn-primary px-6 py-3 text-base">
              Commencer gratuitement
            </Link>
            <Link href="/connexion" className="btn-secondary px-6 py-3 text-base">
              J&apos;ai déjà un compte
            </Link>
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-4 px-4 py-12 sm:grid-cols-2 lg:grid-cols-4">
        {FEATURES.map((f) => (
          <div key={f.title} className="card p-5">
            <h2 className="font-semibold text-slate-900">{f.title}</h2>
            <p className="mt-2 text-sm text-slate-600">{f.text}</p>
          </div>
        ))}
      </section>

      <section className="mx-auto max-w-6xl px-4 pb-12">
        <div className="card p-6">
          <h2 className="font-semibold text-slate-900">Des statuts lisibles d&apos;un coup d&apos;œil</h2>
          <div className="mt-4 flex flex-wrap gap-3">
            {Object.entries(STATUSES).map(([key, s]) => (
              <span key={key} className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-medium ring-1 ring-inset ${s.badge}`}>
                <span className={`h-2.5 w-2.5 rounded-full ${s.dot}`} />
                {s.label}
              </span>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 pb-16">
        <div className="rounded-xl border border-blue-100 bg-blue-50 p-6 text-sm text-slate-700">
          <h2 className="font-semibold text-slate-900">Grossistes pris en charge</h2>
          <p className="mt-2">
            La CERP Rouen sera le premier grossiste connecté, dès qu&apos;elle aura autorisé un canal d&apos;accès
            (PharmaML, API ou automatisation autorisée). OCP, Alliance Healthcare et d&apos;autres suivront. PharmAlerte
            n&apos;utilise que des accès autorisés par les grossistes et ne contourne jamais leurs mesures de sécurité.
            En attendant, un grossiste de démonstration, aux statuts fictifs et clairement signalés, permet de
            découvrir le service.
          </p>
        </div>
      </section>

      <footer className="mt-auto border-t border-slate-100 py-6 text-center text-xs text-slate-500">
        Données médicaments : Base de données publique des médicaments (ANSM, HAS, Assurance maladie), Licence ouverte.
      </footer>
    </div>
  );
}

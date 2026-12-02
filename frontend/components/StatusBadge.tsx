export const STATUSES: Record<string, { label: string; dot: string; badge: string }> = {
  disponible: { label: "Disponible", dot: "bg-green-500", badge: "bg-green-50 text-green-800 ring-green-200" },
  stock_limite: { label: "Stock limité", dot: "bg-orange-500", badge: "bg-orange-50 text-orange-800 ring-orange-200" },
  rupture: { label: "En rupture", dot: "bg-red-600", badge: "bg-red-50 text-red-800 ring-red-200" },
  manque_magasin: { label: "Manque magasin", dot: "bg-yellow-400", badge: "bg-yellow-50 text-yellow-800 ring-yellow-200" },
  ne_se_fait_plus: { label: "Ne se fait plus", dot: "bg-slate-900", badge: "bg-slate-100 text-slate-800 ring-slate-300" },
  a_confirmer: { label: "À confirmer", dot: "bg-blue-500", badge: "bg-blue-50 text-blue-800 ring-blue-200" },
  non_reference: { label: "Non référencé", dot: "bg-white ring-1 ring-slate-400", badge: "bg-white text-slate-600 ring-slate-300" },
};

export function StatusBadge({ status, demo = false }: { status: string | null; demo?: boolean }) {
  const s = status ? STATUSES[status] : null;
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset ${
          s ? s.badge : "bg-slate-50 text-slate-500 ring-slate-200"
        }`}
      >
        <span className={`h-2 w-2 rounded-full ${s ? s.dot : "bg-slate-300"}`} />
        {s ? s.label : "Pas encore vérifié"}
      </span>
      {demo && <DemoTag />}
    </span>
  );
}

export function DemoTag() {
  return (
    <span
      title="Statut fictif produit par le grossiste de démonstration"
      className="rounded border border-amber-300 bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold tracking-wide text-amber-900"
    >
      DÉMO
    </span>
  );
}

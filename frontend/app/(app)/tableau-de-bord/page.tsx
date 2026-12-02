"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { DemoTag, StatusBadge } from "@/components/StatusBadge";
import { api, del, formatDate, patch, post, type Dashboard, type Watch, type Wholesaler } from "@/lib/api";

type Filter = "" | "available" | "unavailable" | "uncertain" | "unknown";
type Sort = "name" | "last_checked_desc" | "last_checked_asc";

function StatCard({ label, value, tone = "slate" }: { label: string; value: string | number; tone?: string }) {
  const tones: Record<string, string> = {
    slate: "text-slate-900",
    green: "text-green-700",
    red: "text-red-700",
    blue: "text-blue-700",
  };
  return (
    <div className="card p-4">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`mt-1 text-2xl font-bold ${tones[tone]}`}>{value}</div>
    </div>
  );
}

export default function DashboardPage() {
  const [stats, setStats] = useState<Dashboard | null>(null);
  const [watches, setWatches] = useState<Watch[]>([]);
  const [wholesalers, setWholesalers] = useState<Wholesaler[]>([]);
  const [wholesaler, setWholesaler] = useState("");
  const [availability, setAvailability] = useState<Filter>("");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<Sort>("name");
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const params = new URLSearchParams({ sort });
    if (wholesaler) params.set("wholesaler", wholesaler);
    if (availability) params.set("availability", availability);
    if (query.trim().length >= 2) params.set("q", query.trim());
    const [s, w] = await Promise.all([api<Dashboard>("/dashboard"), api<Watch[]>(`/watches?${params}`)]);
    setStats(s);
    setWatches(w);
  }, [wholesaler, availability, query, sort]);

  useEffect(() => {
    api<Wholesaler[]>("/wholesalers").then(setWholesalers);
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => load().catch((e) => setError(e.message)), 200);
    return () => clearTimeout(timer);
  }, [load]);

  // Regroupe les surveillances par médicament pour comparer les grossistes.
  const groups = useMemo(() => {
    const map = new Map<number, Watch[]>();
    for (const w of watches) map.set(w.medication.id, [...(map.get(w.medication.id) ?? []), w]);
    return [...map.values()];
  }, [watches]);

  async function run(id: number, action: () => Promise<unknown>) {
    setBusy(id);
    setError(null);
    try {
      await action();
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Tableau de bord</h1>
          <p className="text-sm text-slate-500">Dernière synchronisation : {formatDate(stats?.last_sync_at ?? null)}</p>
        </div>
        <Link href="/medicaments/ajouter" className="btn-primary">+ Ajouter un médicament</Link>
      </div>

      {stats && stats.demo_watches > 0 && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          <DemoTag />
          <p>
            {stats.demo_watches} surveillance(s) utilisent le <strong>grossiste de démonstration</strong>. Leurs statuts
            sont <strong>fictifs</strong> : ne les utilisez pas pour passer commande.
          </p>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <StatCard label="Médicaments surveillés" value={stats?.total_watched_medications ?? "—"} />
        <StatCard label="Disponibles" value={stats?.available ?? "—"} tone="green" />
        <StatCard label="Toujours indisponibles" value={stats?.unavailable ?? "—"} tone="red" />
        <StatCard label="À confirmer" value={stats?.uncertain ?? "—"} tone="blue" />
        <StatCard label="Changements (24 h)" value={stats?.recently_changed ?? "—"} />
      </div>

      <div className="card p-4">
        <div className="grid gap-3 md:grid-cols-4">
          <input
            className="input"
            placeholder="Rechercher (nom ou CIP)"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Rechercher un médicament surveillé"
          />
          <select className="input" value={wholesaler} onChange={(e) => setWholesaler(e.target.value)} aria-label="Filtrer par grossiste">
            <option value="">Tous les grossistes</option>
            {wholesalers.map((w) => (
              <option key={w.code} value={w.code}>{w.name}</option>
            ))}
          </select>
          <select className="input" value={availability} onChange={(e) => setAvailability(e.target.value as Filter)} aria-label="Filtrer par disponibilité">
            <option value="">Toutes les disponibilités</option>
            <option value="available">Disponibles (dont stock limité)</option>
            <option value="unavailable">Indisponibles</option>
            <option value="uncertain">À confirmer</option>
            <option value="unknown">Pas encore vérifiés</option>
          </select>
          <select className="input" value={sort} onChange={(e) => setSort(e.target.value as Sort)} aria-label="Trier">
            <option value="name">Trier par nom</option>
            <option value="last_checked_desc">Dernière vérification (récente d&apos;abord)</option>
            <option value="last_checked_asc">Dernière vérification (ancienne d&apos;abord)</option>
          </select>
        </div>
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      {groups.length === 0 ? (
        <div className="card p-10 text-center text-sm text-slate-500">
          Aucun médicament surveillé pour l&apos;instant.{" "}
          <Link href="/medicaments/ajouter" className="font-medium text-blue-700 hover:underline">Ajoutez-en un</Link>.
        </div>
      ) : (
        <div className="space-y-3">
          {groups.map((group) => {
            const med = group[0].medication;
            return (
              <div key={med.id} className="card overflow-hidden">
                <div className="border-b border-slate-100 bg-slate-50/60 px-4 py-3">
                  <div className="font-semibold text-slate-900">{med.name}</div>
                  <div className="text-xs text-slate-500">
                    {med.presentation} · CIP13 {med.cip13}
                    {med.cip7 && ` · CIP7 ${med.cip7}`}
                    {med.ansm_status && <span className="ml-2 rounded bg-red-50 px-1.5 py-0.5 text-red-700">ANSM : {med.ansm_status}</span>}
                  </div>
                </div>
                <div className="divide-y divide-slate-100">
                  {group.map((w) => {
                    const enabled = wholesalers.find((x) => x.code === w.wholesaler_code)?.enabled ?? true;
                    return (
                    <div key={w.id} className="grid items-center gap-2 px-4 py-3 text-sm md:grid-cols-[1.3fr_1.4fr_1.2fr_auto]">
                      <div className="font-medium text-slate-700">{w.wholesaler_name}</div>
                      <div>
                        {enabled ? (
                          <StatusBadge status={w.current_status} demo={w.is_demo} />
                        ) : (
                          <span className="text-xs text-slate-500">En attente de l&apos;autorisation du grossiste</span>
                        )}
                        {w.previous_status && w.current_status !== w.previous_status && (
                          <div className="mt-1 text-xs text-slate-500">
                            avant : <StatusBadgeText status={w.previous_status} /> · depuis {formatDate(w.current_status_since)}
                          </div>
                        )}
                        {w.last_error && <div className="mt-1 text-xs text-blue-800">{w.last_error}</div>}
                      </div>
                      <div className="text-xs text-slate-500">
                        Vérifié : {formatDate(w.last_checked_at)}
                        <br />
                        {formatInterval(w.check_interval_minutes === 0 ? 0 : w.effective_interval_minutes)}
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <label className="flex items-center gap-1.5 text-xs text-slate-600">
                          <input
                            type="checkbox"
                            className="h-4 w-4 accent-blue-600"
                            checked={w.notifications_enabled}
                            disabled={busy === w.id}
                            onChange={(e) => run(w.id, () => patch(`/watches/${w.id}`, { notifications_enabled: e.target.checked }))}
                          />
                          Alertes
                        </label>
                        {enabled && (
                          <button className="btn-secondary px-2.5 py-1 text-xs" disabled={busy === w.id} onClick={() => run(w.id, () => post(`/watches/${w.id}/check`))}>
                            Vérifier
                          </button>
                        )}
                        <Link href={`/medicaments/${w.id}`} className="btn-secondary px-2.5 py-1 text-xs">Historique</Link>
                        <button
                          className="btn-danger px-2.5 py-1 text-xs"
                          disabled={busy === w.id}
                          onClick={() => confirmDelete(w) && run(w.id, () => del(`/watches/${w.id}`))}
                        >
                          Retirer
                        </button>
                      </div>
                    </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function formatInterval(minutes: number) {
  if (minutes === 0) return "Vérification manuelle";
  if (minutes < 60) return `Toutes les ${minutes} min`;
  return minutes === 60 ? "Toutes les heures" : `Toutes les ${minutes / 60} h`;
}

function confirmDelete(w: Watch) {
  return window.confirm(`Arrêter la surveillance de ${w.medication.name} chez ${w.wholesaler_name} ?`);
}

function StatusBadgeText({ status }: { status: string }) {
  const labels: Record<string, string> = {
    disponible: "Disponible",
    stock_limite: "Stock limité",
    rupture: "En rupture",
    manque_magasin: "Manque magasin",
    ne_se_fait_plus: "Ne se fait plus",
    a_confirmer: "À confirmer",
    non_reference: "Non référencé",
  };
  return <>{labels[status] ?? status}</>;
}

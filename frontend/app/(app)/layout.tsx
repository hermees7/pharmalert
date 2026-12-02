import { Suspense } from "react";

import { AppShell } from "@/components/AppShell";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  // L'espace connecté dépend de la session et de l'URL : il est rendu côté navigateur.
  return (
    <Suspense fallback={<div className="flex flex-1 items-center justify-center text-sm text-slate-500">Chargement…</div>}>
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}

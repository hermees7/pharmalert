"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";

import { api, ApiError, post, type User } from "@/lib/api";
import { Logo } from "@/components/Logo";

const UserContext = createContext<{ user: User; setUser: (u: User) => void } | null>(null);

export function useUser() {
  const ctx = useContext(UserContext);
  if (!ctx) throw new Error("useUser doit être utilisé dans AppShell");
  return ctx;
}

const NAV = [
  { href: "/tableau-de-bord", label: "Tableau de bord" },
  { href: "/medicaments/ajouter", label: "Ajouter" },
  { href: "/grossistes", label: "Grossistes" },
  { href: "/profil", label: "Profil" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<User | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    api<User>("/auth/me")
      .then(setUser)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 401) router.replace("/connexion");
      });
  }, [router]);

  async function logout() {
    await post("/auth/logout");
    router.replace("/connexion");
  }

  if (!user) {
    return <div className="flex flex-1 items-center justify-center text-sm text-slate-500">Chargement…</div>;
  }

  return (
    <UserContext.Provider value={{ user, setUser }}>
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <Link href="/tableau-de-bord" className="flex items-center gap-2">
            <Logo />
          </Link>
          <nav className="hidden items-center gap-1 md:flex">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-lg px-3 py-2 text-sm font-medium ${
                  pathname.startsWith(item.href) ? "bg-blue-50 text-blue-700" : "text-slate-600 hover:bg-slate-50"
                }`}
              >
                {item.label}
              </Link>
            ))}
            <button onClick={logout} className="ml-2 rounded-lg px-3 py-2 text-sm text-slate-500 hover:bg-slate-50">
              Déconnexion
            </button>
          </nav>
          <button
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm md:hidden"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-expanded={menuOpen}
          >
            Menu
          </button>
        </div>
        {menuOpen && (
          <nav className="border-t border-slate-100 px-4 py-2 md:hidden">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMenuOpen(false)}
                className="block rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                {item.label}
              </Link>
            ))}
            <button onClick={logout} className="block w-full rounded-lg px-3 py-2 text-left text-sm text-slate-500">
              Déconnexion
            </button>
          </nav>
        )}
      </header>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">{children}</main>
    </UserContext.Provider>
  );
}

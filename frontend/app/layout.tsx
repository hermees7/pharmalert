import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PharmAlerte – Alertes de retour en stock des médicaments",
  description:
    "Surveillez automatiquement la disponibilité des médicaments en rupture chez vos grossistes-répartiteurs et recevez un email dès leur retour en stock.",
};

export const viewport: Viewport = {
  themeColor: "#2563eb",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" className="h-full antialiased">
      <body className="flex min-h-full flex-col font-sans">{children}</body>
    </html>
  );
}

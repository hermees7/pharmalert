import Link from "next/link";

import { Logo } from "@/components/Logo";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center bg-gradient-to-b from-blue-50 to-white px-4 py-10">
      <Link href="/" className="mb-6">
        <Logo size="lg" />
      </Link>
      <div className="card w-full max-w-md p-6">{children}</div>
    </div>
  );
}

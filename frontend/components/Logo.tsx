export function Logo({ size = "md" }: { size?: "md" | "lg" }) {
  return (
    <span className="flex items-center gap-2">
      <span
        className={`flex items-center justify-center rounded-lg bg-blue-600 font-bold text-white ${
          size === "lg" ? "h-10 w-10 text-lg" : "h-8 w-8 text-sm"
        }`}
        aria-hidden
      >
        +
      </span>
      <span className={`font-bold tracking-tight text-slate-900 ${size === "lg" ? "text-2xl" : "text-lg"}`}>
        Pharm<span className="text-blue-600">Alerte</span>
      </span>
    </span>
  );
}

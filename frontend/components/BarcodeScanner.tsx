"use client";

import { useEffect, useRef, useState } from "react";

/**
 * Lecture d'un code-barres EAN-13 ou d'un DataMatrix avec la caméra (smartphone, tablette).
 * Le décodage se fait entièrement dans le navigateur : aucune image n'est envoyée au serveur.
 */
export function BarcodeScanner({ onResult, onClose }: { onResult: (code: string) => void; onClose: () => void }) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let stop: (() => void) | undefined;
    let cancelled = false;

    (async () => {
      try {
        const { BrowserMultiFormatReader } = await import("@zxing/browser");
        const { BarcodeFormat, DecodeHintType } = await import("@zxing/library");
        const hints = new Map();
        hints.set(DecodeHintType.POSSIBLE_FORMATS, [BarcodeFormat.EAN_13, BarcodeFormat.DATA_MATRIX, BarcodeFormat.CODE_128]);
        const reader = new BrowserMultiFormatReader(hints);
        if (cancelled || !videoRef.current) return;
        const controls = await reader.decodeFromConstraints(
          { video: { facingMode: { ideal: "environment" } } },
          videoRef.current,
          (result) => {
            if (result) {
              controls.stop();
              // Les DataMatrix GS1 peuvent contenir des séparateurs invisibles (FNC1).
              onResult(result.getText().replace(/[\u001d\s]/g, ""));
            }
          },
        );
        stop = () => controls.stop();
      } catch {
        setError("Impossible d'accéder à la caméra. Autorisez l'accès ou saisissez le code manuellement.");
      }
    })();

    return () => {
      cancelled = true;
      stop?.();
    };
  }, [onResult]);

  return (
    <div className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-slate-900/80 p-4">
      <div className="w-full max-w-md overflow-hidden rounded-xl bg-white">
        <div className="flex items-center justify-between border-b px-4 py-3">
          <span className="font-semibold">Scanner la boîte</span>
          <button onClick={onClose} className="text-sm text-slate-500 hover:text-slate-800">Fermer</button>
        </div>
        {error ? (
          <p className="p-4 text-sm text-red-700">{error}</p>
        ) : (
          <div className="relative bg-black">
            <video ref={videoRef} className="aspect-[4/3] w-full object-cover" muted playsInline />
            <div className="pointer-events-none absolute inset-x-10 top-1/2 h-0.5 -translate-y-1/2 bg-red-500/80" />
          </div>
        )}
        <p className="px-4 py-3 text-xs text-slate-500">Visez le code-barres (EAN-13) ou le DataMatrix de la boîte.</p>
      </div>
    </div>
  );
}

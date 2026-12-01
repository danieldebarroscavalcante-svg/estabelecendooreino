"use client";

import jsQR from "jsqr";
import { useEffect, useRef, useState } from "react";

/**
 * Camera QR reader. Decodes frames in the browser (works on iPhone too, where the native
 * BarcodeDetector is missing) and ignores the same code for a few seconds after reading it.
 */
export function QrScanner({ onCode, paused }: { onCode: (code: string) => void; paused: boolean }) {
  const video = useRef<HTMLVideoElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const last = useRef<{ code: string; at: number } | null>(null);
  const handler = useRef(onCode);
  const pausedRef = useRef(paused);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    handler.current = onCode;
    pausedRef.current = paused;
  }, [onCode, paused]);

  useEffect(() => {
    let stream: MediaStream | null = null;
    let timer: number | undefined;
    let stopped = false;

    async function start() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
      } catch {
        setError("A câmera não foi liberada. Permita o acesso à câmera para este site ou use a busca por nome.");
        return;
      }
      if (stopped || !video.current) return;
      video.current.srcObject = stream;
      await video.current.play().catch(() => undefined);
      tick();
    }

    function tick() {
      if (stopped) return;
      const v = video.current;
      const c = canvas.current;
      if (v && c && v.readyState >= 2 && !pausedRef.current) {
        const size = Math.min(v.videoWidth, v.videoHeight);
        const scale = Math.min(1, 640 / size);
        c.width = Math.round(size * scale);
        c.height = Math.round(size * scale);
        const ctx = c.getContext("2d", { willReadFrequently: true });
        if (ctx) {
          ctx.drawImage(v, (v.videoWidth - size) / 2, (v.videoHeight - size) / 2, size, size, 0, 0, c.width, c.height);
          const found = jsQR(ctx.getImageData(0, 0, c.width, c.height).data, c.width, c.height, { inversionAttempts: "dontInvert" });
          const now = Date.now();
          if (found?.data && !(last.current && last.current.code === found.data && now - last.current.at < 4000)) {
            last.current = { code: found.data, at: now };
            handler.current(found.data);
          }
        }
      }
      timer = window.setTimeout(tick, 120);
    }

    start();
    return () => {
      stopped = true;
      if (timer) window.clearTimeout(timer);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  if (error) return <p className="rounded-control bg-fill p-4 footnote text-text-secondary">{error}</p>;
  return (
    <div className="relative aspect-square w-full overflow-hidden rounded-card bg-black">
      <video ref={video} playsInline muted className="h-full w-full object-cover" />
      <canvas ref={canvas} className="hidden" />
      <div className="pointer-events-none absolute inset-[18%] rounded-[20px] border-4 border-white/80" aria-hidden="true" />
    </div>
  );
}

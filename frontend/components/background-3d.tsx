"use client";

import { useEffect, useRef } from "react";

// Sphère de « dossiers » reliés, en perspective. De temps en temps, l'un d'eux passe en examen.
const COUNT = 170;
const LINK = 0.36; // distance maximale entre deux points reliés, sphère de rayon 1
const FLAG_MS = 2600;
const CAMERA = 3;

// Répartition régulière sur la sphère (spirale de Fibonacci), sans hasard.
const POINTS = Array.from({ length: COUNT }, (_, i) => {
  const y = 1 - (2 * (i + 0.5)) / COUNT;
  const r = Math.sqrt(1 - y * y);
  const a = i * Math.PI * (3 - Math.sqrt(5));
  return [Math.cos(a) * r, y, Math.sin(a) * r] as const;
});

const LINKS = POINTS.flatMap((p, i) =>
  POINTS.slice(i + 1).flatMap((q, j) =>
    Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]) < LINK ? [[i, i + 1 + j] as const] : [],
  ),
);

export function Background3D() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current!;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    const pointer = { x: 0, y: 0 };
    const tilt = { x: 0, y: 0 };
    let frame = 0;

    function resize() {
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = canvas.clientWidth * ratio;
      canvas.height = canvas.clientHeight * ratio;
      ctx!.setTransform(ratio, 0, 0, ratio, 0, 0);
      if (still.matches) draw(0);
    }

    function draw(now: number) {
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      const narrow = width < 640;
      const radius = Math.min(width, height) * (narrow ? 0.55 : 0.46);
      const cx = width * (narrow ? 0.5 : 0.74);
      const cy = height * 0.48;
      tilt.x += (pointer.x - tilt.x) * 0.04;
      tilt.y += (pointer.y - tilt.y) * 0.04;
      const yaw = now * 0.00009 + tilt.x * 0.6;
      const pitch = 0.35 + tilt.y * 0.4;
      const flagged = Math.floor(now / FLAG_MS) * 67 % COUNT;
      const age = (now % FLAG_MS) / FLAG_MS;

      const projected = POINTS.map(([x, y, z]) => {
        const x1 = x * Math.cos(yaw) + z * Math.sin(yaw);
        const z1 = z * Math.cos(yaw) - x * Math.sin(yaw);
        const y1 = y * Math.cos(pitch) - z1 * Math.sin(pitch);
        const z2 = y * Math.sin(pitch) + z1 * Math.cos(pitch);
        const scale = CAMERA / (CAMERA - z2);
        return { x: cx + x1 * radius * scale, y: cy + y1 * radius * scale, depth: (z2 + 1) / 2, scale };
      });

      ctx!.clearRect(0, 0, width, height);
      ctx!.lineWidth = 1;
      for (const [i, j] of LINKS) {
        const a = projected[i];
        const b = projected[j];
        const hot = i === flagged || j === flagged;
        ctx!.strokeStyle = hot
          ? `rgba(251, 207, 77, ${0.7 * (1 - age)})`
          : `rgba(45, 212, 167, ${0.04 + 0.2 * ((a.depth + b.depth) / 2) ** 2})`;
        ctx!.beginPath();
        ctx!.moveTo(a.x, a.y);
        ctx!.lineTo(b.x, b.y);
        ctx!.stroke();
      }
      projected.forEach((p, i) => {
        ctx!.fillStyle = i === flagged ? "#fbcf4d" : `rgba(201, 242, 107, ${0.15 + 0.6 * p.depth})`;
        ctx!.beginPath();
        ctx!.arc(p.x, p.y, (i === flagged ? 3.5 : 1.7) * p.scale, 0, Math.PI * 2);
        ctx!.fill();
      });
      const halo = projected[flagged];
      ctx!.strokeStyle = `rgba(251, 207, 77, ${0.8 * (1 - age)})`;
      ctx!.beginPath();
      ctx!.arc(halo.x, halo.y, 6 + age * 26, 0, Math.PI * 2);
      ctx!.stroke();
    }

    function loop(now: number) {
      draw(now);
      frame = requestAnimationFrame(loop);
    }

    // Suit la préférence « réduire les animations », même si elle change en cours de route.
    function start() {
      cancelAnimationFrame(frame);
      if (still.matches) draw(0);
      else frame = requestAnimationFrame(loop);
    }

    function move(event: PointerEvent) {
      pointer.x = event.clientX / window.innerWidth - 0.5;
      pointer.y = event.clientY / window.innerHeight - 0.5;
    }

    resize();
    start();
    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", move);
    still.addEventListener("change", start);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", move);
      still.removeEventListener("change", start);
    };
  }, []);

  return <canvas ref={ref} className="bg3d" aria-hidden="true" />;
}

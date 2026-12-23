import { useEffect, useRef } from 'react';

interface WaveDividerProps {
  direction?: 'light-to-dark' | 'dark-to-light';
}

export function WaveDivider({ direction = 'light-to-dark' }: WaveDividerProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let rafId = 0;
    let isVisible = true;
    let width = 0;
    let height = 0;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = Math.max(320, rect.width);
      height = Math.max(80, rect.height);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const drawFrame = (timeSec: number) => {
      ctx.clearRect(0, 0, width, height);

      const layers =
        direction === 'light-to-dark'
          ? [
              { color: 'rgba(54, 54, 54, 0.55)', baseOffset: 0.42, amp: 24, phase: 0 },
              { color: '#1A1A1A', baseOffset: 0.58, amp: 26, phase: 1.35 },
            ]
          : [
              { color: 'rgba(54, 54, 54, 0.65)', baseOffset: 0.42, amp: 20, phase: 0.4 },
              { color: '#F2F2F2', baseOffset: 0.60, amp: 22, phase: 1.7 },
            ];

      const segments = Math.max(8, Math.ceil((width / 1400) * 12));

      layers.forEach((layer, layerIdx) => {
        const pts: Array<{ x: number; y: number }> = [];
        for (let i = 0; i <= segments; i++) {
          const x = (i / segments) * width;
          const wave =
            layer.amp *
            Math.sin(timeSec * 1.15 + i * 0.85 - layer.phase) *
            (0.78 + 0.22 * Math.cos(timeSec * 0.55 + i * 0.4));
          const y = height * layer.baseOffset + wave + layerIdx * 8;
          pts.push({ x, y });
        }

        ctx.beginPath();
        ctx.moveTo(0, height + 2);
        ctx.lineTo(pts[0].x, pts[0].y);

        for (let i = 0; i < pts.length - 1; i++) {
          const curr = pts[i];
          const next = pts[i + 1];
          const midX = (curr.x + next.x) * 0.5;
          const midY = (curr.y + next.y) * 0.5;
          ctx.quadraticCurveTo(curr.x, curr.y, midX, midY);
        }

        const last = pts[pts.length - 1];
        ctx.lineTo(last.x, last.y);
        ctx.lineTo(width, height + 2);
        ctx.closePath();

        ctx.fillStyle = layer.color;
        ctx.fill();
      });
    };

    resize();

    if (reduced) {
      drawFrame(0.6);
      return;
    }

    const start = performance.now();
    const loop = (now: number) => {
      if (!isVisible) {
        rafId = 0;
        return;
      }
      drawFrame((now - start) / 1000);
      rafId = window.requestAnimationFrame(loop);
    };

    const startLoop = () => {
      if (!rafId && isVisible) {
        rafId = window.requestAnimationFrame(loop);
      }
    };

    const ro = new ResizeObserver(() => {
      resize();
      if (!isVisible) drawFrame(0.6);
    });
    ro.observe(canvas);

    const io = new IntersectionObserver(
      (entries) => {
        isVisible = entries[0]?.isIntersecting ?? true;
        if (isVisible) startLoop();
      },
      { threshold: 0.01 }
    );
    io.observe(canvas);

    startLoop();

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      ro.disconnect();
      io.disconnect();
    };
  }, [direction]);

  return (
    <div
      className={`ed-wave-divider ${
        direction === 'dark-to-light' ? 'ed-wave-dark-to-light' : 'ed-wave-light-to-dark'
      }`}
      aria-hidden="true"
    >
      <canvas ref={canvasRef} className="ed-wave-canvas" />
    </div>
  );
}

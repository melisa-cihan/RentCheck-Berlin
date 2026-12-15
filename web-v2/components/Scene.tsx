"use client";
// Soft 3D shapes under one light: base hue, warm glow, deep shade. The shapes are abstract pieces of
// a Berlin block (arched window, gable, courtyard), drawn with CSS only.
import clsx from "clsx";
import { motion, type MotionValue, useMotionValue, useReducedMotion, useSpring, useTransform } from "motion/react";
import { type PointerEvent, type ReactNode } from "react";

export interface Piece {
  shape: "arch" | "block" | "pill" | "round" | "quarter";
  /** Position and size as Tailwind classes. */
  at: string;
  turn?: number;
  /** Where the light hits, as CSS position. */
  light?: string;
  /** How far the piece follows the pointer (px). */
  depth?: number;
}

const RADIUS: Record<Piece["shape"], string> = {
  arch: "999px 999px 18% 18% / 999px 999px 12% 12%",
  block: "22%",
  pill: "999px",
  round: "50%",
  quarter: "100% 16% 16% 16%",
};

function Solid({ piece, x, y }: { piece: Piece; x: MotionValue<number>; y: MotionValue<number> }) {
  const depth = piece.depth ?? 12;
  const moveX = useTransform(x, (v) => v * depth);
  const moveY = useTransform(y, (v) => v * depth);
  return (
    <motion.div
      className={clsx("solid absolute", piece.at)}
      style={{
        x: moveX,
        y: moveY,
        rotate: piece.turn ?? 0,
        borderRadius: RADIUS[piece.shape],
        ["--light" as string]: piece.light ?? "35% 25%",
      }}
    />
  );
}

export function Scene({ pieces, className, children }: { pieces: Piece[]; className?: string; children: ReactNode }) {
  const still = useReducedMotion();
  const [rawX, rawY] = [useMotionValue(0), useMotionValue(0)];
  const x = useSpring(rawX, { stiffness: 60, damping: 18 });
  const y = useSpring(rawY, { stiffness: 60, damping: 18 });
  const onPointerMove = (e: PointerEvent<HTMLElement>) => {
    if (still || e.pointerType !== "mouse") return;
    const box = e.currentTarget.getBoundingClientRect();
    rawX.set(((e.clientX - box.left) / box.width - 0.5) * -2);
    rawY.set(((e.clientY - box.top) / box.height - 0.5) * -2);
  };
  return (
    <section onPointerMove={onPointerMove} className={clsx("scene wide relative isolate overflow-hidden rounded-[2rem] text-deep", className)}>
      <div aria-hidden className="pointer-events-none absolute inset-0 -z-10">
        {pieces.map((p) => (
          <Solid key={p.at} piece={p} x={x} y={y} />
        ))}
      </div>
      {children}
    </section>
  );
}

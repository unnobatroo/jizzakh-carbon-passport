import type { ReactNode } from "react";
import type { Scope } from "./api";
import { change, mass } from "./format";

/** How far emissions moved: red with a plus, green with a minus. `children` replaces the tonnes, for a percentage. */
export const Delta = ({ by, children = change(by) }: { by: number; children?: ReactNode }) => (
  <span className="delta" data-up={by > 0 || undefined}>
    {children}
  </span>
);

/** Less than half a tonne is rounding. */
export const hasMoved = (by: number) => Math.abs(by) >= 0.5;

/** Land can take up or give off: there a plus is written out. */
export const signed = (scope: Scope) => (scope === "lulucf" ? change : mass);

/** The tonnes now, and how far they moved from the passport. */
export const Moved = ({ now, was, scope }: { now: number; was: number; scope: Scope }) => (
  <b>
    {signed(scope)(now)}
    {hasMoved(now - was) && (
      <small>
        <Delta by={now - was} />
      </small>
    )}
  </b>
);

import type { ReactNode } from "react";
import { change } from "./format";

/** How far emissions moved: red with a plus, green with a minus. `children` replaces the tonnes, for a percentage. */
export const Delta = ({ by, children = change(by) }: { by: number; children?: ReactNode }) => (
  <span className="delta" data-up={by > 0 || undefined}>
    {children}
  </span>
);

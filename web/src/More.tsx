import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";

/** A line that opens to what stands behind it. */
export const More = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="more">
    <summary>
      {title} <ChevronDown size={16} aria-hidden className="chevron" />
    </summary>
    {children}
  </details>
);

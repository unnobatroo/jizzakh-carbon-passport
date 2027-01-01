import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

/** Every section opens the same way: an icon, its subject, and the figure that matters most. */
export const Heading = ({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: ReactNode }) => (
  <header>
    <h2>
      <Icon size={20} aria-hidden /> {title}
    </h2>
    {children && <b>{children}</b>}
  </header>
);

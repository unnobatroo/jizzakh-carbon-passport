import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

type Props = { icon: LucideIcon; name: string; value: string; note: ReactNode; onShow?: () => void };

/** A figure kept apart from the total. Its name puts it on the map. */
export const Fact = ({ icon: Icon, name, value, note, onShow }: Props) => (
  <div>
    <dt>
      <Icon size={14} aria-hidden />{" "}
      {onShow ? (
        <button type="button" onClick={onShow}>
          {name}
        </button>
      ) : (
        name
      )}
    </dt>
    <dd>
      <b>{value}</b>
      <small>{note}</small>
    </dd>
  </div>
);

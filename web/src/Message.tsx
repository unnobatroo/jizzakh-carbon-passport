import type { ReactNode } from "react";
import { t } from "./lang";
import { Tortoise } from "./Tortoise";

type Props = { title: string; children?: ReactNode; onRetry: () => void };

/** In place of a page whose data did not load. */
export const Message = ({ title, children, onRetry }: Props) => (
  <main className="message" role="alert">
    <Tortoise pose="lost" />
    <h1>{title}</h1>
    {children}
    <button type="button" onClick={onRetry}>
      {t("Повторить", "Try again")}
    </button>
  </main>
);

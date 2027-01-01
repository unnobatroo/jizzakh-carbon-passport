import { Link } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { t } from "./lang";
import { type Pose, Tortoise } from "./Tortoise";

/** The families of cards on the main page, in order. The first one needs no heading: it opens with the total. */
export const FAMILIES = [
  { id: "total", name: t("Выбросы", "Emissions") },
  { id: "details", name: t("Подробно", "In detail") },
  { id: "accuracy", name: t("Точность и метод", "Accuracy and method") },
];
export const SOURCES_FAMILY = { id: "sources", name: t("Источники", "Sources") };

type Props = { id: string; name: string; pose: Pose; children: ReactNode };

/** Cards that belong together, under a heading that is its own link. The tortoise stands on the first card. */
export const Family = ({ id, name, pose, children }: Props) => (
  <div className="family" id={id} tabIndex={-1}>
    <header>
      <h2>
        <a href={`#${id}`}>
          {name} <Link size={16} aria-hidden />
        </a>
      </h2>
      <Tortoise pose={pose} />
    </header>
    {children}
  </div>
);

/** The family that crosses a line a third of the way down the window. `cards` changes when the page draws them anew. */
export function useCurrentFamily(families: { id: string }[], cards?: unknown) {
  const [current, setCurrent] = useState("");
  useEffect(() => {
    const seen = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setCurrent(e.target.id);
      },
      { rootMargin: "-33% 0px -67%" },
    );
    for (const { id } of families) {
      const family = document.getElementById(id);
      if (family) seen.observe(family);
    }
    return () => seen.disconnect();
  }, [families, cards]);
  return current;
}

/** The browser looks for the address's section before the page has any, so this goes there once they stand. */
export function useAddressedFamily(isReady: boolean) {
  useEffect(() => {
    if (isReady && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, [isReady]);
}

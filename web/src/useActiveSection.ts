import { useEffect, useState } from "react";

/** The id of the section that crosses a line one third down the screen, so the map can show what is being read. */
export function useActiveSection(): string {
  const [active, setActive] = useState("total");
  useEffect(() => {
    const observer = new IntersectionObserver((entries) => {
      const entered = entries.find((e) => e.isIntersecting);
      if (entered) setActive(entered.target.id);
    }, { rootMargin: "-35% 0px -65% 0px" });
    document.querySelectorAll("main > .story > section").forEach((section) => observer.observe(section));
    return () => observer.disconnect();
  }, []);
  return active;
}

import { useEffect, useState } from "react";

/** The id of the section that crosses the middle of the screen, so the map can show what is being read. */
export function useActiveSection(): string {
  const [active, setActive] = useState("total");
  useEffect(() => {
    const observer = new IntersectionObserver((entries) => {
      const entered = entries.find((e) => e.isIntersecting);
      if (entered) setActive(entered.target.id);
    }, { rootMargin: "-50% 0px -50% 0px" });
    document.querySelectorAll("main > .story > section").forEach((section) => observer.observe(section));
    return () => observer.disconnect();
  }, []);
  return active;
}

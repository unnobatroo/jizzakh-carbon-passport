import { Popover } from "@base-ui/react/popover";
import { Info as InfoIcon } from "lucide-react";
import type { ReactNode } from "react";
import { t } from "./lang";

type Props = { about: string; children: ReactNode; trigger?: ReactNode; className?: string };

/** Explains the thing beside it. Opens on hover, tap and from the keyboard. */
export function Info({ about, children, trigger, className = "info" }: Props) {
  return (
    <Popover.Root>
      <Popover.Trigger openOnHover delay={150} className={className} aria-label={about}>
        {trigger ?? <InfoIcon size={16} aria-hidden />}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Positioner sideOffset={8} collisionPadding={12} className="positioner">
          <Popover.Popup className="popup">
            <Popover.Title className="sr-only">{about}</Popover.Title>
            {children}
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  );
}

/** In the header, or on a narrow screen, where the header is full, beside the first figure. */
export const Draft = () => (
  <Info about={t("Что значит «черновик»", "What “draft” means")} className="draft" trigger={t("Черновик", "Draft")}><p>{t("Цифры ещё не утверждены.", "The figures are not approved yet.")}</p></Info>
);

import { Popover } from "@base-ui/react/popover";
import { Info as InfoIcon } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";

type Props = { about: string; children: ReactNode; trigger?: ReactNode; className?: string; style?: CSSProperties };

/** Explains the thing beside it. Opens on hover, tap and from the keyboard. */
export function Info({ about, children, trigger, className = "info", style }: Props) {
  return (
    <Popover.Root>
      <Popover.Trigger openOnHover delay={150} className={className} style={style} aria-label={`About: ${about}`}>
        {trigger ?? <InfoIcon size={15} aria-hidden />}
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

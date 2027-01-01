import type { LucideIcon } from "lucide-react";

/** An icon in a legend: filled with the exact colour of its bar or area, with a darker outline so that pale ones show on white. */
export const Swatch = ({ icon: Icon, colour }: { icon: LucideIcon; colour: string }) => (
  <Icon size={18} strokeWidth={1.5} fill={colour} color={`color-mix(in oklab, ${colour}, #000 40%)`} aria-hidden />
);

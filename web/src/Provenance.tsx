/** Small marks that say where a figure comes from and how sure it is. */
import { ExternalLink } from "lucide-react";
import type { SourceFile } from "./api";
import { Info } from "./Info";
import { publisher, TIERS } from "./sources";

const uniqueBy = <T,>(items: T[], key: (item: T) => string) => [...new Map(items.map((i) => [key(i), i])).values()];

export const Tier = ({ tier }: { tier: 1 | 2 | 3 }) => (
  <Info about={TIERS[tier].word} className={`tier t${tier}`} trigger={TIERS[tier].word}><p>{TIERS[tier].about}</p></Info>
);

export const SourceNames = ({ files }: { files: SourceFile[] }) => (
  <small>{uniqueBy(files.map(publisher), (p) => p.short).map((p) => p.short).join(", ") || "\u00a0"}</small>
);

/** Links to the exact files, then the compiler's notes on how they were read. */
export function SourceLinks({ files, notes }: { files: SourceFile[]; notes: string[] }) {
  return (
    <footer className="sources">
      {uniqueBy(files, (f) => f.source_key).map((file) => {
        const { name, icon: Icon, link } = publisher(file);
        return <a key={file.source_key} href={link} target="_blank" rel="noreferrer"><Icon size={15} aria-hidden /><span>{name}</span><ExternalLink size={13} aria-label="opens in a new tab" /></a>;
      })}
      {notes.map((note) => <p key={note}>{note}.</p>)}
    </footer>
  );
}

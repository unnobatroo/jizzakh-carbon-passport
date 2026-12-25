import { type Note, type Plant } from "./api";
import { number } from "./format";

/** Where the step falls on the year axis, and what to tell the reader. */
export function describe(note: Note, plants: Plant[]): { from: number; to: number | null; when: string; text: string } {
  const at = note.year - 0.5;
  switch (note.kind) {
    case "assumed_output": {
      const cement = plants.find((p) => p.name === note.plant)?.years.find((y) => y.year === note.year)?.cement_t;
      return {
        from: note.year,
        to: note.year_to + 0.5,
        when: `${note.year}–${note.year_to}`,
        text: `Output of ${note.plant} is an assumed flat average${cement ? `, ${number(cement / 1000)} kt of cement a year` : ""}. No records were found, so do not read the flat line, or the step after it, as a trend.`,
      };
    }
    case "estimated_output":
      return {
        from: note.year - 0.5,
        to: note.year_to + 0.5,
        when: `${note.year}–${note.year_to}`,
        text: `Output of ${note.plant} is estimated from national cement output, back from its ${note.year_to + 1} survey. The yearly changes are not the plant's own record.`,
      };
    case "kiln_opened":
      return { from: at, to: null, when: `${note.year}`, text: `${note.plant} opens.` };
    case "kiln_stopped":
      return { from: at - 1, to: note.year, when: `${note.year - 1}–${note.year}`, text: `The kiln at ${note.plant} ran for part of ${note.year - 1} and not at all in ${note.year}, when the plant only ground cement. One plant changed, not a policy.` };
    case "series_break":
      return note.subsectors.includes("cement_fuel")
        ? { from: at, to: null, when: `${note.year}`, text: `${note.plant} changes its kiln fuel, dated from satellite images.` }
        : { from: at, to: null, when: `${note.year}`, text: "The official regional cattle count falls 17% in one year, most likely because of the census recount. Not a real drop in emissions as far as we know." };
  }
}

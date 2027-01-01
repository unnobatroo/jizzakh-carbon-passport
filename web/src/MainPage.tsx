import { useState } from "react";
import { type Inventory, REGION } from "./api";
import { DistrictMap } from "./DistrictMap";
import { FAMILIES, SOURCES_FAMILY } from "./Family";
import type { Ground } from "./grounds";
import { Layers } from "./Layers";
import { METRICS } from "./metrics";
import { Story } from "./Story";
import { Top } from "./Top";
import { useView } from "./view";

const MAIN = [...FAMILIES, SOURCES_FAMILY];

/** The map and the passport of the area chosen on it. */
export function MainPage({ run, areas, districts, plants, grid }: Inventory) {
  const { area, code, year, setCode, setYear } = useView(areas);
  const [layer, setLayer] = useState("total");
  const [ground, setGround] = useState<Ground>();
  const [strength, setStrength] = useState(1);
  const [pinned, setPinned] = useState("");

  const onArea = (next: string) => {
    setPinned("");
    setCode(next);
  };
  /** Shows a plant on the map in the year of its event. Pressing again goes back. */
  const onPin = (plant: string, next: number) => {
    setPinned(pinned === plant && year === next ? "" : plant);
    setYear(next);
    document.querySelector(".map")!.scrollIntoView({ block: "nearest" });
  };
  const metric = METRICS.find((m) => m.key === layer)!;
  const onLayer = (next: string) => {
    setGround(undefined);
    setLayer(next);
  };
  /** Closing a part gives the colours back to the total, and leaves the map layer as it is. */
  const onLeave = (part: string) => setLayer((was) => (was === part ? "total" : was));

  return (
    <>
      <Top {...{ run, areas, code, year, onArea }} families={MAIN} onYear={setYear} />
      <main className="page">
        <div className="map">
          <DistrictMap
            {...{ districts, areas, plants, metric, ground, strength, year }}
            selected={code}
            pinned={pinned}
            onSelect={(next) => onArea(next === code ? REGION : next)}
          />
          <Layers
            {...{ ground, strength }}
            metric={layer}
            canFade={!!ground || code === REGION}
            onMetric={onLayer}
            onGround={setGround}
            onStrength={setStrength}
          />
        </div>
        <Story
          {...{ areas, area, plants, grid, metric, year, pinned, onArea, onPin, onLayer, onLeave }}
          isDraft={!run.is_published}
          onYear={setYear}
        />
      </main>
    </>
  );
}

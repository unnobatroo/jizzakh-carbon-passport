import { Layer, Map, type MapLayerMouseEvent, type MapRef, Marker, NavigationControl, ScaleControl, Source } from "@vis.gl/react-maplibre";
import { Factory } from "lucide-react";
import type { MultiPolygon } from "geojson";
import * as maplibregl from "maplibre-gl";
import type { ExpressionSpecification, StyleSpecification } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useMemo, useRef, useState } from "react";
import { type Area, type Districts, type Plant, REGION } from "./api";
import { mass, shortName } from "./format";
import { Info } from "./Info";
import type { Metric } from "./parts";
import { plantName } from "./words";

maplibregl.setWorkerUrl(workerUrl);

/** The tiles and their limits come from etl/satellite_tiles.py. */
const BOX: [[number, number], [number, number]] = [[65.9, 38.85], [69.6, 41.65]];
const TILES = new URL(`${import.meta.env.BASE_URL}tiles/{z}/{x}/{y}.webp`, document.baseURI).href.replace(/%7B/g, "{").replace(/%7D/g, "}");
const STYLE: StyleSpecification = { version: 8, sources: {}, layers: [{ id: "ground", type: "background", paint: { "background-color": "#4a423a" } }] };
/** Where a label would cover its neighbour or a plant, it moves a little, in degrees. */
const NUDGE: Record<string, [number, number]> = {
  "1708201": [-0.04, 0], "1708212": [0, -0.09], "1708215": [0.06, 0], "1708220": [0.05, 0], "1708225": [0.08, -0.01], "1708228": [0.2, 0.01], "1708401": [-0.03, 0.02],
};

/** How strongly a district is coloured. The power keeps small districts apart beside one very large one. */
const tint = (share: number) => 0.8 * share ** 0.7;
const AROUND_REGION = { top: 72, right: 24, bottom: 24, left: 24 }; // the caption sits above

type Props = { districts: Districts; areas: Area[]; plants: Plant[]; metric: Metric; year: number; selected: string; onSelect: (code: string) => void };

export function DistrictMap({ districts, areas, plants, metric, year, selected, onSelect }: Props) {
  const map = useRef<MapRef>(null);
  const [hovered, setHovered] = useState("");
  const boundsOf = useMemo(() => {
    const bounds = (shapes: MultiPolygon[]) => {
      const box = new maplibregl.LngLatBounds();
      for (const { coordinates } of shapes) for (const [outline] of coordinates) for (const p of outline!) box.extend(p as [number, number]);
      return box;
    };
    return (code: string) => bounds(districts.features.filter((f) => code === REGION || f.properties.code === code).map((f) => f.geometry));
  }, [districts]);

  useEffect(() => {
    // MapLibre jumps instead of flying when the reader prefers reduced motion.
    map.current?.fitBounds(boundsOf(selected), { padding: selected === REGION ? AROUND_REGION : 72, maxZoom: 10.5, duration: 900 });
  }, [selected, boundsOf]);

  // One scale for all years, so a district that darkens means a figure that grows.
  const largest = useMemo(() => Math.max(...areas.filter((a) => a.unit.code !== REGION).flatMap((a) => a.years.map(metric.value))), [areas, metric]);
  const code = (e: MapLayerMouseEvent) => (e.originalEvent.target === e.target.getCanvas() ? ((e.features?.[0]?.properties.code as string | undefined) ?? "") : "");
  const isRegion = selected === REGION;
  const valueOf = (a: Area) => Math.max(0, metric.value(a.years.find((y) => y.year === year)!));
  const strength = areas.flatMap((a) => [a.unit.code, tint(valueOf(a) / largest)]);
  const shownPlants = metric.key === "cement" ? plants : plants.filter((p) => p.district_code === selected);

  return (
    <Map
      ref={map} mapLib={maplibregl} mapStyle={STYLE} initialViewState={{ bounds: boundsOf(selected), fitBoundsOptions: { padding: AROUND_REGION } }} maxBounds={BOX} minZoom={5.5} maxZoom={12}
      dragRotate={false} touchPitch={false} cooperativeGestures attributionControl={false} interactiveLayerIds={["districts"]} cursor={hovered ? "pointer" : "grab"}
      locale={{ "ScaleControl.Kilometers": "км", "ScaleControl.Meters": "м", "NavigationControl.ZoomIn": "Приблизить", "NavigationControl.ZoomOut": "Отдалить", "Map.Title": "Карта районов", "CooperativeGesturesHandler.WindowsHelpText": "Чтобы приблизить карту, прокручивайте с клавишей Ctrl", "CooperativeGesturesHandler.MacHelpText": "Чтобы приблизить карту, прокручивайте с клавишей ⌘", "CooperativeGesturesHandler.MobileHelpText": "Двигайте карту двумя пальцами" }}
      onMouseMove={(e) => setHovered(code(e))} onMouseOut={() => setHovered("")} onClick={(e) => code(e) && onSelect(code(e))}
      onLoad={(e) => e.target.keyboard.disable()} // arrow keys belong to the page
    >
      <Source id="satellite" type="raster" tiles={[TILES]} tileSize={1024} /* half the pixels in the file, for high-density screens */ minzoom={6} maxzoom={10} bounds={[...BOX[0], ...BOX[1]]}>
        <Layer id="satellite" type="raster" paint={{ "raster-saturation": isRegion ? -0.35 : 0 }} />
      </Source>
      <Source id="districts" type="geojson" data={districts}>
        <Layer id="districts" type="fill" paint={isRegion
          ? { "fill-color": metric.colour, "fill-opacity": ["match", ["get", "code"], ...strength, 0] as unknown as ExpressionSpecification }
          : { "fill-color": "#21201c", "fill-opacity": ["case", ["==", ["get", "code"], selected], 0, 0.45] }} />
        <Layer id="borders" type="line" paint={{ "line-color": "#ffffff", "line-opacity": 0.75, "line-width": 1 }} />
        <Layer id="chosen" type="line" filter={["in", ["get", "code"], ["literal", [selected, hovered]]]} paint={{ "line-color": "#ffffff", "line-width": 3 }} />
      </Source>
      {districts.features.map(({ properties: { code, lon, lat } }) => {
        const area = areas.find((a) => a.unit.code === code)!;
        const [east, north] = NUDGE[code] ?? [0, 0];
        if (isRegion && valueOf(area) === 0) return null; // nothing to compare
        const value = metric.label(valueOf(area));
        return (
          <Marker key={code} longitude={lon + east} latitude={lat + north} style={{ zIndex: code === selected || code === hovered ? 2 : undefined }}>
            <button type="button" className="district" aria-label={`${shortName(area.unit)}, ${value}`} aria-pressed={code === selected} data-hovered={code === hovered || undefined} onClick={() => onSelect(code)}>
              {shortName(area.unit)}<b>{value}</b>
            </button>
          </Marker>
        );
      })}
      {shownPlants.map((plant) => {
        const now = plant.years.find((y) => y.year === year)!;
        return (
          <Marker key={plant.name} longitude={plant.lon} latitude={plant.lat} style={{ zIndex: 1 }}>
            <Info about={plantName(plant.name)} className="plant" trigger={<Factory size={15} aria-hidden />}>
              <strong>{plantName(plant.name)}</strong>
              {now.cement_t ? <p>{mass(now.cement_t)} цемента и {mass(now.scope1_tco2e)} CO₂ за {year} год.</p> : <p>В {year} году завода ещё не было.</p>}
            </Info>
          </Marker>
        );
      })}
      <div className="shown" aria-live="polite">
        <b>{metric.title}, {year}</b>
        {isRegion && <small>0 <i style={{ background: `linear-gradient(to right, ${[0, 0.1, 0.4, 1].map((v) => `color-mix(in srgb, ${metric.colour} ${100 * tint(v)}%, #b5a99a) ${100 * v}%`)})` }} /> {metric.label(largest)}</small>}
      </div>
      <NavigationControl showCompass={false} position="bottom-right" />
      <ScaleControl position="bottom-left" />
    </Map>
  );
}

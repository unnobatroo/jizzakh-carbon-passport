import { Layer as MapLayer, Map, type MapLayerMouseEvent, type MapRef, Marker, NavigationControl, ScaleControl, Source } from "@vis.gl/react-maplibre";
import { Factory } from "lucide-react";
import type { Feature } from "geojson";
import * as maplibregl from "maplibre-gl";
import type { ImageSourceSpecification, StyleSpecification } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useMemo, useRef, useState } from "react";
import { type Area, type Districts, type Plant, REGION } from "./api";
import { number } from "./format";
import { Info } from "./Info";
import type { Layer } from "./layers";
import { Ring } from "./Ring";

maplibregl.setWorkerUrl(workerUrl);

/** A picture made by etl/satellite_picture.py, laid between the same corners. */
const picture = (name: string, [west, south, east, north]: [number, number, number, number]): ImageSourceSpecification => ({
  type: "image", url: new URL(`${import.meta.env.BASE_URL}${name}`, document.baseURI).href,
  coordinates: [[west, north], [east, north], [east, south], [west, south]],
});
const STYLE: StyleSpecification = {
  version: 8,
  sources: {
    around: picture("surroundings.webp", [63.4, 37.9, 72.4, 42.6]),
    satellite: picture("satellite.webp", [66.15, 39.15, 69.25, 41.35]),
  },
  layers: [
    { id: "ground", type: "background", paint: { "background-color": "#6f5a48" } },
    { id: "around", type: "raster", source: "around" },
    { id: "satellite", type: "raster", source: "satellite" },
  ],
};
/** Where a label would cover its neighbour's or a plant, it moves a little, in degrees. */
const NUDGE: Record<string, [number, number]> = {
  "1708201": [-0.04, 0.03], "1708204": [0.12, -0.03], "1708212": [0, -0.09], "1708220": [0.03, -0.04], "1708215": [0.05, 0.03], "1708223": [0, 0.04], "1708225": [0.05, 0], "1708228": [0.15, -0.04], "1708401": [-0.03, 0],
};
const isPhone = () => matchMedia("(max-width: 900px)").matches;

type Props = { districts: Districts; areas: Area[]; plants: Plant[]; layer: Layer; year: number; selected: string; onSelect: (code: string) => void };

export function DistrictMap({ districts, areas, plants, layer, year, selected, onSelect }: Props) {
  const map = useRef<MapRef>(null);
  const [hovered, setHovered] = useState("");
  const [phone] = useState(isPhone);
  const view = useMemo(() => {
    const bounds = new maplibregl.LngLatBounds();
    for (const f of districts.features) for (const [outline] of f.geometry.coordinates) for (const p of outline!) bounds.extend(p as [number, number]);
    // Room for the cards that lie on the map.
    return { bounds, fitBoundsOptions: { padding: phone ? 12 : { top: 24, bottom: 236, left: 24, right: 440 } } };
  }, [districts, phone]);
  /** The world with the region cut out, to quieten everything around it. */
  const surroundings = useMemo((): Feature => {
    const outlines = districts.features.filter((f) => f.properties.code !== "1708401").flatMap((f) => f.geometry.coordinates.map(([outline]) => outline!));
    return { type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [[[50, 30], [85, 30], [85, 50], [50, 50], [50, 30]], ...outlines] } };
  }, [districts]);

  // One scale for all years, so a ring that grows means a figure that grows.
  const radius = useMemo(() => {
    const amounts = areas.filter((a) => a.unit.code !== REGION).flatMap((a) => a.years.map((y) => Math.abs(layer.figure(y).value ?? 0)));
    const largest = Math.max(...amounts);
    return (value: number) => Math.max(4, (phone ? 16 : 38) * Math.sqrt(Math.abs(value) / largest));
  }, [areas, layer, phone]);

  useEffect(() => {
    map.current?.getMap().keyboard.disable(); // arrow keys belong to the year slider and the rings
  }, []);

  const code = (e: MapLayerMouseEvent) => (e.features?.[0]?.properties.code as string | undefined) ?? "";
  return (
    <Map
      ref={map} mapLib={maplibregl} mapStyle={STYLE} initialViewState={view} minZoom={6} maxZoom={11} maxBounds={[[63.4, 37.9], [72.4, 42.6]]}
      dragRotate={false} touchPitch={false} cooperativeGestures={phone} attributionControl={false} interactiveLayerIds={["districts"]} cursor={hovered ? "pointer" : "grab"}
      onMouseMove={(e) => setHovered(code(e))} onMouseOut={() => setHovered("")} onClick={(e) => e.originalEvent.target === e.target.getCanvas() && code(e) && onSelect(code(e))}
    >
      <Source id="surroundings" type="geojson" data={surroundings}>
        <MapLayer id="surroundings" type="fill" paint={{ "fill-color": "#21201c", "fill-opacity": 0.55, "fill-antialias": false }} />
      </Source>
      <Source id="districts" type="geojson" data={districts}>
        <MapLayer id="districts" type="fill" paint={{ "fill-color": "#21201c", "fill-opacity": selected === REGION ? 0.06 : ["case", ["==", ["get", "code"], selected], 0, 0.34] }} />
        <MapLayer id="borders" type="line" paint={{ "line-color": "#ffffff", "line-opacity": 0.85, "line-width": 1.25 }} />
        <MapLayer id="chosen" type="line" filter={["in", ["get", "code"], ["literal", [selected, hovered]]]} paint={{ "line-color": "#ffffff", "line-width": 3.5 }} />
      </Source>
      {districts.features.map(({ properties: { code, name_en, lon, lat } }) => {
        const now = areas.find((a) => a.unit.code === code)?.years.find((y) => y.year === year);
        if (!now) return null;
        const [east, north] = NUDGE[code] ?? [0, 0];
        return (
          <Marker key={code} longitude={lon + east} latitude={lat + north} style={{ zIndex: code === selected ? 2 : undefined }}>
            <button type="button" className="district" aria-pressed={code === selected} onClick={() => onSelect(code)}>
              <Ring year={now} layer={layer} radius={radius} />
              <span className="tag">{name_en} <b>{number(layer.figure(now).value)}</b></span>
            </button>
          </Marker>
        );
      })}
      {plants.map((plant) => <Marker key={plant.name} longitude={plant.lon} latitude={plant.lat}><PlantPin plant={plant} year={year} /></Marker>)}
      {!phone && <NavigationControl showCompass={false} position="top-left" />}
      {!phone && <ScaleControl position="top-left" />}
    </Map>
  );
}

function PlantPin({ plant, year }: { plant: Plant; year: number }) {
  const now = plant.years.find((y) => y.year === year);
  return (
    <Info about={plant.name} className="plant" trigger={<Factory size={14} aria-hidden />}>
      <strong>{plant.name}</strong>
      {now?.cement_t ? (
        <dl className="facts">
          <div><dt>Cement made, {year}</dt><dd>{number(now.cement_t / 1000)} kt</dd></div>
          <div><dt>Scope 1</dt><dd>{number(now.scope1_tco2e / 1000)} kt CO₂e</dd></div>
          <div><dt>Scope 2</dt><dd>{number(now.scope2_tco2e / 1000)} kt CO₂e</dd></div>
        </dl>
      ) : <p>Not built yet in {year}.</p>}
      {now?.cement_t && !now.scope1_tco2e ? <p>Only ground cement this year, so its kiln released nothing.</p> : null}
    </Info>
  );
}

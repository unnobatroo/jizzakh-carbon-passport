import { AttributionControl, Layer, Map, type MapLayerMouseEvent, type MapRef, Marker, NavigationControl, ScaleControl, Source } from "@vis.gl/react-maplibre";
import { ExternalLink, Factory } from "lucide-react";
import type { MultiPolygon } from "geojson";
import * as maplibregl from "maplibre-gl";
import type { ExpressionSpecification, StyleSpecification } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { type Area, type Districts, type Plant, REGION, type Scope } from "./api";
import { mass, shortName } from "./format";
import { type Ground, GROUNDS } from "./grounds";
import { Info } from "./Info";
import { biggestFirst, type Metric, PARTS } from "./parts";
import { Mix } from "./PartList";
import { Reference } from "./Reference";
import { KINDS, siteName } from "./sites";
import { plantName } from "./words";
import { t } from "./lang";

maplibregl.setWorkerUrl(workerUrl);

/** The tiles and their limits come from etl/satellite_tiles.py. */
const BOX: [[number, number], [number, number]] = [[65.9, 38.85], [69.6, 41.65]];
const tilesIn = (folder: string) => new URL(`${import.meta.env.BASE_URL}${folder}/{z}/{x}/{y}.webp`, document.baseURI).href.replace(/%7B/g, "{").replace(/%7D/g, "}");
const STYLE: StyleSpecification = { version: 8, sources: {}, layers: [{ id: "ground", type: "background", paint: { "background-color": "#4a423a" } }] };
/** Where a name would cover its neighbour or a plant, it moves a little, in pixels, so close up it is back at its place. */
const NUDGE: Record<string, [number, number]> = { "1708212": [6, 34], "1708225": [10, 20], "1708228": [40, -6] };

/** Close up, the town itself has a label. */
const JIZZAKH_CITY = "1708401";

/** Hides the pins and names that a panel, the edge of the map or each other would cut. */
function tidy(map: HTMLElement) {
  const edge = map.getBoundingClientRect();
  const taken = [...map.querySelectorAll(".shown, .layers, .maplibregl-ctrl")].map((e) => e.getBoundingClientRect());
  const pins: DOMRect[] = [];
  for (const label of [...map.querySelectorAll<HTMLElement>(".plant:not(.pinned)"), ...map.querySelectorAll<HTMLElement>(".district"), ...map.querySelectorAll<HTMLElement>(".site")]) {
    const { x, y, width, height } = label.getBoundingClientRect();
    const box = new DOMRect(x + 6, y + 3, width - 12, height - 6); // the letters without most of the padding
    const isPlant = label.matches(".plant"); // two plants may overlap a little, and so may the small places without a figure
    const isSite = label.matches(".site");
    const isFree = box.left >= edge.left && box.right <= edge.right && box.top >= edge.top && box.bottom <= edge.bottom
      && ![...taken, ...(isPlant ? [] : pins)].some((t) => box.left < t.right && box.right > t.left && box.top < t.bottom && box.bottom > t.top);
    if ("hovered" in label.dataset) continue; // the caption grows while a name is under the pointer
    label.style.visibility = isFree ? "" : "hidden";
    if (isFree && !isSite) (isPlant ? pins : taken).push(box);
  }
}

/** How strongly a district is coloured. The power keeps small districts apart beside one very large one. */
const tint = (share: number) => 0.8 * share ** 0.7;
/** The caption sits above the region. */
const aroundRegion = () => (innerWidth <= 960 ? { top: 84, right: 12, bottom: 44, left: 12 } : { top: 128, right: 24, bottom: 32, left: 24 });

type Props = { districts: Districts; areas: Area[]; plants: Plant[]; metric: Metric; ground?: Ground; strength: number; year: number; selected: string; pinned: string; onSelect: (code: string) => void };

export function DistrictMap({ districts, areas, plants, metric, ground, strength, year, selected, pinned, onSelect }: Props) {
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

  // MapLibre jumps instead of flying when the reader prefers reduced motion.
  const show = useCallback((duration: number) => {
    const plant = plants.find((p) => p.name === pinned);
    if (plant) map.current?.flyTo({ center: [plant.lon, plant.lat], zoom: 10, offset: [0, innerWidth <= 960 ? 60 : 0], duration }); // clear of the caption
    else map.current?.fitBounds(boundsOf(selected), { padding: selected === REGION ? aroundRegion() : innerWidth <= 960 ? 44 : 72, maxZoom: 10.5, duration });
  }, [selected, boundsOf, pinned, plants]);
  useEffect(() => show(900), [show]);

  const tidyUp = () => {
    const container = map.current?.getContainer().closest<HTMLElement>(".map");
    if (container) tidy(container);
  };
  useEffect(tidyUp); // a wider caption or pin can cover other names

  // One scale for all years, so a district that darkens means a figure that grows.
  const largest = useMemo(() => Math.max(...areas.filter((a) => a.unit.code !== REGION).flatMap((a) => a.years.map(metric.value))), [areas, metric]);
  const isOnMap = (e: MapLayerMouseEvent) => e.originalEvent.target === e.target.getCanvas(); // labels and plants answer for themselves
  const code = (e: MapLayerMouseEvent) => (e.features?.[0]?.properties.code as string | undefined) ?? "";
  const isRegion = selected === REGION;
  const valueOf = (a: Area) => metric.value(a.years.find((y) => y.year === year)!);
  const tints = areas.flatMap((a) => [a.unit.code, strength * tint(Math.max(0, valueOf(a)) / largest)]);
  const kilnsHere = plants.filter((p) => p.kind === "cement" && p.district_code === selected).length; // two names side by side would overlap
  const shown = areas.find((a) => a.unit.code === (hovered || selected))!;

  return (
    <Map
      ref={map} mapLib={maplibregl} mapStyle={STYLE} initialViewState={{ bounds: boundsOf(selected), fitBoundsOptions: { padding: aroundRegion() } }} maxBounds={BOX} minZoom={5.5} maxZoom={12}
      dragRotate={false} touchPitch={false} cooperativeGestures attributionControl={false} interactiveLayerIds={["districts"]} cursor={hovered ? "pointer" : "grab"}
      locale={t<Record<string, string>>({ "ScaleControl.Kilometers": "км", "ScaleControl.Meters": "м", "NavigationControl.ZoomIn": "Приблизить", "NavigationControl.ZoomOut": "Отдалить", "Map.Title": "Карта районов", "CooperativeGesturesHandler.WindowsHelpText": "Чтобы приблизить карту, прокручивайте с клавишей Ctrl", "CooperativeGesturesHandler.MacHelpText": "Чтобы приблизить карту, прокручивайте с клавишей ⌘", "CooperativeGesturesHandler.MobileHelpText": "Двигайте карту двумя пальцами" }, {})}
      onMouseMove={(e) => isOnMap(e) && setHovered(code(e))} onMouseOut={(e) => !(e.originalEvent.relatedTarget as Element | null)?.closest(".district") && setHovered("")} onClick={(e) => isOnMap(e) && code(e) && onSelect(code(e))}
      onResize={() => show(0)} onRender={tidyUp}
      onLoad={(e) => e.target.keyboard.disable()} // arrow keys belong to the page
    >
      <Source id="satellite" type="raster" tiles={[tilesIn("tiles")]} tileSize={1024} /* half the pixels in the file, for high-density screens */ minzoom={5} maxzoom={10} bounds={[...BOX[0], ...BOX[1]]}>
        <Layer id="satellite" type="raster" paint={{ "raster-saturation": isRegion ? -0.35 : 0 }} />
      </Source>
      {GROUNDS.map(({ key }) => (
        <Source key={key} id={key} type="raster" tiles={[tilesIn(`ground/${key}`)]} tileSize={512} minzoom={5} maxzoom={10} bounds={[...BOX[0], ...BOX[1]]}>
          <Layer id={key} type="raster" layout={{ visibility: ground?.key === key ? "visible" : "none" }} paint={{ "raster-resampling": "nearest", "raster-opacity": 0.85 * strength }} />
        </Source>
      ))}
      <Source id="districts" type="geojson" data={districts}>
        <Layer id="districts" type="fill" paint={isRegion
          ? { "fill-color": metric.colour, "fill-opacity": ground ? 0 : ["match", ["get", "code"], ...tints, 0] as unknown as ExpressionSpecification }
          : { "fill-color": "#21201c", "fill-opacity": ["case", ["==", ["get", "code"], selected], 0, 0.45] }} />
        <Layer id="borders" type="line" paint={{ "line-color": "#ffffff", "line-opacity": 0.75, "line-width": 1 }} />
        <Layer id="chosen" type="line" filter={["in", ["get", "code"], ["literal", [selected, hovered]]]} paint={{ "line-color": "#ffffff", "line-width": 3 }} />
      </Source>
      <Reference isClose={!isRegion || pinned !== ""} />
      {districts.features.map(({ properties: { code, lon, lat } }) => {
        const area = areas.find((a) => a.unit.code === code)!;
                if (code === selected || (!isRegion && code === JIZZAKH_CITY)) return null; // the caption names it, and towns need the room
        return (
          <Marker key={code} longitude={lon} latitude={lat} offset={isRegion ? NUDGE[code] : undefined} style={{ zIndex: code === hovered ? 2 : undefined }}>
            <button type="button" className="district" aria-label={`${shortName(area.unit)}, ${metric.label(valueOf(area))}`} data-hovered={code === hovered || undefined} onPointerEnter={() => setHovered(code)} onPointerLeave={() => setHovered("")} onFocus={() => setHovered(code)} onBlur={() => setHovered("")} onClick={() => { setHovered(""); onSelect(code); }}>
              {shortName(area.unit)}
            </button>
          </Marker>
        );
      })}
      {plants.map((plant) => (
        <Marker key={plant.name} longitude={plant.lon} latitude={plant.lat} anchor={plant.kind === "cement" ? "bottom" : "center"} style={{ zIndex: plant.name === pinned ? 3 : plant.kind === "cement" ? 1 : 0 }}>
          {plant.missing_reason || plant.kind === "solar" ? <Site site={plant} isClose={!isRegion} /> : <Kiln plant={plant} year={year} isPinned={plant.name === pinned} isNamed={plant.name === pinned || (plant.district_code === selected && kilnsHere === 1)} />}
        </Marker>
      ))}
      <div className="shown" aria-live="polite">
        {ground ? <GroundKey {...ground} /> : <span><metric.icon size={16} aria-hidden /> {metric.title}, {year}</span>}
        {!ground && <b>{shortName(shown.unit)} <em>{metric.label(valueOf(shown))}</em></b>}
        {!ground && isRegion && !hovered && <small>0 <i style={{ background: `linear-gradient(to right, ${[0, 0.1, 0.4, 1].map((v) => `color-mix(in srgb, ${metric.colour} ${100 * strength * tint(v)}%, #b5a99a) ${100 * v}%`)})` }} /> {metric.label(largest)}</small>}
        {!ground && isRegion && !hovered && <small><i className="ring" /> {t("место без оценки выбросов", "place without an estimate")}</small>}
        {!ground && hovered && COMPOSED.has(metric.key) && <Parts of={shown} year={year} scope={metric.key === "electricity" ? "scope_2" : metric.key === "trees" ? "lulucf" : "scope_1"} />}
      </div>
      <ScaleControl position="bottom-left" />
      <AttributionControl compact={false} position="bottom-right" />
      <NavigationControl showCompass={false} position="bottom-right" />
    </Map>
  );
}

/** What the colours of a map mean, and whose map it is. */
const GroundKey = ({ icon: Icon, title, source, legend }: Ground) => (
  <>
    <b><span><Icon size={16} aria-hidden /> {title}</span></b>
    <ul className="key">{legend.map(([colour, name]) => <li key={name}><i style={{ background: colour }} />{name}</li>)}</ul>
    <small className="from">{source}</small>
  </>
);

/** A cement plant, dark in the years its kiln runs. */
function Kiln({ plant, year, isPinned, isNamed }: { plant: Plant; year: number; isPinned: boolean; isNamed: boolean }) {
  const now = plant.years.find((y) => y.year === year);
  const name = plantName(plant.name);
  const state = !now ? t(`Нет данных за ${year} год`, `No data for ${year}`) : !now.cement_t ? t("Ещё не работал", "Not open yet") : now.scope1_tco2e > 0 ? t("Печь работает", "The kiln is running") : t("Печь не работает, только помол", "The kiln is off, the plant only grinds");
  return (
    <Info about={name} className={`plant${now?.scope1_tco2e ? "" : " idle"}${isPinned ? " pinned" : ""}`} trigger={<><Factory size={14} aria-hidden />{isNamed && <span>{name}</span>}</>}>
      <strong>{name}</strong>
      <p>{state}</p>
      {now?.cement_t ? <dl className="rows"><div><dt>{t("Цемент", "Cement")}</dt><dd>{mass(now.cement_t)}</dd></div><div><dt>{t("Прямые выбросы", "Direct emissions")}</dt><dd>{mass(now.scope1_tco2e)}</dd></div></dl> : null}
    </Info>
  );
}

/** A place without a figure: a ring from afar, its icon close up. */
function Site({ site, isClose }: { site: Plant; isClose: boolean }) {
  const { icon: Icon, name, why } = KINDS[site.kind];
  const isClean = site.kind === "solar";
  return (
    <Info about={`${name}, ${isClean ? t("без выбросов", "no emissions") : t("выбросы неизвестны", "emissions unknown")}`} className="site" trigger={isClose ? <span><Icon size={14} aria-hidden /></span> : isClean ? <Icon size={16} aria-hidden /> : <span />}>
      <strong>{name}</strong>
      {siteName(site.name) && <small>{siteName(site.name)}</small>}
      <p><b>{isClean ? t("Прямых выбросов нет", "No direct emissions") : t("Выбросы неизвестны", "Emissions unknown")}</b></p>
      {why && <p>{why}</p>}
      {site.link && <a href={site.link} target="_blank" rel="noreferrer">{t("Снимки Carbon Mapper", "Carbon Mapper images")} <ExternalLink size={14} aria-label={t("откроется в новой вкладке", "opens in a new tab")} /></a>}
    </Info>
  );
}

/** The figures that have parts. The others are parts themselves. */
const COMPOSED = new Set(["total", "person", "electricity", "trees"]);

/** What the figure of the district under the pointer is made of, without opening it. Uptake is positive here, as in the caption. */
function Parts({ of, year, scope }: { of: Area; year: number; scope: Scope }) {
  const parts = biggestFirst(of.years.find((y) => y.year === year)!, scope);
  return (
    <>
      {parts.every((p) => p.tco2e < 0 === parts[0]!.tco2e < 0) && <Mix parts={parts} />}
      <ul>{parts.map(({ part, tco2e }) => { const { icon: Icon, ink, name } = PARTS[part]!; return <li key={part}><Icon size={14} color={ink} aria-hidden /> {name} <b>{mass(scope === "lulucf" ? -tco2e : tco2e)}</b></li>; })}</ul>
    </>
  );
}

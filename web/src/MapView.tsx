import * as maplibregl from "maplibre-gl";
import type { ExpressionSpecification, StyleSpecification } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef, useState } from "react";
import { type Area, colourOf, type Districts, isDark, type Layer, number, type Plant, range, REGION, TIERS } from "./data";

maplibregl.setWorkerUrl(workerUrl);
const FONT = ["Schibsted Grotesk"];
// Our own few layers over OpenFreeMap's open tiles. With no `glyphs` address MapLibre draws text with the page's font,
// so if the tiles cannot be reached the districts and their names still show.
const STYLE: StyleSpecification = {
  version: 8,
  sources: { osm: { type: "vector", url: "https://tiles.openfreemap.org/planet" } },
  layers: [
    { id: "ground", type: "background", paint: { "background-color": "#eef2f2" } },
    { id: "water", type: "fill", source: "osm", "source-layer": "water", paint: { "fill-color": "#c3d8e2" } },
    { id: "rivers", type: "line", source: "osm", "source-layer": "waterway", filter: ["in", "class", "river", "canal"], paint: { "line-color": "#c3d8e2", "line-width": 1 } },
    {
      id: "roads", type: "line", source: "osm", "source-layer": "transportation", filter: ["in", "class", "motorway", "trunk", "primary"],
      paint: { "line-color": "#c5cfd2", "line-width": ["interpolate", ["linear"], ["zoom"], 6, 0.6, 11, 2.5] },
    },
    {
      id: "towns", type: "symbol", source: "osm", "source-layer": "place", filter: ["all", ["in", "class", "city", "town"], ["!in", "name_en", "Jizzakh", "Jizzax"]], // it has a district label
      layout: { "text-field": ["coalesce", ["get", "name_en"], ["get", "name"]], "text-font": FONT, "text-size": 11 },
      paint: { "text-color": "#5b6b72", "text-halo-color": "#eef2f2", "text-halo-width": 1.2 },
    },
  ],
};
/** A fill as it looks at 86% over the ground colour, so a label's halo does not show inside its district. */
const blend = (hex: string) =>
  `rgb(${[1, 3, 5].map((i, k) => Math.round(0.86 * Number.parseInt(hex.slice(i, i + 2), 16) + 0.14 * [238, 242, 242][k]!)).join(",")})`;
const EMPTY = { type: "FeatureCollection", features: [] } as Districts;

type Props = {
  districts: Districts;
  areas: Area[];
  plants: Plant[];
  layer: Layer;
  limits: number[];
  year: number;
  selected: string;
  showPlants: boolean;
  names: Map<string, string>;
  onSelect: (code: string) => void;
};

export function MapView({ districts, areas, plants, layer, limits, year, selected, showPlants, names, onSelect }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<maplibregl.Map>(); // set once our layers are in
  const openPlant = useRef<string>(undefined); // its pop-up survives a change of year
  const select = useRef(onSelect);
  select.current = onSelect;

  useEffect(() => {
    const bounds = new maplibregl.LngLatBounds();
    for (const f of districts.features) for (const part of f.geometry.coordinates) for (const p of part[0]!) bounds.extend(p as [number, number]);
    const narrow = matchMedia("(max-width: 900px)").matches;
    const m = new maplibregl.Map({
      container: box.current!, style: STYLE, bounds, fitBoundsOptions: { padding: narrow ? 8 : 28 }, minZoom: 5, maxZoom: 13,
      maxBounds: [[bounds.getWest() - 4, bounds.getSouth() - 3], [bounds.getEast() + 4, bounds.getNorth() + 3]],
      dragRotate: false, pitchWithRotate: false, cooperativeGestures: narrow,
      attributionControl: { compact: narrow },
    });
    m.touchZoomRotate.disableRotation();
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    m.addControl(new maplibregl.ScaleControl(), "bottom-left");
    const tip = new maplibregl.Popup({ closeButton: false, closeOnClick: false, className: "tip", offset: 12 });

    m.on("style.load", async () => {
      await document.fonts.load("500 12px 'Schibsted Grotesk'");
      m.addSource("districts", { type: "geojson", data: EMPTY, promoteId: "code" });
      m.addSource("names", { type: "geojson", data: EMPTY });
      m.addLayer({ id: "fill", type: "fill", source: "districts", paint: { "fill-color": ["get", "colour"], "fill-opacity": 0.86 } }, "towns");
      m.addLayer({ id: "edge", type: "line", source: "districts", paint: { "line-color": "#ffffff", "line-width": 1.2 } }, "towns");
      m.addLayer({ id: "hover", type: "line", source: "districts", paint: { "line-color": "#16242b", "line-width": ["case", ["boolean", ["feature-state", "hover"], false], 1.5, 0] } }, "towns");
      m.addLayer({ id: "chosen-halo", type: "line", source: "districts", filter: ["==", "code", ""], paint: { "line-color": "#ffffff", "line-width": 6 } }, "towns");
      m.addLayer({ id: "chosen", type: "line", source: "districts", filter: ["==", "code", ""], paint: { "line-color": "#16242b", "line-width": 2.75 } }, "towns");
      const look = {
        "text-color": ["case", ["get", "dark"], "#ffffff", "#16242b"], "text-halo-color": ["get", "seen"], "text-halo-width": 1.5,
      } satisfies maplibregl.SymbolLayerSpecification["paint"];
      // Shows only where the full label below has no room.
      m.addLayer({ id: "values", type: "symbol", source: "names", layout: { "text-field": ["get", "label"], "text-font": FONT, "text-size": 11, "text-padding": 0, "text-variable-anchor": ["center", "top", "bottom", "left", "right"], "text-radial-offset": 0.6 }, paint: look });
      m.addLayer({
        id: "names", type: "symbol", source: "names",
        layout: {
          "text-field": ["format", ["get", "name_en"], { "font-scale": 1 }, "\n", {}, ["get", "label"], { "font-scale": 1.05 }] as ExpressionSpecification,
          "text-font": FONT, "text-size": ["interpolate", ["linear"], ["zoom"], 6, 11, 9, 14], "text-line-height": 1.15, "text-max-width": 7,
          "text-variable-anchor": ["center", "top", "bottom", "left", "right"], "text-padding": 1,
        },
        paint: look,
      });
      setMap(m);
    });

    let over: string | undefined;
    const leave = () => {
      if (over) m.setFeatureState({ source: "districts", id: over }, { hover: false });
      over = undefined;
      m.getCanvas().style.cursor = "";
      tip.remove();
    };
    const onPlant = (e: maplibregl.MapMouseEvent) => (e.originalEvent.target as Element).closest(".plant") !== null;
    m.on("mousemove", "fill", (e) => {
      if (onPlant(e)) return leave();
      const p = e.features![0]!.properties;
      if (over !== p.code) {
        leave();
        over = p.code as string;
        m.setFeatureState({ source: "districts", id: over }, { hover: true });
        m.getCanvas().style.cursor = "pointer";
        const [name, value, spread] = [document.createElement("strong"), document.createElement("span"), document.createElement("small")];
        name.textContent = p.name_en;
        value.textContent = p.long;
        spread.textContent = p.spread;
        const content = document.createElement("div");
        content.append(name, value, spread);
        tip.setDOMContent(content).addTo(m);
      }
      tip.setLngLat(e.lngLat);
    });
    m.on("mouseleave", "fill", leave);
    m.on("click", "fill", (e) => onPlant(e) || select.current(e.features![0]!.properties.code));
    return () => {
      setMap(undefined);
      m.remove();
    };
  }, [districts]);

  useEffect(() => {
    if (!map) return;
    // Both plants stand on the western edge of Zafarobod, so its label moves east of them.
    const features = districts.features.map((f) => {
      const y = areas.find((a) => a.unit.code === f.properties.code)?.years.find((x) => x.year === year);
      const figure = y ? layer.figure(y) : { value: null, low: null, high: null };
      const colour = figure.value === null ? "#d5dde0" : colourOf(figure.value, limits, layer.colours);
      return {
        ...f,
        properties: {
          ...f.properties,
          colour,
          dark: isDark(colour),
          seen: blend(colour),
          label: number(figure.value),
          long: `${layer.name}, ${year}: ${number(figure.value)} ${layer.unit}`,
          spread: figure.low === null ? "" : `Likely between ${range(figure).replace(" to ", " and ")}`,
        },
      };
    });
    map.getSource<maplibregl.GeoJSONSource>("districts")!.setData({ type: "FeatureCollection", features });
    map.getSource<maplibregl.GeoJSONSource>("names")!.setData({
      type: "FeatureCollection",
      features: features.map((f) => ({ ...f, geometry: { type: "Point", coordinates: [f.properties.lon + (f.properties.code === "1708225" ? 0.1 : 0), f.properties.lat] } })),
    });
    for (const id of ["chosen", "chosen-halo"]) map.setFilter(id, ["==", "code", selected === REGION ? "" : selected]);
  }, [map, districts, areas, layer, limits, year, selected]);

  useEffect(() => {
    if (!map || !showPlants) return;
    const assumed = areas.flatMap((a) => a.notes).filter((n) => n.kind === "assumed_output");
    let clearing = false;
    const markers = plants.map((p) => {
      const y = p.years.find((x) => x.year === year);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "plant";
      button.setAttribute("aria-label", `${p.name}, details`);
      button.innerHTML = MAKI_INDUSTRY;
      const content = document.createElement("div");
      const add = (tag: string, text: string) => content.append(Object.assign(document.createElement(tag), { textContent: text }));
      add("strong", p.name);
      add("span", y?.cement_t ? `Scope 1 in ${year}: ${number(y.scope1_tco2e / 1000)} kt CO₂e` : `Not built yet in ${year}`);
      if (y?.cement_t) add("span", `Scope 2: ${number(y.scope2_tco2e / 1000)} kt CO₂e`);
      if (y?.cement_t) add("small", `${number(y.cement_t / 1000)} kt of cement.${y.scope1_tco2e ? "" : " Grinding only, no kiln."} Counted in ${names.get(p.district_code)}.`);
      if (y?.cement_t && assumed.some((n) => n.plant === p.name && year >= n.year && year <= n.year_to)) add("em", "Assumed average output, no records found");
      if (y?.cement_t) content.append(Object.assign(document.createElement("span"), { className: `tier t${y.data_tier}`, textContent: `Tier ${y.data_tier}: ${TIERS[y.data_tier].toLowerCase()}` }));
      const popup = new maplibregl.Popup({ offset: 18, className: "tip", closeButton: true }).setDOMContent(content);
      const marker = new maplibregl.Marker({ element: button }).setLngLat([p.lon, p.lat]).setPopup(popup).addTo(map);
      popup.on("close", () => { if (!clearing) openPlant.current = undefined; });
      popup.on("open", () => {
        openPlant.current = p.name;
        popup.getElement()?.addEventListener("keydown", close);
      });
      function close(e: KeyboardEvent) {
        if (e.key !== "Escape") return;
        popup.remove();
        button.focus();
      }
      if (openPlant.current === p.name) {
        popup.options.focusAfterOpen = false; // the reader is on the year slider
        marker.togglePopup();
      }
      return marker;
    });
    return () => {
      clearing = true;
      for (const marker of markers) marker.remove();
    };
  }, [map, plants, areas, names, year, showPlants]);

  return <div ref={box} className="map" role="region" aria-label="Map of the districts. The district list holds the same figures." />;
}

// Maki 8.2.0 "industry", CC0.
export const MAKI_INDUSTRY =
  '<svg viewBox="0 0 15 15" width="17" height="17" aria-hidden="true" fill="currentColor"><path d="M14,1v12H1V8.72c0.0016-0.1419,0.0634-0.2764,0.17-0.37l3-3.22c0.2074-0.1823,0.5234-0.1618,0.7056,0.0456C4.9568,5.268,5.0011,5.387,5,5.51v3l3.16-3.37c0.2025-0.1878,0.5188-0.1759,0.7066,0.0266C8.9532,5.2599,9.0009,5.3827,9,5.51V11h3V1H14z"/></svg>';

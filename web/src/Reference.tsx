import { Layer, type LayerProps, Source } from "@vis.gl/react-maplibre";
import type { ExpressionSpecification } from "maplibre-gl";
import { t } from "./lang";

const NAME: ExpressionSpecification = [
  "coalesce",
  ["get", t("name:ru", "name:en")],
  ["get", t("name", "name:latin")],
  ["get", "name"],
];
const TEXT = { "text-field": NAME, "text-font": ["Golos Text Variable"], "text-max-width": 8 } satisfies Extract<
  LayerProps,
  { type: "symbol" }
>["layout"];
const HALO = { "text-halo-color": "#000000b3", "text-halo-width": 1.4 };
const TOWNS: ExpressionSpecification = ["match", ["get", "class"], ["city", "town"], true, false];

/** Roads, railways, towns, lakes, peaks and nature parks from OpenStreetMap, so that a reader can find their way. Far out, only what does not compete with the districts. */
export function Reference({ isClose }: { isClose: boolean }) {
  const close = { visibility: isClose ? "visible" : "none" } as const;
  return (
    <Source id="osm" type="vector" url="https://tiles.openfreemap.org/planet">
      <Layer
        id="parks"
        type="line"
        source-layer="park"
        layout={close}
        paint={{ "line-color": "#8fe3a8", "line-width": 1.5, "line-dasharray": [3, 2] }}
      />
      <Layer
        id="roads"
        type="line"
        source-layer="transportation"
        filter={["match", ["get", "class"], ["motorway", "trunk", "primary"], true, false]}
        paint={{ "line-color": "#ffe2a8", "line-opacity": isClose ? 0.9 : 0.45, "line-width": isClose ? 1.75 : 1 }}
      />
      <Layer
        id="lanes"
        type="line"
        source-layer="transportation"
        minzoom={8}
        filter={["match", ["get", "class"], ["secondary", "tertiary"], true, false]}
        layout={close}
        paint={{ "line-color": "#ffffff", "line-opacity": 0.45, "line-width": 0.75 }}
      />
      <Layer
        id="rails"
        type="line"
        source-layer="transportation"
        filter={["==", ["get", "class"], "rail"]}
        layout={close}
        paint={{ "line-color": "#ffffff", "line-width": 1.5, "line-dasharray": [2, 2] }}
      />
      <Layer
        id="lakes"
        type="symbol"
        source-layer="water_name"
        layout={{ ...TEXT, "text-size": 12 }}
        paint={{ ...HALO, "text-color": "#bfe3ff" }}
      />
      <Layer
        id="peaks"
        type="symbol"
        source-layer="mountain_peak"
        minzoom={8.5}
        filter={["all", ["==", ["get", "class"], "peak"], ["has", "ele"], ["<=", ["get", "rank"], 2]]}
        layout={{
          ...TEXT,
          ...close,
          "text-field": ["concat", "▲ ", NAME, "\n", ["to-string", ["get", "ele"]], t(" м", " m")],
          "text-size": 11,
        }}
        paint={{ ...HALO, "text-color": "#f3e3d0" }}
      />
      <Layer
        id="park-names"
        type="symbol"
        source-layer="park"
        filter={["==", ["get", "rank"], 1]}
        layout={{ ...TEXT, ...close, "text-size": 12 }}
        paint={{ ...HALO, "text-color": "#a9f0bf" }}
      />
      <Layer
        id="villages"
        type="symbol"
        source-layer="place"
        minzoom={9.5}
        filter={["==", ["get", "class"], "village"]}
        layout={{ ...TEXT, ...close, "text-size": 11 }}
        paint={{ ...HALO, "text-color": "#e8e4de" }}
      />
      <Layer
        id="towns"
        type="symbol"
        source-layer="place"
        filter={TOWNS}
        layout={{ ...TEXT, ...close, "text-size": 14 }}
        paint={{ ...HALO, "text-color": "#ffffff" }}
      />
    </Source>
  );
}

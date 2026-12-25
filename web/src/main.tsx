import "@fontsource/schibsted-grotesk/400.css";
import "@fontsource/schibsted-grotesk/500.css";
import "@fontsource/schibsted-grotesk/600.css";
import "maplibre-gl/dist/maplibre-gl.css";
import "./styles.css";
import { createRoot } from "react-dom/client";
import { App } from "./App";

// `VITE_SAVED=1 vite build --base ./` makes a page that needs no server: it reads every answer from saved.json.
if (import.meta.env.VITE_SAVED) window.SNAPSHOT = await (await fetch("saved.json")).json();

createRoot(document.getElementById("root")!).render(<App />);

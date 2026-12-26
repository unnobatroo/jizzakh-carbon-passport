import count from "./art/tortoise-count.webp";
import lost from "./art/tortoise-lost.webp";
import missing from "./art/tortoise-missing.webp";
import read from "./art/tortoise-read.webp";
import search from "./art/tortoise-search.webp";

/** Sized by the tortoise, not the picture: what it holds takes up more of some pictures than of others. */
const PICTURES = {
  count: { src: count, width: 110, height: 76 },
  lost: { src: lost, width: 96, height: 74 },
  missing: { src: missing, width: 110, height: 75 },
  read: { src: read, width: 110, height: 83 },
  search: { src: search, width: 96, height: 74 },
};

/** The one decorative character. It says nothing the text beside it does not, so screen readers skip it. */
export const Tortoise = ({ pose }: { pose: keyof typeof PICTURES }) => <img className="tortoise" {...PICTURES[pose]} alt="" />;

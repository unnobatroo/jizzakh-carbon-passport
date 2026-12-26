import bulb from "./art/tortoise-bulb.webp";
import count from "./art/tortoise-count.webp";
import factory from "./art/tortoise-factory.webp";
import lost from "./art/tortoise-lost.webp";
import missing from "./art/tortoise-missing.webp";
import read from "./art/tortoise-read.webp";
import sapling from "./art/tortoise-sapling.webp";
import search from "./art/tortoise-search.webp";

/** Sized by the tortoise, not the picture: what it holds takes up more of some pictures than of others. */
const PICTURES = {
  bulb: { src: bulb, width: 104, height: 72 },
  count: { src: count, width: 110, height: 76 },
  factory: { src: factory, width: 104, height: 73 },
  lost: { src: lost, width: 96, height: 74 },
  missing: { src: missing, width: 110, height: 75 },
  read: { src: read, width: 110, height: 83 },
  sapling: { src: sapling, width: 107, height: 72 },
  search: { src: search, width: 96, height: 74 },
};

export type Pose = keyof typeof PICTURES;

/** The one decorative character. It says nothing the text beside it does not, so screen readers skip it. */
export const Tortoise = ({ pose }: { pose: Pose }) => <img className="tortoise" {...PICTURES[pose]} alt="" />;

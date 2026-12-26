import lost from "./art/tortoise-lost.webp";
import read from "./art/tortoise-read.webp";
import search from "./art/tortoise-search.webp";

/** The book takes up part of its picture, so that one is shown wider to draw the tortoise itself as large as in the others. */
const PICTURES = {
  lost: { src: lost, width: 96, height: 74 },
  read: { src: read, width: 110, height: 83 },
  search: { src: search, width: 96, height: 74 },
};

/** The one decorative character. It says nothing the text beside it does not, so screen readers skip it. */
export const Tortoise = ({ pose }: { pose: keyof typeof PICTURES }) => <img className="tortoise" {...PICTURES[pose]} alt="" />;

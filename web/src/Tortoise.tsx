import lost from "./art/tortoise-lost.webp";
import read from "./art/tortoise-read.webp";
import search from "./art/tortoise-search.webp";

const PICTURES = { lost, read, search };

/** The one decorative character. It says nothing the text beside it does not, so screen readers skip it. */
export const Tortoise = ({ pose }: { pose: keyof typeof PICTURES }) => <img className="tortoise" src={PICTURES[pose]} width={120} height={98} alt="" />;

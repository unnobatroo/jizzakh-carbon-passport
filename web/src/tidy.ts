/** Hides the pins and names that a panel, the edge of the map or each other would cut. */
export function tidy(map: HTMLElement) {
  const edge = map.getBoundingClientRect();
  const taken = [...map.querySelectorAll(".shown, .layers, .maplibregl-ctrl")].map((e) => e.getBoundingClientRect());
  const pins: DOMRect[] = [];
  for (const label of [
    ...map.querySelectorAll<HTMLElement>(".plant:not(.pinned)"),
    ...map.querySelectorAll<HTMLElement>(".district"),
    ...map.querySelectorAll<HTMLElement>(".site"),
  ]) {
    const { x, y, width, height } = label.getBoundingClientRect();
    const box = new DOMRect(x + 6, y + 3, width - 12, height - 6); // the letters without most of the padding
    const isPlant = label.matches(".plant"); // two plants may overlap a little, and so may the small places without a figure
    const isSite = label.matches(".site");
    const isFree =
      box.left >= edge.left &&
      box.right <= edge.right &&
      box.top >= edge.top &&
      box.bottom <= edge.bottom &&
      ![...taken, ...(isPlant ? [] : pins)].some(
        (t) => box.left < t.right && box.right > t.left && box.top < t.bottom && box.bottom > t.top,
      );
    if ("hovered" in label.dataset || label.closest(".spot:is(:hover, :focus-within)")) continue; // the caption grows while a name or a pin is under the pointer
    label.style.visibility = isFree ? "" : "hidden";
    if (isFree && !isSite) (isPlant ? pins : taken).push(box);
  }
}

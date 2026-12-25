// The page (the router's view) is drawn once, outside the desktop and phone frames, and moved
// into whichever frame is showing (App.vue's Teleport). Crossing 768px swaps the frame, not
// the page: what's typed on it stays.
//
// pageTarget: the element the page goes in. Each frame hands over its own (pageSlot, a
// function ref) whenever it makes one: on mount, and when the desktop frame rebuilds its
// content area (a list and its document side by side turn the page scroll off). An element
// going away (null) changes nothing: the next one replaces it.
// fresh: bumped to draw the page afresh (back after a while in another tab, pull to refresh).
import { ref, shallowRef } from "vue";

export const fresh = ref(0);
export const pageTarget = shallowRef(null);
export function pageSlot(el) {
	if (el && el !== pageTarget.value) pageTarget.value = el;
}

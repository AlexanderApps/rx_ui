// Pull to refresh (a phone): pulling the page down from its top and letting go reloads it
// (the page drawn afresh, the badges counted again). Not from inside a dialog, a box that
// scrolls sideways, or a field; asks first when the page has unsaved changes.
import { onBeforeUnmount, onMounted, ref } from "vue";
import { anyDirty, askLeave } from "@/leave";

const READY = 70; // px pulled to refresh
const MAX = 110;

export function usePullRefresh(getScroller, onRefresh) {
	const pull = ref(0);
	const busy = ref(false);
	let startY = null;
	let startX = 0;
	let scroller = null;

	const blocked = (t) => !!t.closest?.('[role="dialog"], input, textarea, select, [contenteditable], .rx-chips, .overflow-x-auto');
	function start(e) {
		if (busy.value || e.touches.length !== 1 || !scroller || scroller.scrollTop > 0 || blocked(e.target)) return (startY = null);
		startY = e.touches[0].clientY;
		startX = e.touches[0].clientX;
	}
	function move(e) {
		if (startY == null) return;
		const dy = e.touches[0].clientY - startY;
		const dx = Math.abs(e.touches[0].clientX - startX);
		if (dy <= 0 || dx > dy || scroller.scrollTop > 0) return (pull.value = 0);
		pull.value = Math.min(MAX, dy * 0.5);
	}
	async function end() {
		if (startY == null) return;
		startY = null;
		const go = pull.value >= READY;
		pull.value = 0;
		if (!go) return;
		if (anyDirty() && (await askLeave(false)) !== "leave") return;
		busy.value = true;
		try {
			await onRefresh();
		} finally {
			setTimeout(() => (busy.value = false), 400);
		}
	}
	onMounted(() => {
		scroller = getScroller();
		scroller?.addEventListener("touchstart", start, { passive: true });
		scroller?.addEventListener("touchmove", move, { passive: true });
		scroller?.addEventListener("touchend", end, { passive: true });
		scroller?.addEventListener("touchcancel", end, { passive: true });
	});
	onBeforeUnmount(() => {
		for (const [ev, fn] of [["touchstart", start], ["touchmove", move], ["touchend", end], ["touchcancel", end]]) scroller?.removeEventListener(ev, fn);
	});
	return { pull, busy, READY };
}

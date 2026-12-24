// Coming back to RxPharm Plus after a while in another tab or app (the till, the desk, a
// call): the badges are counted again after half a minute away; a list screen is drawn afresh
// after two (not with unsaved changes, a dialog open, or on a document).
import { onBeforeUnmount, onMounted } from "vue";
import { refreshCounts } from "@/boot";
import { anyDirty } from "@/leave";

const COUNTS_AFTER = 30_000;
const LIST_AFTER = 120_000;

export function useComeBack(route, onStale) {
	let hiddenAt = null;
	function seen() {
		if (document.visibilityState === "hidden") {
			hiddenAt = Date.now();
			return;
		}
		if (hiddenAt == null) return;
		const away = Date.now() - hiddenAt;
		hiddenAt = null;
		if (away < COUNTS_AFTER) return;
		refreshCounts().catch(() => {});
		const list = !!route.meta?.action && !Object.keys(route.params || {}).length;
		const dialog = document.querySelector('[role="dialog"][data-state="open"], [role="alertdialog"][data-state="open"]');
		if (away >= LIST_AFTER && list && !dialog && !anyDirty()) onStale();
	}
	onMounted(() => document.addEventListener("visibilitychange", seen));
	onBeforeUnmount(() => document.removeEventListener("visibilitychange", seen));
}

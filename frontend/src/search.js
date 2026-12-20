// Finding an action by typing: rx_ui's own screens and links (boot) and the rest of Rx
// Home's tiles (rx_ui.api.nav.rx_home, fetched once). Used by the desktop's search (Ctrl K)
// and the phone's + sheet.
import { ref } from "vue";
import { call } from "frappe-ui";
import { bootNow } from "@/boot";

const desk = ref(null); // Rx Home's tiles, once fetched
let loading = null;

export function loadRxHome() {
	if (desk.value || loading) return loading;
	loading = call("rx_ui.api.nav.rx_home")
		.then((rows) => (desk.value = rows))
		.catch(() => (desk.value = []))
		.finally(() => (loading = null));
	return loading;
}

export const rxHome = desk;

/** Every word typed must appear in the name, description or area. Best first: names that
 *  start with what was typed, then names containing it, then the rest; rx_ui's own
 *  screens before Rx Home's at the same rank. */
export function search(txt, limit = 30) {
	const words = (txt || "").toLowerCase().split(/\s+/).filter(Boolean);
	if (!words.length) return [];
	const q = words.join(" ");
	const b = bootNow();
	const pool = [...(b?.actions || []).map((a) => ({ ...a, here: true })), ...(desk.value || [])];
	const hits = [];
	for (const a of pool) {
		const label = (a.label || "").toLowerCase();
		const hay = `${label} ${(a.description || "").toLowerCase()} ${(a.section || "").toLowerCase()}`;
		if (!words.every((w) => hay.includes(w))) continue;
		const rank = label.startsWith(q) ? 0 : label.includes(q) ? 1 : words.every((w) => label.includes(w)) ? 2 : 3;
		hits.push({ a, rank: rank * 2 + (a.here ? 0 : 1) });
	}
	hits.sort((x, y) => x.rank - y.rank);
	return hits.slice(0, limit).map((h) => h.a);
}

/** Open what was picked: a screen here, or a page elsewhere (new tab when it says so). */
export function openAction(a, router) {
	if (a.to) router.push(a.to);
	else if (a.url) {
		if (a.new_tab) window.open(a.url, "_blank", "noopener");
		else window.location.href = a.url;
	} else router.push("/" + a.key);
}

/** The desktop search's open state: the sidebar's "Find an action", Ctrl K / ⌘K. */
export const searchOpen = ref(false);

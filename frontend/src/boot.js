import { reactive } from "vue";
import { call } from "frappe-ui";

// www/rx.py puts the boot data on the page (window.rx_boot); the dev server asks for it.
// Reactive, so the drafts count can change while the app is open.
const state = reactive({ data: window.rx_boot || null });

export async function boot() {
	if (!state.data) state.data = await call("rx_ui.api.boot.get_boot");
	return state.data;
}

export function bootNow() {
	return state.data;
}

export async function refreshDrafts() {
	try {
		if (!state.data) return;
		const n = await call("rx_ui.api.drafts.drafts_count");
		// drafts are a line of To do: its count moves with them
		state.data.todo = Math.max(0, (state.data.todo || 0) + n - (state.data.drafts || 0));
		state.data.drafts = n;
	} catch {
		/* the count is a nicety */
	}
}

export async function logout() {
	try {
		await call("logout");
	} finally {
		window.location.href = "/login";
	}
}

/** After something changes what's waiting (a transfer sent or received): the counts again. */
export async function refreshCounts() {
	try {
		const fresh = await call("rx_ui.api.boot.get_boot");
		if (state.data) Object.assign(state.data, { badges: fresh.badges, drafts: fresh.drafts, todo: fresh.todo });
	} catch {
		/* the counts are a nicety */
	}
}

/** Pins and the working branch change what the app shows: keep boot in step. */
export async function savePins(keys) {
	const saved = await call("rx_ui.api.nav.set_pins", { keys });
	if (state.data) state.data.pins = saved;
	return saved;
}

export async function resetPins() {
	const saved = await call("rx_ui.api.nav.reset_pins");
	if (state.data) state.data.pins = saved;
	return saved;
}

export function isPinned(key) {
	return !!state.data?.pins?.includes(key);
}

export async function togglePin(key) {
	const now = state.data?.pins || [];
	return savePins(now.includes(key) ? now.filter((k) => k !== key) : [...now, key]);
}

export async function setBranch(branch) {
	const fresh = await call("rx_ui.api.nav.set_branch", { branch });
	if (state.data) Object.assign(state.data, fresh);
	return fresh;
}

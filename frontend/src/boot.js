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
		if (state.data) state.data.drafts = await call("rx_ui.api.drafts.drafts_count");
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
		if (state.data) Object.assign(state.data, { badges: fresh.badges, drafts: fresh.drafts });
	} catch {
		/* the counts are a nicety */
	}
}

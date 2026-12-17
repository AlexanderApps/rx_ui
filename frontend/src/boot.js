import { call } from "frappe-ui";

// www/rx.py puts the boot data on the page (window.rx_boot); the dev server asks for it
let cached = window.rx_boot || null;

export async function boot() {
	if (!cached) cached = await call("rx_ui.api.boot.get_boot");
	return cached;
}

export function bootNow() {
	return cached;
}

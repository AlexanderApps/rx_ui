// The theme: light, dark or system (follows the device). The same setting as the desk's
// (User → Desk Theme), so the two always match: read from the boot at start, saved
// back to the desk when changed here. frappe-ui flips its colour tokens on <html data-theme>.
import { useColorScheme } from "frappe-ui";
import { api, errorText } from "./api";

export const THEMES = [
	{ value: "light", label: "Light", icon: "lucide-sun" },
	{ value: "dark", label: "Dark", icon: "lucide-moon" },
	{ value: "system", label: "System", icon: "lucide-monitor" },
];

const scheme = useColorScheme();
export const theme = scheme.colorScheme; // readonly ref

/** At start: the desk's choice wins over what this browser last used. */
export function initTheme(b) {
	if (b?.theme && b.theme !== scheme.colorScheme.value) scheme.setColorScheme(b.theme);
}

export async function setTheme(value) {
	const before = scheme.colorScheme.value;
	scheme.setColorScheme(value);
	try {
		await api("rx_ui.api.boot.set_theme", { theme: value });
	} catch (e) {
		scheme.setColorScheme(before);
		throw new Error(errorText(e));
	}
}

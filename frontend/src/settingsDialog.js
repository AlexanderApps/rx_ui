// The settings dialog (components/settings/RxSettings.vue), mounted once in App.vue: opened
// from the account menu, Me, /settings and Ctrl+Shift+, (frappe-ui's shortcut).
import { reactive } from "vue";

export const settings = reactive({ open: false, tab: "profile", section: null, loaded: false });

/** Open at a tab (profile, password, preferences, pinned, pharmacy, pharmacy:<group>), and
 * for a pharmacy tab optionally one section opened (its key). */
export function openSettings(tab = "profile", section = null) {
	settings.tab = tab;
	settings.section = section;
	settings.loaded = true;
	settings.open = true;
}

// Ctrl+Shift+, (Cmd on a Mac) opens and closes it, as frappe-ui's own shortcut would: kept here
// so it works before the dialog's code is loaded
window.addEventListener("keydown", (e) => {
	if (e.key === "," || e.code === "Comma") {
		if (e.shiftKey && (e.ctrlKey || e.metaKey) && !e.altKey) {
			e.preventDefault();
			if (settings.open) settings.open = false;
			else openSettings(settings.tab || "profile");
		}
	}
});

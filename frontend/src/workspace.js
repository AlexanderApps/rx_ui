// Workspaces (rx_ui.workspaces): which kind of work the sidebar and Home show. Boot brings
// the person's workspaces, the one they're in and each screen's workspaces (a.spaces).
// The workspace follows the screen opened (unless it's pinned or shared), and is saved for
// the person, so it's the same on their other devices.
import { computed, watch } from "vue";
import { call } from "frappe-ui";
import { bootNow } from "@/boot";

const b = computed(() => bootNow());
export const workspaces = computed(() => b.value?.workspaces || []);
export const workspace = computed(() => b.value?.workspace || workspaces.value[0]?.key || null);
export const current = computed(() => workspaces.value.find((w) => w.key === workspace.value) || null);

let saving = null;
export function setWorkspace(key) {
	if (!b.value || !key || key === b.value.workspace || !workspaces.value.some((w) => w.key === key)) return;
	b.value.workspace = key;
	clearTimeout(saving); // a few quick switches save once
	saving = setTimeout(() => call("rx_ui.workspaces.set_workspace", { workspace: key }).catch(() => {}), 600);
}

/** Screens (not apps) in a workspace, in the server's order. */
export function inWorkspace(key) {
	return (b.value?.actions || []).filter((a) => !a.url && (a.spaces || []).includes(key));
}

/** What's waiting in each workspace: its screens' counts added up (a screen kept out of the
 *  sidebar has its count on the screen it's reached from: counted there, once). */
export const counts = computed(() => {
	const out = {};
	for (const w of workspaces.value)
		out[w.key] = inWorkspace(w.key)
			.filter((a) => a.sidebar !== false)
			.reduce((n, a) => n + (b.value?.badges?.[a.key] || 0), 0);
	return out;
});

/** The screen a route belongs to (an action key), if any. */
export function actionOf(route) {
	if (route.meta.form) return `f/${route.params.key}`;
	return route.meta.action || null;
}

/** Keep the workspace on the screen being shown: opening a screen of another workspace
 * (from search, Home, a notification) switches to it, unless it's pinned. */
export function followRoute(route) {
	watch(
		() => route.fullPath,
		() => {
			const key = actionOf(route);
			if (!key || b.value?.pins?.includes(key)) return;
			const a = (b.value?.actions || []).find((x) => x.key === key);
			const spaces = a?.spaces || [];
			if (spaces.length && !spaces.includes(workspace.value)) setWorkspace(spaces[0]);
		},
		{ immediate: true },
	);
}

/** Alt+1…4 (⌃1…4 on a Mac: ⌘1… switch the browser's tabs) switch workspace. */
export function workspaceKeys(e) {
	const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
	const mod = mac ? e.ctrlKey && !e.metaKey && !e.altKey : e.altKey && !e.ctrlKey && !e.metaKey;
	if (!mod || e.shiftKey) return false;
	const n = Number(e.code?.startsWith("Digit") ? e.code.slice(5) : e.key);
	const w = workspaces.value[n - 1];
	if (!w) return false;
	e.preventDefault();
	setWorkspace(w.key);
	return true;
}
export const shortcutLabel = (n) => (/Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent) ? `⌃${n}` : `Alt+${n}`);

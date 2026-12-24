// "Leave without saving?": Save draft (when the page can) / Leave / Stay.
import { onBeforeUnmount, onMounted } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { dialog } from "frappe-ui";

export function askLeave(canSave = false) {
	return new Promise((resolve) => {
		let done = false;
		const finish = (v) => {
			if (!done) resolve(v);
			done = true;
		};
		dialog.confirm({
			title: "Leave without saving?",
			message: "What you entered here isn't saved yet.",
			actions: [
				...(canSave ? [{ label: "Save draft", variant: "solid", onClick: ({ close }) => (close(), finish("save")) }] : []),
				{ label: "Leave", theme: "red", variant: "subtle", onClick: ({ close }) => (close(), finish("leave")) },
				{ label: "Stay", variant: "ghost", onClick: ({ close }) => (close(), finish("stay")) },
			],
			onCancel: () => finish("stay"),
		});
	});
}

/** In a page: ask before leaving while dirty() is true (nothing to save as a draft):
 * our dialog inside the app, the browser's own when the tab is closed or reloaded. */
// the pages open now that have unsaved changes to ask about (pull to refresh asks too)
const guards = new Set();
export const anyDirty = () => [...guards].some((d) => d());

export function useLeaveGuard(dirty) {
	onBeforeRouteLeave(async () => (dirty() ? (await askLeave(false)) === "leave" : true));
	onMounted(() => guards.add(dirty));
	onBeforeUnmount(() => guards.delete(dirty));
	const unload = (e) => {
		if (dirty()) {
			e.preventDefault();
			e.returnValue = "";
		}
	};
	onMounted(() => window.addEventListener("beforeunload", unload));
	onBeforeUnmount(() => window.removeEventListener("beforeunload", unload));
}

/** A yes/no question: resolves true on yes. */
export function confirmAction(title, message, yes, theme = "red") {
	return new Promise((resolve) => {
		let done = false;
		const finish = (v) => {
			if (!done) resolve(v);
			done = true;
		};
		dialog.confirm({
			title,
			message,
			actions: [
				{ label: yes, theme, variant: "solid", onClick: ({ close }) => (close(), finish(true)) },
				{ label: "Cancel", variant: "ghost", onClick: ({ close }) => (close(), finish(false)) },
			],
			onCancel: () => finish(false),
		});
	});
}

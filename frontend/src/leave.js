// "Leave without saving?": Save draft (when the page can) / Leave / Stay.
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

/** In a page: ask before leaving while dirty() is true (nothing to save as a draft). */
export function useLeaveGuard(dirty) {
	onBeforeRouteLeave(async () => (dirty() ? (await askLeave(false)) === "leave" : true));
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

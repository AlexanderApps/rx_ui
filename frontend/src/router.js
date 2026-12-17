import { createRouter, createWebHistory } from "vue-router";
import { dialog } from "frappe-ui";
import { boot } from "./boot";
import { anyDirty, forget, peek } from "./stores/forms";
import { receiveDirty, resetReceive } from "./stores/receive";

const routes = [
	{ path: "/", name: "home", component: () => import("./pages/Home.vue"), meta: { tab: true } },
	{ path: "/drafts", name: "drafts", component: () => import("./pages/Drafts.vue"), meta: { tab: true } },
	{ path: "/me", name: "me", component: () => import("./pages/Me.vue"), meta: { tab: true } },
	{ path: "/receive", name: "receive", component: () => import("./pages/receive/Receive.vue"), meta: { action: "receive" } },
	{ path: "/f/:key", name: "form-list", component: () => import("./pages/forms/FormsPage.vue"), meta: { form: true, split: true } },
	{ path: "/f/:key/:name", name: "form", component: () => import("./pages/forms/FormsPage.vue"), meta: { form: true, split: true } },
	{ path: "/:pathMatch(.*)*", redirect: "/" },
];

const router = createRouter({ history: createWebHistory("/rx"), routes });

// a screen the person may not use goes back home (the server refuses it anyway)
router.beforeEach(async (to) => {
	const action = to.meta.form ? `f/${to.params.key}` : to.meta.action;
	if (!action) return true;
	const b = await boot();
	return b.actions.some((a) => a.key === action) ? true : { name: "home" };
});

// leaving a form or a delivery with unsaved changes asks first: Save draft / Leave / Stay
function ask(save) {
	return new Promise((resolve) => {
		let done = false;
		const finish = (v) => {
			if (!done) resolve(v);
			done = true;
		};
		dialog.confirm({
			title: "Leave without saving?",
			message: "What you typed here isn't saved yet.",
			actions: [
				...(save ? [{ label: "Save draft", variant: "solid", onClick: ({ close }) => (close(), finish("save")) }] : []),
				{ label: "Leave", theme: "red", variant: "subtle", onClick: ({ close }) => (close(), finish("leave")) },
				{ label: "Stay", variant: "ghost", onClick: ({ close }) => (close(), finish("stay")) },
			],
			onCancel: () => finish("stay"),
		});
	});
}

router.beforeEach(async (to, from) => {
	if (from.name === "form") {
		const key = from.params.key;
		const name = from.params.name === "new" ? null : decodeURIComponent(from.params.name);
		const same = to.name === "form" && to.params.key === key && (to.params.name === from.params.name || (!name && to.params.name !== "new"));
		const f = peek(key, name);
		if (same || !f?.s.dirty) return true;
		const choice = await ask(!f.missing.value.length);
		if (choice === "stay") return false;
		if (choice === "save") return (await f.save(false)) ? true : false;
		forget(key, name);
		return true;
	}
	if (from.name === "receive" && to.name !== "receive" && receiveDirty()) {
		const choice = await ask(false);
		if (choice === "stay") return false;
		resetReceive();
	}
	return true;
});

window.addEventListener("beforeunload", (e) => {
	if (anyDirty() || receiveDirty()) {
		e.preventDefault();
		e.returnValue = "";
	}
});

export default router;

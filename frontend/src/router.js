import { createRouter, createWebHistory } from "vue-router";
import { boot } from "./boot";

const routes = [
	{ path: "/", name: "home", component: () => import("./pages/Home.vue") },
	{ path: "/receive", name: "receive", component: () => import("./pages/receive/Receive.vue"), meta: { action: "receive" } },
	{ path: "/f/:key", name: "form-list", component: () => import("./pages/forms/FormList.vue"), meta: { form: true } },
	{ path: "/f/:key/:name", name: "form", component: () => import("./pages/forms/FormEdit.vue"), meta: { form: true } },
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

export default router;

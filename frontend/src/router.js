import { createRouter, createWebHistory } from "vue-router";
import { boot } from "./boot";

const routes = [
	{ path: "/", name: "home", component: () => import("./pages/Home.vue") },
	{ path: "/receive", name: "receive", component: () => import("./pages/receive/Receive.vue"), meta: { action: "receive" } },
	{ path: "/:pathMatch(.*)*", redirect: "/" },
];

const router = createRouter({ history: createWebHistory("/rx"), routes });

// a screen the person may not use goes back home (the server refuses it anyway)
router.beforeEach(async (to) => {
	if (!to.meta.action) return true;
	const b = await boot();
	return b.actions.some((a) => a.key === to.meta.action) ? true : { name: "home" };
});

export default router;

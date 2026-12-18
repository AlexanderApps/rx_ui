import { createApp } from "vue";
import { setConfig, frappeRequest } from "frappe-ui";
import App from "./App.vue";
import { boot } from "./boot";
import router from "./router";
import { initTheme } from "./theme";
import "./index.css";

setConfig("resourceFetcher", frappeRequest);

boot()
	.then(initTheme)
	.catch(() => {})
	.finally(() => createApp(App).use(router).mount("#app"));

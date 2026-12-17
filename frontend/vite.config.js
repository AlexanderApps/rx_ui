import path from "node:path";
import vue from "@vitejs/plugin-vue";
import frappeui from "frappe-ui/vite";
import { defineConfig } from "vite";

// Built into the app: assets -> rx_ui/public/frontend (served at /assets/rx_ui/frontend/),
// the page -> rx_ui/www/rx.html with the boot data filled in by www/rx.py (jinja).
export default defineConfig({
	plugins: [
		frappeui({
			frappeProxy: true,
			jinjaBootData: true,
			buildConfig: {
				outDir: "../rx_ui/public/frontend",
				indexHtmlPath: "../rx_ui/www/rx.html",
				baseUrl: "/assets/rx_ui/frontend/",
			},
		}),
		vue(),
	],
	resolve: { alias: { "@": path.resolve(__dirname, "src") } },
	server: { port: 8080 },
});

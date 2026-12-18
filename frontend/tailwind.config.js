import containerQueries from "@tailwindcss/container-queries";
import preset, { content } from "frappe-ui/tailwind";

export default {
	presets: [preset],
	content: [...content, "./index.html", "./src/**/*.{vue,js,ts}"],
	// pages lay out by the room they have (a page beside a list has less than the window)
	plugins: [containerQueries],
};

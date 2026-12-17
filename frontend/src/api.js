import { call } from "frappe-ui";

/** The server's message for a failed call, as plain text. */
export function errorText(e) {
	const msgs = (e?.messages || []).map((m) => {
		try {
			const j = typeof m === "string" && m.startsWith("{") ? JSON.parse(m) : null;
			return j?.message || m;
		} catch {
			return m;
		}
	});
	const raw = msgs.filter(Boolean).join(" ") || e?.message || "Something went wrong";
	const div = document.createElement("div");
	div.innerHTML = raw;
	return (div.textContent || raw).replace(/\s+/g, " ").trim();
}

export const api = (method, args) => call(method, args);

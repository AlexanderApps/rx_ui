// A file up to the site (Frappe's upload_file), private, as the signed-in person. Gives
// its file_url. The CSRF token is on the page (www/rx.py).

export async function uploadFile(file, { isPrivate = true } = {}) {
	const form = new FormData();
	form.append("file", file, file.name);
	form.append("is_private", isPrivate ? "1" : "0");
	const res = await fetch("/api/method/upload_file", {
		method: "POST",
		body: form,
		headers: { Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
	});
	let body = {};
	try {
		body = await res.json();
	} catch {
		/* not JSON: the status says enough */
	}
	if (!res.ok || !body.message?.file_url) {
		let msgs = [];
		try {
			msgs = JSON.parse(body._server_messages || "[]");
		} catch {
			msgs = [];
		}
		const err = new Error(body.exception?.split(":").slice(1).join(":").trim() || `Upload failed (${res.status})`);
		err.messages = msgs;
		throw err;
	}
	return body.message.file_url;
}

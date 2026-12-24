"""/rx and every /rx/... path: the single-page app (built from frontend/ into rx.html).
A visitor who isn't signed in is sent to log in and back."""

import frappe
from frappe import _

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		path = frappe.local.request.path if getattr(frappe.local, "request", None) else "/rx"
		frappe.local.flags.redirect_location = f"/login?redirect-to={frappe.utils.quote(path)}"
		raise frappe.Redirect(302)  # not 301: a browser would keep sending them to log in
	from rx_ui.api.boot import boot

	context.no_cache = 1
	# frappe-ui's build writes each key of `boot` onto window (vite jinjaBootData)
	context.boot = {"csrf_token": frappe.sessions.get_csrf_token(), "rx_boot": boot()}
	# set on <html> before the page paints (index.html), so a dark theme doesn't flash light
	context.theme = context.boot["rx_boot"]["theme"]
	context.lang = frappe.local.lang or "en"
	context.title = _("RxPharm Plus")
	frappe.db.commit()  # nosemgrep -- the csrf token is kept in the session
	return context

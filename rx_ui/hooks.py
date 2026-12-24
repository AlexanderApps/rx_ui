app_name = "rx_ui"
app_title = "RxPharm Plus"
app_publisher = "Alexander Appiah"
app_description = "RxPharm Plus: the everyday actions as a fast Vue 3 + frappe-ui app at /rx"
app_email = "alexanderapps6699@gmail.com"
app_license = "Proprietary"
# rx_ui shows rx_setup and rx_stock and cannot work without them; rx_care and rx_delivery are
# optional (their screens appear when installed). rx_ui.compat holds the versions and contracts.
required_apps = ["frappe", "erpnext", "rx_setup", "rx_stock"]

# the single-page app: every /rx/... path is served by www/rx.py (the router is in the browser)
website_route_rules = [
	{"from_route": "/rx/<path:app_path>", "to_route": "rx"},
]

# Rx Home (rx_setup) keeps its own cards, pointing at the desk (RxPharm): rx_ui replaces none.
# It adds one: RxPharm Plus (this app, at /rx), right after RxLabel's Print label. ACTIONS'
# `home` entries only say which RxPharm Plus screen a card's key opens here (rx_ui.api.nav).
rx_home_tiles = [
	{
		"key": "rxpharm_plus",
		"order": 21,  # after Print label (20), before Today's sales (30)
		"label": "RxPharm Plus",
		"section": "Sell",
		"icon": "sparkles",
		"kind": "url",
		"target": "/rx",
		"app": "rx_ui",
		"check": "rx_ui.landing.can_open",
	}
]

# rx_ui is the default view (rx_ui.landing): regular staff land in /rx after logging in and at
# the desk's front door; System Managers and the Rx Power User role keep the desk
on_session_creation = "rx_ui.landing.on_session_creation"
update_website_context = "rx_ui.landing.update_website_context"
after_migrate = "rx_ui.landing.after_migrate"
# stop a migrate when an app rx_ui shows is too old or speaks another ui_api contract
before_migrate = "rx_ui.compat.before_migrate"

app_name = "rx_ui"
app_title = "Rx UI"
app_publisher = "Alexander Appiah"
app_description = "RxPharm fast screens: the everyday actions as a Vue 3 + frappe-ui app at /rx"
app_email = "alexanderapps6699@gmail.com"
app_license = "Proprietary"
required_apps = ["frappe", "erpnext"]

# the single-page app: every /rx/... path is served by www/rx.py (the router is in the browser)
website_route_rules = [
	{"from_route": "/rx/<path:app_path>", "to_route": "rx"},
]

# Rx Home (rx_setup): a tile for each screen the person may use
rx_home_tiles = "rx_ui.api.boot.home_tiles"

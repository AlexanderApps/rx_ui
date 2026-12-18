// Icons by name, as the server sends them (rx_ui.api.boot / rx_ui.forms). Class icons
// must be written out in full here for Tailwind to keep them.
export const ICONS = {
	truck: "lucide-truck",
	"clipboard-list": "lucide-clipboard-list",
	receipt: "lucide-receipt",
	wallet: "lucide-wallet",
	house: "lucide-house",
	"arrow-left-right": "lucide-arrow-left-right",
	"scan-search": "lucide-scan-search",
	"clipboard-check": "lucide-clipboard-check",
	"archive-x": "lucide-archive-x",
	scan: "lucide-scan-barcode",
	users: "lucide-users",
	"shopping-cart": "lucide-shopping-cart",
	tag: "lucide-tag",
	"hand-coins": "lucide-hand-coins",
	banknote: "lucide-banknote",
	drafts: "lucide-file-pen",
	user: "lucide-circle-user",
	default: "lucide-square",
};
export const icon = (name) => ICONS[name] || ICONS.default;

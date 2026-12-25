// The transfer prints (rx_setup print formats on Stock Entry), opened in the desk's print view.
const url = (name, format) =>
	`/printview?doctype=Stock%20Entry&name=${encodeURIComponent(name)}&format=${encodeURIComponent(format)}&no_letterhead=1&trigger_print=1`;

// travels with the stock: from/to, lines, Issued / Carried / Received by
export const transferNote = (name) => url(name, "Rx Transfer Note");
// for whoever picks a draft from the shelves, in walking order
export const pickSheet = (name) => url(name, "Rx Transfer Pick Sheet");

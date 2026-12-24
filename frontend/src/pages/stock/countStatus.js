// A stock count's status (rx_stock's Rx Stock Count Session) as the count screens show it.
export const STATUS = {
	Draft: { theme: "gray", label: "Set up" },
	Counting: { theme: "blue", label: "Counting" },
	Review: { theme: "amber", label: "To review" },
	Submitted: { theme: "green", label: "Posted" },
	Cancelled: { theme: "red", label: "Cancelled" },
};

export const TYPES = [
	{ value: "Full", label: "Full", hint: "Everything in stock in the warehouse" },
	{ value: "Partial", label: "Partial", hint: "The items you list, or a shelf zone's" },
	{ value: "Spot", label: "Spot check", hint: "A number of items drawn at random" },
];

// One colour per meaning, for every status badge in RxPharm Plus, so a glance reads the same on
// every screen:
//   gray   not started, or over with nothing left to do (Draft, Closed, Cancelled, Rejected)
//   blue   moving along, nothing needed from you (Open, Submitted, In transit, To receive)
//   amber  your turn: someone here must act (To review, To post, Waiting for approval, Unpaid)
//   green  done well (Paid, Received, Completed, Approved)
//   red    wrong or stopped (Expired, Overdue, Bounced, Problems)
// Matched on the status's words, any case; a status not listed is gray. A screen may still
// name its own colour for something that isn't a status (a shelf's type, a check).

const MEANINGS = {
	gray: [
		"draft", "not sent yet", "closed", "cancelled", "canceled", "rejected", "return", "debit note issued", "credit note issued",
		"internal transfer", "recalled", "discarded", "superseded", "substituted", "not receiving", "dismissed", "snoozed", "lost",
	],
	blue: [
		"open", "submitted", "ordered", "issued", "in transit", "reading", "sent", "picked", "out for delivery", "assigned",
		"to receive", "to deliver", "to bill", "to receive and bill", "to deliver and bill", "partially ordered", "partially received",
		"part received", "partly fulfilled", "partly", "pending", "replied", "quoted", "counting", "in progress",
	],
	amber: [
		"needs review", "to review", "to post", "to approve", "pending approval", "waiting for approval", "waiting for order approval",
		"order to approve", "on hold", "unpaid", "partly paid", "partially paid", "to fix", "to count", "short",
	],
	green: [
		"approved", "paid", "received", "completed", "delivered", "done", "transferred", "fulfilled", "arrived", "ready",
		"posted", "manufactured", "accepted", "deposited", "cleared",
	],
	red: [
		"expired", "overdue", "stopped", "bounced", "problems", "problem", "refused", "declined", "unavailable", "failed",
		"blocked", "damaged",
	],
};

const BY_WORD = {};
for (const [theme, words] of Object.entries(MEANINGS)) for (const w of words) BY_WORD[w] = theme;

/** The badge colour for a status ("Open" → "blue"); `fallback` when it isn't listed. */
export function statusTheme(status, fallback = "gray") {
	return BY_WORD[String(status || "").trim().toLowerCase()] || fallback;
}

/** Whether a status asks for attention in a list (amber: your turn; red: wrong). */
export function needsEye(status) {
	const t = statusTheme(status);
	return t === "amber" || t === "red" ? t : null;
}

/** A list row's left edge for a status that needs attention (classes), else "". */
export function rowEdge(status) {
	const t = needsEye(status);
	return t === "red" ? "rx-edge-red" : t === "amber" ? "rx-edge-amber" : "";
}

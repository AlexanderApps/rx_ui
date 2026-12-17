// The delivery being received, kept outside the page (survives a change of frame).
import { useReceive } from "@/pages/receive/useReceive";

let current = null;

export function receiveState() {
	if (!current) current = useReceive();
	return current;
}

/** Something typed on the lines and not saved. */
export function receiveDirty() {
	const r = current;
	return !!r && r.s.step === "lines" && r.s.lines.some((l) => Number(l.qty) > 0 && (l.batch_no || l.expiry_date || r.s.direct));
}

export function resetReceive() {
	current?.again();
}

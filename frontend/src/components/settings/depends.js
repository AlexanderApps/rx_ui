// Rx Setup's depends-on, as the desk reads it: a fieldname (shown when it's set) or
// eval:<expression over doc>. An expression that fails shows the option.
export function shown(field, doc) {
	const d = field.depends_on;
	if (!d) return true;
	if (d.startsWith("eval:")) {
		try {
			// eslint-disable-next-line no-new-func
			return !!new Function("doc", `return (${d.slice(5)});`)(doc);
		} catch {
			return true;
		}
	}
	const v = doc[d];
	return Array.isArray(v) ? v.length > 0 : !!v;
}

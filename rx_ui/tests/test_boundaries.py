"""rx_ui reaches the domain apps only through their ui_api (rx_stock.ui_api, …): no import
from another module of theirs, no page calling another of their endpoints, and nothing
private (a name starting with "_"). One app at a time, as each gets its ui_api (BOUNDED).
bench --site <test-site> run-tests --module rx_ui.tests.test_boundaries
"""

import os
import re
import unittest

import frappe

BOUNDED = ("rx_stock", "rx_care", "rx_delivery", "rx_setup", "rx_pharmily")


def _files():
	root = frappe.get_app_path("rx_ui")
	front = os.path.join(os.path.dirname(root), "frontend", "src")
	for base, exts in ((root, (".py",)), (front, (".js", ".vue"))):
		for d, dirs, fs in os.walk(base):
			dirs[:] = [x for x in dirs if x not in ("tests", "node_modules", "public", "_qa")]
			for f in fs:
				if f.endswith(exts):
					yield os.path.join(d, f)


class TestBoundaries(unittest.TestCase):
	def test_only_ui_api(self):
		bad = []
		for app in BOUNDED:
			# "from rx_stock.x import", "import rx_stock.x", "rx_stock.x.y" in a string (hooks, badges,
			# pages' calls), "/api/method/rx_stock.x" in a link
			pat = re.compile(rf"(?:from\s+{app}(?:\.(?!ui_api\b)\w+)+\s+import|from\s+{app}\s+import\s+(?!ui_api\b)\w+|import\s+{app}\.(?!ui_api\b)|[\"'`]{app}\.(?!ui_api\b)\w|/api/method/{app}\.(?!ui_api\b)\w)")
			priv = re.compile(rf"{app}\.ui_api\.(_\w+)|from\s+{app}\.ui_api\s+import\s+[^\n]*\b_\w+")
			for path in _files():
				for n, line in enumerate(open(path, encoding="utf-8"), 1):
					code = line.split("#", 1)[0] if path.endswith(".py") else line
					if pat.search(code) or priv.search(code):
						bad.append(f"{os.path.relpath(path, frappe.get_app_path('rx_ui', '..'))}:{n}: {line.strip()[:120]}")
		self.assertEqual(bad, [], "rx_ui reaches past a domain app's ui_api:\n" + "\n".join(bad))

	def test_no_pos_next_internals(self):
		"""POS Next is reached through rx_setup.ui_api.pos, never imported by rx_ui itself."""
		pat = re.compile(r"(?:from\s+pos_next[\w.]*\s+import|import\s+pos_next)")
		bad = [f"{os.path.basename(p)}:{n}" for p in _files() if p.endswith(".py") for n, line in enumerate(open(p, encoding="utf-8"), 1) if pat.search(line.split("#", 1)[0])]
		self.assertEqual(bad, [], "rx_ui imports POS Next directly: " + ", ".join(bad))

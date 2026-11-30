# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TrustCenterSettings(Document):
	def validate(self):
		if self.ai_enabled and not (self.ai_base_url and self.ai_model):
			frappe.throw(_("Set the AI base URL and model, or switch AI drafting off."))
		if self.ai_base_url and not self.ai_base_url.startswith(("https://", "http://localhost", "http://127.0.0.1")):
			frappe.throw(_("The AI endpoint must use HTTPS."))
		self.auto_approve_domains = "\n".join(
			d.strip().lower().lstrip("@") for d in (self.auto_approve_domains or "").splitlines() if d.strip())

	def on_update(self):
		frappe.clear_document_cache(self.doctype, self.name)

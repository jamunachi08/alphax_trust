# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TrustDocument(Document):
	def validate(self):
		if self.file and self.access_level == "NDA":
			is_private = frappe.db.get_value("File", {"file_url": self.file}, "is_private")
			if not is_private and not self.file.startswith("/private/"):
				frappe.throw(_("NDA documents must be uploaded as private files."))

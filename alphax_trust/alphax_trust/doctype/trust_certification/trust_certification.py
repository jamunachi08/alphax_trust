# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import getdate


class TrustCertification(Document):
	def validate(self):
		if self.status == "Withdrawn":
			return
		if not self.issued_on:
			self.status = "In Progress"
		elif self.expires_on and getdate(self.expires_on) < getdate():
			self.status = "Expired"
		else:
			self.status = "Active"

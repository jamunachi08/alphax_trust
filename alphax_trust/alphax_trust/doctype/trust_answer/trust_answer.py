# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_months, cint, nowdate


class TrustAnswer(Document):
	def validate(self):
		if self.status == "Approved" and self.has_value_changed("status"):
			if frappe.session.user == self.owner and frappe.session.user != "Administrator" and not self.is_new():
				frappe.throw(_("Library answers are approved by someone other than their author."))
			self.approved_by = frappe.session.user
			self.approved_on = nowdate()
			months = cint(frappe.db.get_single_value("Trust Center Settings", "answer_review_months")) or 12
			self.review_due = self.review_due or add_months(nowdate(), months)
		elif self.status == "Approved" and not self.is_new():
			before = self.get_doc_before_save()
			if before and before.status == "Approved" and (before.answer != self.answer or before.short_answer != self.short_answer
					or before.answer_ar != self.answer_ar):
				self.status = "Draft"
				self.approved_by = self.approved_on = None
				frappe.msgprint(_("Answer changed: it returns to Draft until re-approved."), alert=True)

# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, get_url, now_datetime


class TrustAccessRequest(Document):
	def validate(self):
		self.email = (self.email or "").strip().lower()

	@frappe.whitelist()
	def approve(self):
		frappe.has_permission(self.doctype, "write", doc=self, throw=True)
		if self.status not in ("Pending", "Expired", "Rejected"):
			frappe.throw(_("Only pending, rejected or expired requests can be approved."))
		self.downloads_used = 0 if self.status == "Expired" else self.downloads_used
		grant(self, frappe.session.user)

	@frappe.whitelist()
	def reject(self):
		frappe.has_permission(self.doctype, "write", doc=self, throw=True)
		self.status = "Rejected"
		self.access_token = None
		self.save()

	@frappe.whitelist()
	def revoke(self):
		frappe.has_permission(self.doctype, "write", doc=self, throw=True)
		self.status = "Expired"
		self.access_token = None
		self.save()


def grant(doc, approver):
	s = frappe.get_single("Trust Center Settings")
	doc.status = "Approved"
	doc.approved_by = approver
	doc.access_token = frappe.generate_hash(length=40)
	doc.expires_on = add_days(now_datetime(), cint(s.access_link_days) or 7)
	doc.max_downloads = doc.max_downloads or cint(s.max_downloads) or 10
	doc.flags.ignore_permissions = True
	doc.save()
	link = get_url(f"/trust-access?token={doc.access_token}")
	try:
		frappe.sendmail(recipients=[doc.email], subject=_("Your access to our security documents"),
			message=_("Hello {0},<br><br>Your request has been approved. Use this private link to download the documents. "
				"It expires on {1} and allows {2} downloads.<br><br><a href='{3}'>{3}</a><br><br>Please do not forward it.").format(
				frappe.utils.escape_html(doc.requester_name), doc.expires_on, doc.max_downloads, link), delayed=False)
	except Exception:
		frappe.log_error(title="Trust access email failed")
	return link

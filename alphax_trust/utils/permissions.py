import frappe

TRUST_ROLES = {"System Manager", "Trust Center Manager", "Trust Responder"}


def has_app_permission():
	if frappe.session.user == "Administrator":
		return True
	roles = set(frappe.get_roles())
	extra = set(frappe.get_hooks("alphax_trust_app_roles") or [])
	return bool(roles & (TRUST_ROLES | extra))

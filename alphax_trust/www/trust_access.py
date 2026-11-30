import frappe

no_cache = 1


def get_context(context):
	from alphax_trust.api.center import access_context

	context.token = frappe.form_dict.get("token") or ""
	context.access = access_context(context.token)
	context.title = "Secure documents"
	context.no_breadcrumbs = 1
	return context

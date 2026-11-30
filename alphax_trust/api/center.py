"""Public Trust Center API. Guest endpoints are rate limited and validated; only content marked public is returned."""

import re

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, get_datetime, getdate, now_datetime

FREE_DOMAINS = {"gmail.com", "googlemail.com", "hotmail.com", "outlook.com", "live.com", "yahoo.com", "icloud.com",
	"aol.com", "proton.me", "protonmail.com", "gmx.com", "mail.com", "yandex.com", "zoho.com", "msn.com", "me.com"}
EMAIL_RE = re.compile(r"^[^@\s]+@([A-Za-z0-9-]+\.)+[A-Za-z]{2,}$")
LOCATION_AR = {"Inside Kingdom": "داخل المملكة", "Outside Kingdom": "خارج المملكة", "Both": "داخل وخارج المملكة"}


def settings():
	return frappe.get_cached_doc("Trust Center Settings")


def collect(lang="en"):
	"""Merge content from apps that registered `alphax_trust_providers` (e.g. AlphaX GRC Suite).
	A failing provider is logged and skipped so the public page never breaks."""
	out = {"readiness": [], "practices": [], "policies": [], "subprocessors": []}
	for path in frappe.get_hooks("alphax_trust_providers") or []:
		try:
			data = frappe.get_attr(path)(lang) or {}
		except Exception:
			frappe.log_error(title=f"Trust Center provider failed: {path}")
			continue
		for k in out:
			out[k].extend(data.get(k) or [])
	return out


def public_context(lang="en"):
	s = settings()
	ar = lang == "ar"
	pick = lambda en, a: (a if ar and a else en) or ""  # noqa: E731
	ext = collect("ar" if ar else "en")
	out = {
		"lang": "ar" if ar else "en", "dir": "rtl" if ar else "ltr",
		"title": pick(s.page_title, s.page_title_ar) or "Security & Trust Center",
		"company": s.company_name or "", "logo": s.logo, "color": s.brand_color or "#0f4c81",
		"intro": pick(s.intro, s.intro_ar), "security_email": s.security_email, "nda_text": s.nda_text or "",
	}
	if cint(s.show_certifications):
		certs = frappe.get_all("Trust Certification", filters={"show_on_trust_center": 1, "status": ("in", ("Active", "In Progress"))},
			fields=["name", "certification_name", "certification_name_ar", "standard", "issuer", "status", "expires_on", "scope"],
			order_by="status asc, certification_name asc", ignore_permissions=True)
		out["certifications"] = [dict(c, label=pick(c.certification_name, c.certification_name_ar)) for c in certs]
	if cint(s.show_practices):
		own = [{"area": pick(p.area, p.area_ar), "summary": pick(p.summary, p.summary_ar), "status": p.status} for p in s.practices]
		out["practices"] = own + ext["practices"]
	if cint(s.show_readiness):
		out["readiness"] = ext["readiness"]
	if cint(s.show_policies):
		out["policies"] = ext["policies"]
	if cint(s.show_subprocessors):
		own = frappe.get_all("Trust Subprocessor", filters={"published": 1},
			fields=["provider_name", "purpose", "purpose_ar", "country", "location"], order_by="provider_name asc", ignore_permissions=True)
		rows = [{"provider_name": r.provider_name, "purpose": pick(r.purpose, r.purpose_ar), "country": r.country,
			"location": r.location} for r in own]
		seen = {r["provider_name"].lower() for r in rows}
		rows += [r for r in ext["subprocessors"] if (r.get("provider_name") or "").lower() not in seen]
		for r in rows:
			r["location_label"] = (LOCATION_AR.get(r.get("location")) if ar else r.get("location")) or ""
		out["subprocessors"] = sorted(rows, key=lambda r: (r.get("provider_name") or "").lower())
	if cint(s.show_documents):
		docs = frappe.get_all("Trust Document", filters={"published": 1}, fields=["name", "title", "title_ar", "category",
			"access_level", "description", "description_ar", "valid_until"], order_by="category asc, title asc", ignore_permissions=True)
		out["documents"] = [dict(d, label=pick(d.title, d.title_ar), text=pick(d.description, d.description_ar))
			for d in docs if not d.valid_until or getdate(d.valid_until) >= getdate()]
	return out


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=5, seconds=3600)
def request_access(requester_name, email, company, reason=None, job_title=None, nda_accepted=0):
	s = settings()
	if not cint(s.enabled):
		frappe.throw(_("The Trust Center is not available."), frappe.PermissionError)
	email = (email or "").strip().lower()
	if not EMAIL_RE.match(email):
		frappe.throw(_("Enter a valid business email address."))
	domain = email.split("@", 1)[1]
	if cint(s.block_free_email) and domain in FREE_DOMAINS:
		frappe.throw(_("Please use your company email address."))
	if not cint(nda_accepted):
		frappe.throw(_("You must accept the NDA terms to request access."))
	for v in (requester_name, company):
		if not (v or "").strip() or len(v) > 140:
			frappe.throw(_("Name and company are required."))
	if frappe.db.exists("Trust Access Request", {"email": email, "status": "Pending"}):
		return {"status": "pending", "message": _("We already have a pending request from this address.")}
	doc = frappe.get_doc({
		"doctype": "Trust Access Request", "requester_name": requester_name.strip()[:140], "email": email,
		"company": company.strip()[:140], "job_title": (job_title or "")[:140], "reason": (reason or "")[:2000],
		"nda_accepted": 1, "nda_accepted_on": now_datetime(), "request_ip": getattr(frappe.local, "request_ip", None), "status": "Pending",
	}).insert(ignore_permissions=True)
	auto = {d.strip().lower().lstrip("@") for d in (s.auto_approve_domains or "").splitlines() if d.strip()}
	if domain in auto:
		from alphax_trust.alphax_trust.doctype.trust_access_request.trust_access_request import grant

		grant(doc, "Administrator")
		return {"status": "approved", "message": _("Approved. A private download link has been emailed to you.")}
	_notify_team(doc, s.notify_role or "Trust Center Manager")
	return {"status": "pending", "message": _("Thank you. We will review your request and email you a private link.")}


def _notify_team(doc, role):
	recipients = frappe.db.sql_list("""select distinct u.name from `tabUser` u join `tabHas Role` r on r.parent=u.name
		where r.role=%s and u.enabled=1 and u.name not in ('Administrator','Guest')""", role)
	if recipients:
		try:
			frappe.sendmail(recipients=recipients, subject=_("Trust Center access request from {0}").format(doc.company),
				message=_("{0} ({1}) from {2} requested access. <a href='{3}'>Review</a>").format(
					frappe.utils.escape_html(doc.requester_name), doc.email, frappe.utils.escape_html(doc.company),
					frappe.utils.get_url_to_form(doc.doctype, doc.name)))
		except Exception:
			frappe.log_error(title="Trust request notification failed")


def _valid_request(token):
	if not token or len(token) < 20:
		return None
	name = frappe.db.get_value("Trust Access Request", {"access_token": token, "status": "Approved"})
	if not name:
		return None
	doc = frappe.get_doc("Trust Access Request", name)
	if doc.expires_on and get_datetime(doc.expires_on) < now_datetime():
		doc.db_set({"status": "Expired", "access_token": None})
		return None
	return doc


def granted_documents(req):
	granted = [d.document for d in req.documents]
	filters = {"published": 1, "access_level": "NDA"}
	if granted:
		filters["name"] = ("in", granted)
	docs = frappe.get_all("Trust Document", filters=filters, fields=["name", "title", "title_ar", "category", "valid_until"],
		ignore_permissions=True)
	return [d for d in docs if not d.valid_until or getdate(d.valid_until) >= getdate()]


def access_context(token):
	req = _valid_request(token)
	if not req:
		return None
	return {"requester": req.requester_name, "company": req.company, "expires_on": req.expires_on,
		"remaining": max(0, cint(req.max_downloads) - cint(req.downloads_used)), "documents": granted_documents(req)}


def _send_file(file_url, filename):
	fname = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not fname:
		frappe.throw(_("File not found."), frappe.DoesNotExistError)
	frappe.local.response.filename = filename
	frappe.local.response.filecontent = frappe.get_doc("File", fname).get_content()
	frappe.local.response.type = "download"


def _bump(document):
	frappe.db.set_value("Trust Document", document, "download_count",
		cint(frappe.db.get_value("Trust Document", document, "download_count")) + 1, update_modified=False)


def _filename(title, file_url):
	ext = file_url.rsplit(".", 1)[-1] if "." in file_url.rsplit("/", 1)[-1] else "pdf"
	return f"{re.sub(r'[^A-Za-z0-9_-]+', '_', title)[:60]}.{ext}"


@frappe.whitelist(allow_guest=True)
@rate_limit(limit=60, seconds=3600)
def download(token, document):
	req = _valid_request(token)
	if not req:
		frappe.throw(_("This link is invalid or has expired."), frappe.PermissionError)
	if cint(req.downloads_used) >= cint(req.max_downloads):
		frappe.throw(_("The download limit for this link has been reached."), frappe.PermissionError)
	if document not in {d.name for d in granted_documents(req)}:
		frappe.throw(_("This document is not part of your access."), frappe.PermissionError)
	file_url, title = frappe.db.get_value("Trust Document", document, ["file", "title"])
	req.append("downloads", {"document": document, "downloaded_on": now_datetime(), "ip_address": getattr(frappe.local, "request_ip", None)})
	req.downloads_used = cint(req.downloads_used) + 1
	req.flags.ignore_permissions = True
	req.save()
	_bump(document)
	frappe.db.commit()
	_send_file(file_url, _filename(title, file_url))


@frappe.whitelist(allow_guest=True)
@rate_limit(limit=120, seconds=3600)
def public_download(document):
	d = frappe.db.get_value("Trust Document", document, ["file", "title", "access_level", "published"], as_dict=True)
	if not d or not d.published or d.access_level != "Public" or not cint(settings().enabled):
		frappe.throw(_("Not available."), frappe.PermissionError)
	_bump(document)
	_send_file(d.file, _filename(d.title, d.file))

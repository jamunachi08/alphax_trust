"""Idempotent setup for AlphaX Trust: runs after install and after every migrate."""

import frappe

from alphax_trust.setup import seed as S

ROLES = [
	("Trust Center Manager", "Runs the Trust Center: content, NDA access, answer library and questionnaires"),
	("Trust Responder", "Answers customer questionnaires and maintains library answers"),
]
LEGACY_ANSWER_TABLE = "GRC Answer"  # answers held by an older GRC app are carried over, not re-seeded


def after_install():
	_setup()


def after_migrate():
	_setup()


def _setup():
	_roles()
	_settings()
	_answers()
	frappe.db.commit()


def _roles():
	for name, desc in ROLES:
		if not frappe.db.exists("Role", name):
			frappe.get_doc({"doctype": "Role", "role_name": name, "desk_access": 1, "description": desc}).insert(ignore_permissions=True)


def _settings():
	s = frappe.get_single("Trust Center Settings")
	if s.practices or s.intro or frappe.db.exists("Singles", {"doctype": "Trust Center Settings", "field": "intro"}):
		return  # configured already (seeded once, or edited by the customer)
	s.page_title = "Security & Trust Center"
	s.page_title_ar = "مركز الأمان والثقة"
	s.intro = "<p>How we protect your data: our certifications, security practices, sub-processors and documents.</p>"
	s.intro_ar = "<p>كيف نحمي بياناتكم: الشهادات وممارسات الأمن والمعالجون الفرعيون والوثائق.</p>"
	s.nda_text = ("<p>Documents shared through this page are confidential. You agree to use them only to evaluate our services, "
		"not to share them outside your organisation, and to delete them on request.</p>")
	for area, area_ar, summary, summary_ar in S.PRACTICES:
		s.append("practices", {"area": area, "area_ar": area_ar, "summary": summary, "summary_ar": summary_ar, "status": "In Place"})
	s.flags.ignore_permissions = True
	s.flags.ignore_mandatory = True
	s.save()


def _legacy_answers():
	return frappe.db.table_exists(LEGACY_ANSWER_TABLE) and frappe.db.sql(f"select count(*) from `tab{LEGACY_ANSWER_TABLE}`")[0][0]


def _answers():
	if frappe.db.count("Trust Answer") or _legacy_answers():
		return
	for cat, q, q_ar, kw, short, ans in S.ANSWERS:
		frappe.get_doc({"doctype": "Trust Answer", "category": cat, "question": q, "question_ar": q_ar, "keywords": kw,
			"short_answer": short, "answer": ans, "status": "Draft"}).insert(ignore_permissions=True)

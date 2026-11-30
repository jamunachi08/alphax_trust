"""Answer library search, shared by questionnaires, the desk and other apps' assistants."""

import frappe
from frappe.utils import cint

from alphax_trust.utils.textmatch import Index

FIELDS = ["name", "question", "question_ar", "keywords", "short_answer", "answer", "answer_ar", "category"]


def approved(ignore_permissions=False):
	getter = frappe.get_all if ignore_permissions else frappe.get_list
	return getter("Trust Answer", filters={"status": "Approved"}, fields=FIELDS, limit_page_length=0)


def index(lib):
	return Index([(a.name, " ".join(filter(None, [a.question, a.question_ar, a.keywords]))) for a in lib])


@frappe.whitelist()
def search(question, top=3):
	"""Best approved answers for a customer question, with a 0-100 confidence."""
	lib = approved()
	by = {a.name: a for a in lib}
	return [{"answer": k, "confidence": s, "question": by[k].question, "category": by[k].category,
		"short_answer": by[k].short_answer, "text": by[k].answer, "text_ar": by[k].answer_ar}
		for k, s in index(lib).search(question, top=min(cint(top) or 3, 20))]

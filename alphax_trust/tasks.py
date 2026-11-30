"""Daily housekeeping: expire access links, flag answers due for review, remind questionnaire owners."""

import frappe
from frappe import _
from frappe.utils import add_days, get_url_to_form, getdate, now_datetime, nowdate


def daily():
	expire_links()
	answers_due_for_review()
	questionnaire_reminders()


def expire_links():
	for name in frappe.get_all("Trust Access Request", filters={"status": "Approved", "expires_on": ("<", now_datetime())}, pluck="name"):
		frappe.db.set_value("Trust Access Request", name, {"status": "Expired", "access_token": None})


def _managers():
	return frappe.db.sql_list("""select distinct u.name from `tabUser` u join `tabHas Role` r on r.parent=u.name
		where r.role='Trust Center Manager' and u.enabled=1 and u.name not in ('Administrator','Guest')""")


def answers_due_for_review():
	due = frappe.get_all("Trust Answer", filters={"status": "Approved", "review_due": ("<=", nowdate())},
		fields=["name", "question", "answer_owner", "review_due"], limit=200)
	if not due:
		return []
	by_owner = {}
	for a in due:
		for r in [a.answer_owner] if a.answer_owner else _managers():
			by_owner.setdefault(r, []).append(a)
	for user, rows in by_owner.items():
		try:
			frappe.sendmail(recipients=[user], subject=_("{0} library answers are due for review").format(len(rows)),
				message="<br>".join(f"<a href='{get_url_to_form('Trust Answer', a.name)}'>{a.name}</a> · "
					f"{frappe.utils.escape_html(a.question[:120])}" for a in rows))
		except Exception:
			frappe.log_error(title="Answer review reminder failed")
	return due


def questionnaire_reminders():
	soon = frappe.get_all("Trust Questionnaire", filters={"status": ("in", ("Received", "In Progress", "In Review")),
		"due_date": ("between", (nowdate(), add_days(nowdate(), 3)))}, fields=["name", "title", "customer_name", "due_date", "owner_user", "owner", "progress"])
	for q in soon:
		try:
			frappe.sendmail(recipients=[q.owner_user or q.owner], subject=_("Questionnaire for {0} is due {1}").format(q.customer_name, getdate(q.due_date)),
				message=_("{0} is {1}% approved. <a href='{2}'>Open</a>").format(frappe.utils.escape_html(q.title), q.progress or 0,
					get_url_to_form("Trust Questionnaire", q.name)))
		except Exception:
			frappe.log_error(title="Questionnaire reminder failed")
	return soon

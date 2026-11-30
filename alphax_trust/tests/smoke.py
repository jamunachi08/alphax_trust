"""End-to-end checks for AlphaX Trust. Run on a scratch site; everything is rolled back unless keep=1:

	bench --site <site> execute alphax_trust.tests.smoke.run
	bench --site <site> execute alphax_trust.tests.smoke.run_permissions

Works on a plain Frappe site (no ERPNext) and alongside other apps.
"""

import io
import json

import frappe
from frappe.utils import add_days, nowdate

RESULTS = []


def ok(label, cond, detail=""):
	RESULTS.append((label, bool(cond), detail))
	print(("PASS " if cond else "FAIL ") + label + (f"  [{detail}]" if detail else ""))


def _no_commit():
	real = frappe.db.commit
	frappe.db.commit = lambda *a, **k: None
	return real


def _harness(fn, keep=0):
	RESULTS.clear()
	frappe.set_user("Administrator")
	frappe.flags.mute_emails = True
	real_commit = _no_commit() if not int(keep) else None
	try:
		fn()
	except Exception as e:
		import traceback

		ok(f"suite aborted by unexpected {type(e).__name__}: {e}", False, "".join(traceback.format_exc().splitlines(True)[-30:]))
	finally:
		frappe.set_user("Administrator")
		if real_commit:
			frappe.db.commit = real_commit
		passed = sum(1 for r in RESULTS if r[1])
		print(f"\n{passed}/{len(RESULTS)} checks passed")
		if not int(keep):
			frappe.db.rollback()
			print("rolled back")
		else:
			frappe.db.commit()
	if passed != len(RESULTS):
		raise SystemExit(1)


def run(keep=0):
	_harness(_run, keep)


def run_permissions():
	_harness(_perm)


def _user(email, roles):
	if not frappe.db.exists("User", email):
		u = frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0,
			"roles": [{"role": r} for r in roles]})
		u.flags.ignore_password_policy = True
		u.insert(ignore_permissions=True)
	return email


def _pdf(tag):
	from pypdf import PdfWriter

	w = PdfWriter()
	w.add_blank_page(width=200, height=200)
	w.add_metadata({"/Title": tag})
	b = io.BytesIO()
	w.write(b)
	return b.getvalue()


def _approve_library(approver):
	frappe.set_user(approver)
	for n in frappe.get_all("Trust Answer", filters={"status": "Draft"}, pluck="name"):
		a = frappe.get_doc("Trust Answer", n)
		a.status = "Approved"
		a.save(ignore_permissions=True)
	frappe.set_user("Administrator")


def _run():
	from openpyxl import Workbook, load_workbook

	manager = _user("trust.manager@trust.test", ["Trust Center Manager"])
	responder = _user("responder@trust.test", ["Trust Responder"])

	# ── setup
	ok("roles created", all(frappe.db.exists("Role", r) for r in ("Trust Center Manager", "Trust Responder")))
	s = frappe.get_single("Trust Center Settings")
	ok("settings seeded with practices and NDA text", s.nda_text and s.page_title_ar
		and (len(s.practices) >= 6 or frappe.get_hooks("alphax_trust_providers")))
	if not frappe.db.count("Trust Answer"):
		from alphax_trust.setup import install

		install._answers()
	ok("starter answers present", frappe.db.count("Trust Answer") >= 19)
	_approve_library(manager)
	ok("library approved by a second person", frappe.db.count("Trust Answer", {"status": "Approved"}) >= 19)

	# ── answer governance
	a = frappe.get_doc({"doctype": "Trust Answer", "question": "Do you run a bug bounty programme?", "answer": "No, but we run a responsible disclosure process.",
		"short_answer": "No", "category": "Application Security"}).insert()
	frappe.set_user(responder)
	a = frappe.get_doc("Trust Answer", a.name)
	a.owner = responder  # simulate author approving own answer
	a.status = "Approved"
	try:
		a.save(ignore_permissions=True)
		ok("author cannot approve own answer", False)
	except frappe.ValidationError:
		ok("author cannot approve own answer", True)
	frappe.set_user(manager)
	a.reload()
	a.status = "Approved"
	a.save(ignore_permissions=True)
	ok("approval sets reviewer and review date", a.approved_by == manager and a.review_due)
	a.answer = "Yes, through a private programme."
	a.save(ignore_permissions=True)
	ok("editing an approved answer returns it to Draft", a.status == "Draft" and not a.approved_by)
	frappe.set_user("Administrator")

	# ── questionnaire round trip (customer's own XLSX)
	wb = Workbook()
	ws = wb.active
	ws.append(["No", "Domain", "Question", "Vendor Response", "Comments"])
	for r in [["", "Access Control", "", "", ""],
			["1", "IAM", "Is MFA / two-factor authentication required for administrators and VPN users?", "", ""],
			["2", "IAM", "How frequently do you review user access rights and remove leavers?", "", ""],
			["", "Data Security", "", "", ""],
			["3", "Crypto", "Describe how data is encrypted at rest and in transit (TLS version, algorithms).", "", ""],
			["4", "Hosting", "In which country/region is our data hosted? Is it inside Saudi Arabia?", "", ""],
			["5", "Testing", "When did you last conduct an independent penetration test?", "", ""],
			["6", "BCM", "Do you test your disaster recovery plan and backups?", "", ""],
			["7", "Other", "Do you have a staff canteen and parking for visitors?", "", ""],
			["8", "Privacy", "هل تلتزمون بنظام حماية البيانات الشخصية؟", "", ""]]:
		ws.append(r)
	buf = io.BytesIO()
	wb.save(buf)
	src = frappe.get_doc({"doctype": "File", "file_name": "customer_q.xlsx", "is_private": 1, "content": buf.getvalue()}).insert()
	frappe.set_user(responder)
	cq = frappe.get_doc({"doctype": "Trust Questionnaire", "title": "Bank due diligence", "customer_name": "Gulf Bank (test)",
		"source_file": src.file_url, "answer_column": "D", "due_date": add_days(nowdate(), 2), "owner_user": responder}).insert()
	n = cq.import_questions()
	ok("questions imported, section rows skipped", n == 8 and cq.questions[0].section == "Access Control" and cq.question_column == "C", n)
	res = cq.auto_answer()
	cq.reload()
	canteen = next(q for q in cq.questions if "canteen" in q.question)
	arq = next(q for q in cq.questions if "حماية" in q.question)
	ok("library matched most questions", res["matched"] >= 6, res)
	ok("unrelated question left unanswered", canteen.status == "Unanswered")
	ok("Arabic question matched to the PDPL answer", arq.status == "Suggested" and "PDPL" in (arq.answer or ""), arq.confidence)
	from alphax_trust.utils import llm

	real = llm.chat, llm.enabled
	llm.enabled = lambda: True
	llm.chat = lambda msgs, **k: json.dumps({"short_answer": "Unknown", "answer": "Library has nothing on facilities", "used": []})
	try:
		drafted = cq.ai_draft()
	finally:
		llm.chat, llm.enabled = real
	cq.reload()
	canteen = next(q for q in cq.questions if "canteen" in q.question)
	ok("AI refuses to invent an answer the library lacks", drafted == 0 and canteen.status == "Unanswered" and "AI:" in (canteen.reviewer_note or ""))
	approved = cq.approve_suggestions(min_confidence=20)
	cq.reload()
	try:
		cq.status = "Submitted"
		cq.save()
		ok("cannot submit with unapproved questions", False)
	except frappe.ValidationError:
		ok("cannot submit with unapproved questions", True)
	cq.reload()
	url = cq.export_answers()
	from frappe.utils.file_manager import get_file

	out = load_workbook(io.BytesIO(get_file(url)[1])).active
	mfa_row = next(q.row_no for q in cq.questions if "MFA" in q.question)
	ok("answers written into the customer's own file", (out.cell(row=mfa_row, column=4).value or "") == "Yes"
		and "authentication" in (out.cell(row=mfa_row, column=5).value or "").lower(), approved)
	frappe.set_user("Administrator")
	used = frappe.db.get_value("Trust Answer", cq.questions[0].matched_answer, "usage_count")
	ok("library usage counted", (used or 0) >= 1, used)
	row = next(q for q in cq.questions if q.status == "Approved")
	frappe.set_user(responder)
	new = cq.save_to_library(row.name)
	frappe.set_user("Administrator")
	ok("reviewed answer saved back to the library as Draft", frappe.db.get_value("Trust Answer", new, ["status", "source_name"]) == ("Draft", cq.name))
	from alphax_trust.api import library

	hits = library.search("Is our data hosted in Saudi Arabia?")
	ok("library search API", hits and "Kingdom" in hits[0]["text"], hits[0]["confidence"] if hits else None)

	# CSV questionnaire exports to a new workbook
	csvf = frappe.get_doc({"doctype": "File", "file_name": "q.csv", "is_private": 1,
		"content": "Question,Answer\nDo you encrypt data at rest?,\nDo you have a SOC?,\n"}).insert()
	cq2 = frappe.get_doc({"doctype": "Trust Questionnaire", "title": "CSV test", "customer_name": "CSV Co", "source_file": csvf.file_url}).insert()
	cq2.import_questions()
	cq2.auto_answer()
	cq2.approve_suggestions(min_confidence=1)
	url2 = cq2.export_answers()
	ws2 = load_workbook(io.BytesIO(get_file(url2)[1])).active
	ok("CSV questionnaire exported as a new workbook", ws2.cell(row=1, column=5).value == "Answer" and cq2.total_questions == 2)

	# ── Trust Center content
	s = frappe.get_single("Trust Center Settings")
	s.enabled = 1
	s.company_name = "Example Co"
	s.auto_approve_domains = "@TrustedBank.sa\n"
	s.save()
	ok("auto-approve domains normalised", s.auto_approve_domains == "trustedbank.sa")
	frappe.get_doc({"doctype": "Trust Certification", "certification_name": "ISO/IEC 27001:2022", "standard": "ISO/IEC 27001:2022",
		"issuer": "Test CB", "issued_on": add_days(nowdate(), -100), "expires_on": add_days(nowdate(), 900)}).insert()
	old = frappe.get_doc({"doctype": "Trust Certification", "certification_name": "Old cert", "issued_on": add_days(nowdate(), -800),
		"expires_on": add_days(nowdate(), -5)}).insert()
	ok("certification status follows dates", old.status == "Expired")
	pub = frappe.get_doc({"doctype": "File", "file_name": "whitepaper.pdf", "is_private": 0, "content": _pdf("public")}).insert()
	priv = frappe.get_doc({"doctype": "File", "file_name": "pentest.pdf", "is_private": 1, "content": _pdf("secret")}).insert()
	frappe.get_doc({"doctype": "Trust Document", "title": "Security whitepaper", "title_ar": "الورقة الأمنية", "category": "Security Whitepaper",
		"file": pub.file_url, "access_level": "Public", "published": 1}).insert()
	d_nda = frappe.get_doc({"doctype": "Trust Document", "title": "Pentest summary 2026", "category": "Penetration Test Summary",
		"file": priv.file_url, "access_level": "NDA", "published": 1}).insert()
	try:
		frappe.get_doc({"doctype": "Trust Document", "title": "bad", "file": pub.file_url, "access_level": "NDA"}).insert()
		ok("NDA documents must be private files", False)
	except frappe.ValidationError:
		ok("NDA documents must be private files", True)
	frappe.get_doc({"doctype": "Trust Subprocessor", "provider_name": "Riyadh Cloud Hosting", "purpose": "Hosting", "purpose_ar": "الاستضافة",
		"country": "Saudi Arabia", "location": "Inside Kingdom"}).insert()
	frappe.get_doc({"doctype": "Trust Subprocessor", "provider_name": "Hidden Vendor", "purpose": "Internal", "published": 0}).insert()
	from alphax_trust.api import center

	en = center.public_context("en")
	ar = center.public_context("ar")
	names = [r["provider_name"] for r in en["subprocessors"]]
	ok("public context: certifications, practices, documents, sub-processors",
		any(c["certification_name"] == "ISO/IEC 27001:2022" for c in en["certifications"])
		and not any(c["certification_name"] == "Old cert" for c in en["certifications"])
		and len(en["practices"]) >= 6 and {"Security whitepaper", "Pentest summary 2026"} <= {d["title"] for d in en["documents"]}
		and "Riyadh Cloud Hosting" in names and "Hidden Vendor" not in names)
	rch = next(r for r in ar["subprocessors"] if r["provider_name"] == "Riyadh Cloud Hosting")
	ok("Arabic context is RTL and translated", ar["dir"] == "rtl" and rch["purpose"] == "الاستضافة"
		and rch["location_label"] == "داخل المملكة" and any(d["label"] == "الورقة الأمنية" for d in ar["documents"]))

	# provider hook: another app adds live content; a broken provider does not break the page
	real_hooks = frappe.get_hooks

	def fake_hooks(hook=None, *a, **k):
		if hook == "alphax_trust_providers":
			return ["alphax_trust.tests.smoke._provider", "alphax_trust.tests.smoke._broken_provider"]
		return real_hooks(hook, *a, **k)

	frappe.get_hooks = fake_hooks
	try:
		ext = center.public_context("en")
	finally:
		frappe.get_hooks = real_hooks
	subs = [r["provider_name"] for r in ext["subprocessors"]]
	ok("provider content merged (readiness, practices, policies, sub-processors)", ext["readiness"] == [{"title": "ISO 27001", "score": 81}]
		and any(p.get("total") == 12 for p in ext["practices"]) and ext["policies"]
		and "Gulf CRM" in subs and subs.count("Riyadh Cloud Hosting") == 1 and "riyadh cloud hosting" not in subs)
	ok("failing provider logged, page still rendered", frappe.db.exists("Error Log", {"method": ("like", "%_broken_provider%")}))
	s.show_subprocessors = 0
	s.save()
	ok("sections can be hidden", "subprocessors" not in center.public_context("en"))

	# ── NDA access flow
	frappe.set_user("Guest")
	errs = 0
	for bad in ({"email": "x@gmail.com", "nda_accepted": 1}, {"email": "a@corp.sa", "nda_accepted": 0}, {"email": "not-an-email", "nda_accepted": 1}):
		try:
			center.request_access("Test", company="Corp", **bad)
		except frappe.ValidationError:
			errs += 1
	ok("guest requests validated (free email, NDA, format)", errs == 3)
	r1 = center.request_access("Sara", "sara@corp.sa", "Corp", nda_accepted=1)
	r1b = center.request_access("Sara", "sara@corp.sa", "Corp", nda_accepted=1)
	r2 = center.request_access("Omar", "omar@trustedbank.sa", "Trusted Bank", nda_accepted=1)
	frappe.set_user("Administrator")
	ok("unknown domain waits; duplicate pending ignored; trusted domain auto-approved",
		r1["status"] == "pending" and r1b["status"] == "pending" and frappe.db.count("Trust Access Request", {"email": "sara@corp.sa"}) == 1
		and r2["status"] == "approved")
	req = frappe.get_doc("Trust Access Request", {"email": "omar@trustedbank.sa"})
	token = req.access_token
	frappe.set_user("Guest")
	frappe.local.response = frappe._dict()
	center.download(token, d_nda.name)
	got = frappe.local.response.get("filecontent")
	try:
		center.download("x" * 40, d_nda.name)
		ok("invalid token rejected", False)
	except frappe.PermissionError:
		ok("invalid token rejected", True)
	try:
		center.public_download(d_nda.name)
		ok("NDA document not downloadable publicly", False)
	except frappe.PermissionError:
		ok("NDA document not downloadable publicly", True)
	frappe.set_user("Administrator")
	req.reload()
	ok("NDA download served and logged", got == priv.get_content() and req.downloads_used == 1 and req.downloads[0].document == d_nda.name
		and frappe.db.get_value("Trust Document", d_nda.name, "download_count") == 1)
	req.db_set("downloads_used", req.max_downloads)
	frappe.set_user("Guest")
	try:
		center.download(token, d_nda.name)
		ok("download limit enforced", False)
	except frappe.PermissionError:
		ok("download limit enforced", True)
	frappe.set_user("Administrator")
	pending = frappe.get_doc("Trust Access Request", {"email": "sara@corp.sa"})
	frappe.set_user(manager)
	pending.approve()
	frappe.set_user("Administrator")
	pending.reload()
	ok("manager approval issues a link", pending.status == "Approved" and len(pending.access_token or "") == 40)
	frappe.set_user(manager)
	pending.revoke()
	frappe.set_user("Guest")
	ok("revoked link stops working", center.access_context(token="") is None and center.access_context(pending.access_token or "") is None)
	frappe.set_user("Administrator")
	req.db_set("expires_on", add_days(nowdate(), -1))
	from alphax_trust import tasks

	tasks.expire_links()
	ok("daily task expires old links", frappe.db.get_value("Trust Access Request", req.name, "status") == "Expired")

	# ── reminders
	frappe.db.set_value("Trust Answer", a.name, {"status": "Approved", "review_due": add_days(nowdate(), -1)})
	due = tasks.answers_due_for_review()
	ok("answers past review date reported", any(x.name == a.name for x in due))
	ok("questionnaire due-date reminders", any(q.name == cq.name for q in tasks.questionnaire_reminders()))


def _provider(lang):
	return {"readiness": [{"title": "ISO 27001", "score": 81}], "practices": [{"area": "Access Control", "live": 9, "total": 12}],
		"policies": [{"title": "Information Security Policy", "summary": "Our overall approach", "version": "2"}],
		"subprocessors": [{"provider_name": "Gulf CRM", "purpose": "CRM", "country": "UAE", "location": "Outside Kingdom"},
			{"provider_name": "riyadh cloud hosting", "purpose": "dup"}]}


def _broken_provider(lang):
	raise RuntimeError("provider down")


def _perm():
	responder = _user("responder2@trust.test", ["Trust Responder"])
	plain = _user("plain@trust.test", [])
	frappe.set_user(responder)
	ok("responder can create questionnaires", frappe.has_permission("Trust Questionnaire", "create"))
	ok("responder can create library answers", frappe.has_permission("Trust Answer", "create"))
	ok("responder cannot change Trust Center settings", not frappe.has_permission("Trust Center Settings", "write"))
	ok("responder cannot approve NDA access", not frappe.has_permission("Trust Access Request", "write"))
	ok("responder cannot publish documents", not frappe.has_permission("Trust Document", "write"))
	from alphax_trust.utils.permissions import has_app_permission

	ok("app tile shown to responder", has_app_permission())
	frappe.set_user(plain)
	for dt in ("Trust Answer", "Trust Questionnaire", "Trust Access Request", "Trust Document"):
		try:
			frappe.get_list(dt, limit=1)
			ok(f"user without a Trust role cannot read {dt}", False)
		except frappe.PermissionError:
			ok(f"user without a Trust role cannot read {dt}", True)
	ok("app tile hidden for users without a Trust role", not has_app_permission())
	frappe.set_user("Guest")
	from alphax_trust.api import library

	try:
		library.search("mfa")
		ok("guest cannot search the library", False)
	except frappe.PermissionError:
		ok("guest cannot search the library", True)
	ok("guest cannot read settings", not frappe.has_permission("Trust Center Settings", "read"))

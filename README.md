# AlphaX Trust

Trust Center, NDA document access and security questionnaire automation for **Frappe v15 and v16**. Runs on its own (no ERPNext needed) or next to AlphaX GRC Suite, which adds live readiness, control areas and policies to the Trust Center.

**Publisher:** Neotec Integrated Solutions · **Version:** 1.0.0 · **Licence:** Commercial

---

## What's in the box

| Area | What it does |
|---|---|
| **Trust Center** | Public bilingual page at `/trust` and `/trust?lang=ar` (right-to-left): your logo and colour, introduction, certifications with validity, security practices, sub-processors with in-Kingdom / outside-Kingdom location, and documents. Each section can be switched off. |
| **NDA document access** | Public documents download directly. NDA documents need a request: business email only (free-mail domains rejected), NDA acceptance, rate limiting. Trusted domains are approved automatically; others wait for a Trust Center Manager. Each approved link is private, expires (7 days by default), caps downloads (10 by default), logs every download with IP and time, and can be revoked. |
| **Answer library** | Approved, owned, review-dated answers in English and Arabic, with alternative phrasings and supporting references. Answers are approved by someone other than the author; editing an approved answer sends it back to Draft. 19 starter answers are included as drafts. |
| **Customer questionnaires** | Upload the customer's own XLSX or CSV. Questions, section headings and the question column are detected. Each question is matched against the library in English or Arabic with a confidence score. Optional AI drafting uses only approved answers and leaves a question blank rather than invent an answer. Approve in bulk above a confidence level, then download the customer's file with your answers written into it. |
| **Housekeeping** | Daily: expired links closed, answers past their review date sent to their owners, reminders for questionnaires due within 3 days. |

## Install

```bash
bench get-app https://github.com/<your-org>/alphax_trust
bench --site <site> install-app alphax_trust
```

On Frappe Cloud: add the repo to your bench group, deploy, then install on the site. Then open **/app/alphax-trust**, fill in **Trust Center Settings**, add certifications, documents and sub-processors, approve the starter answers you want to use, and tick **Publish Trust Center at /trust**.

## Roles

| Role | Access |
|---|---|
| Trust Center Manager | Everything: settings, content, NDA approvals, library and questionnaires |
| Trust Responder | Questionnaires and library answers (create and edit); reads certifications, documents and sub-processors |

Approving library answers needs a second person, so give at least two people a Trust role.

## AI drafting (optional)

**Trust Center Settings → Answering → AI Drafting**: any OpenAI-compatible endpoint (an in-Kingdom or on-prem model keeps questionnaire content inside your network), model and API key. The model sees only the customer question and the closest approved library answers. AI drafts always need individual review; bulk approval applies only to library matches.

## Working with AlphaX GRC Suite

AlphaX GRC Suite 1.4 and later requires AlphaX Trust and adds to the Trust Center, through the `alphax_trust_providers` hook:

- framework readiness scores,
- control areas with the number of controls in operation,
- policies marked "Show on Trust Center",
- third parties marked as public sub-processors.

Any other app can do the same by listing a function in its `hooks.py`:

```python
alphax_trust_providers = ["my_app.trust.provide"]

def provide(lang):  # "en" or "ar"
    return {"readiness": [{"title": "ISO 27001", "score": 82}],
            "practices": [{"area": "Access Control", "live": 9, "total": 12}],
            "policies": [{"title": "Information Security Policy", "summary": "...", "version": "3"}],
            "subprocessors": [{"provider_name": "...", "purpose": "...", "country": "...", "location": "Inside Kingdom"}]}
```

A provider that raises an error is logged and skipped; the page still renders.

## API

```
GET  /api/method/alphax_trust.api.library.search?question=...&top=3     # approved answers with confidence (signed-in users)
POST /api/method/alphax_trust.api.center.request_access                  # guest, rate limited
GET  /api/method/alphax_trust.api.center.download?token=...&document=... # guest, token-scoped, logged
```

## Quality gates

```bash
python3 -I verify_tree.py                                                # structural guard, incl. no imports of other apps
bench --site <scratch-site> execute alphax_trust.tests.smoke.run          # end-to-end checks, rolled back
bench --site <scratch-site> execute alphax_trust.tests.smoke.run_permissions
```

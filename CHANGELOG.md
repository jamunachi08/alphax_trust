# Changelog

## 1.0.0 — 2026-11-30

First release as a standalone app. The Trust Center, NDA access, answer library and customer questionnaires that shipped inside AlphaX GRC Suite 1.3 now live here, so they can be sold and installed on their own.

- Runs on plain Frappe v15/v16; ERPNext is not required
- Trust Center: logo and brand colour, company name, security practices (6 starter practices, EN/AR), own sub-processor register with data location, Arabic document titles and descriptions, every section can be hidden
- NDA access: link revocation and re-approval, notification role setting, domain list normalised
- Answer library: answer owner, review cycle setting, "find similar answers" duplicate check, source record for answers saved from a questionnaire
- Questionnaires: link to any record (Customer, Lead, Opportunity...), default confidence in settings, CSV questionnaires exported as a new workbook, saved answers keep their Arabic text
- AI drafting configured in Trust Center Settings (HTTPS endpoint required)
- Daily tasks: expire links, answer review reminders, questionnaire due reminders
- `alphax_trust_providers` hook for other apps to add readiness, practices, policies and sub-processors
- Two roles: Trust Center Manager and Trust Responder

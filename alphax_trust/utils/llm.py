"""OpenAI-compatible chat completion configured in Trust Center Settings → Answering."""

import frappe
from frappe.utils import cint


def _settings():
	return frappe.get_cached_doc("Trust Center Settings")


def enabled():
	s = _settings()
	return bool(cint(s.ai_enabled) and s.ai_base_url and s.ai_model)


def chat(messages, json_mode=True, timeout=90):
	import requests

	s = _settings()
	key = s.get_password("ai_api_key", raise_exception=False)
	body = {"model": s.ai_model, "messages": messages, "temperature": 0}
	if json_mode:
		body["response_format"] = {"type": "json_object"}
	resp = requests.post((s.ai_base_url or "").rstrip("/") + "/chat/completions", timeout=timeout,
		headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"}, json=body)
	resp.raise_for_status()
	return resp.json()["choices"][0]["message"]["content"]

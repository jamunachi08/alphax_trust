app_name = "alphax_trust"
app_title = "AlphaX Trust"
app_publisher = "Neotec Integrated Solutions"
app_description = "Trust Center, NDA document access and security questionnaire automation"
app_email = "info@neotec.ai"
app_license = "Commercial"
required_apps = ["frappe"]

add_to_apps_screen = [
	{
		"name": app_name,
		"logo": "/assets/alphax_trust/images/alphax-trust.svg",
		"title": "AlphaX Trust",
		"route": "/app/alphax-trust",
		"has_permission": "alphax_trust.utils.permissions.has_app_permission",
	}
]

after_install = "alphax_trust.setup.install.after_install"
after_migrate = "alphax_trust.setup.install.after_migrate"

scheduler_events = {
	"daily": [
		"alphax_trust.tasks.daily",
	],
}

# Other apps (for example AlphaX GRC Suite) can add live content to the Trust Center
# by listing a function here: fn(lang) -> {"readiness": [...], "practices": [...],
# "policies": [...], "subprocessors": [...]}. See alphax_trust.api.center.collect.
alphax_trust_providers = []

global_search_doctypes = {
	"Default": [
		{"doctype": "Trust Answer", "index": 10},
		{"doctype": "Trust Questionnaire", "index": 11},
	]
}

export_python_type_annotations = False

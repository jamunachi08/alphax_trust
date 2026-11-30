frappe.ui.form.on("Trust Center Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Preview (English)"), () => window.open("/trust"));
		frm.add_custom_button(__("Preview (Arabic)"), () => window.open("/trust?lang=ar"));
		if (!frm.doc.enabled) frm.dashboard.set_headline(__("The Trust Center is not public yet. Tick “Publish Trust Center” when the content is ready."));
	},
});

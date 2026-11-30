frappe.ui.form.on("Trust Document", {
	access_level(frm) {
		if (frm.doc.access_level === "NDA") frappe.show_alert({ message: __("Upload NDA documents as private files."), indicator: "orange" });
	},
});

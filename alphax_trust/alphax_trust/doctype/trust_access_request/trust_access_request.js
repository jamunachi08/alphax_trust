frappe.ui.form.on("Trust Access Request", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (["Pending", "Rejected", "Expired"].includes(frm.doc.status)) {
			frm.add_custom_button(frm.doc.status === "Pending" ? __("Approve & Send Link") : __("Re-approve & Send New Link"),
				() => frm.call("approve").then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (frm.doc.status === "Pending") frm.add_custom_button(__("Reject"), () => frm.call("reject").then(() => frm.reload_doc()));
		if (frm.doc.status === "Approved") {
			frm.add_custom_button(__("Revoke Link"), () => frappe.confirm(__("The link stops working immediately. Continue?"),
				() => frm.call("revoke").then(() => frm.reload_doc())));
			frm.dashboard.add_indicator(__("Downloads {0} / {1} · expires {2}",
				[frm.doc.downloads_used || 0, frm.doc.max_downloads, frappe.datetime.str_to_user(frm.doc.expires_on)]), "green");
		}
	},
});

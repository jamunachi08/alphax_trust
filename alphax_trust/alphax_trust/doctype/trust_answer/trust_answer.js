frappe.ui.form.on("Trust Answer", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.status === "Draft") frm.add_custom_button(__("Approve"), () => { frm.set_value("status", "Approved"); frm.save(); }).addClass("btn-primary");
		if (frm.doc.status === "Approved") frm.add_custom_button(__("Retire"), () => { frm.set_value("status", "Retired"); frm.save(); });
		frm.add_custom_button(__("Find Similar Answers"), () => frappe.call("alphax_trust.api.library.search", { question: frm.doc.question, top: 6 })
			.then((r) => {
				const rows = (r.message || []).filter((x) => x.answer !== frm.doc.name);
				frappe.msgprint({ title: __("Similar approved answers"), indicator: rows.length ? "orange" : "green",
					message: rows.length ? rows.map((x) => `<p><a href="/app/trust-answer/${x.answer}">${x.answer}</a> · ${x.confidence}%<br>${frappe.utils.escape_html(x.question)}</p>`).join("")
						: __("No similar approved answers. This is not a duplicate.") });
			}));
	},
});

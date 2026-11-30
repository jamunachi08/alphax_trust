frappe.ui.form.on("Trust Questionnaire", {
	refresh(frm) {
		if (frm.is_new()) return;
		const act = (label, method, args, msg) => frm.add_custom_button(label, () => frm.call(method, args || {}).then((r) => {
			if (msg) frappe.show_alert(msg(r.message)); frm.reload_doc(); }), __("Answer"));
		if (frm.doc.source_file) act(__("1. Import Questions"), "import_questions", {}, (n) => __("{0} questions imported", [n]));
		if ((frm.doc.questions || []).length) {
			act(__("2. Match Answer Library"), "auto_answer", {}, (r) => __("{0} matched, {1} unanswered", [r.matched, r.unanswered]));
			act(__("3. AI Draft Unanswered"), "ai_draft", {}, (n) => __("{0} drafts created — review each one", [n]));
			frm.add_custom_button(__("4. Approve High-Confidence Matches"), () => frappe.prompt({ fieldname: "min_confidence", fieldtype: "Percent",
				label: __("Minimum confidence"), default: 70 }, (v) => frm.call("approve_suggestions", v).then((r) => {
					frappe.show_alert(__("{0} approved", [r.message])); frm.reload_doc(); })), __("Answer"));
			act(__("5. Export Answered File"), "export_answers", {}, () => __("Answered file attached"));
		}
		frm.dashboard.add_indicator(__("{0} of {1} approved", [frm.doc.approved_count || 0, frm.doc.total_questions || 0]),
			frm.doc.progress >= 100 ? "green" : "orange");
		if (frm.doc.answered_file) frm.add_custom_button(__("Download Answered File"), () => window.open(frm.doc.answered_file));
	},
});
frappe.ui.form.on("Trust Questionnaire Question", {
	form_render(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		const grid_form = frm.fields_dict.questions.grid.grid_rows_by_docname[cdn].grid_form;
		if (row.answer && !grid_form.__axq) {
			grid_form.__axq = true;
			$(`<button class="btn btn-xs btn-default" style="margin:8px 0">${__("Save to Answer Library")}</button>`)
				.appendTo(grid_form.wrapper.find(".grid-form-body").first())
				.on("click", () => frm.call("save_to_library", { row_name: cdn }).then((r) => frappe.show_alert(__("Draft {0} created", [r.message]))));
		}
	},
});

// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on("Solar", {
	liters(frm) {
		calculate_total(frm);
	},
	liter_price(frm) {
		calculate_total(frm);
	}
});

function calculate_total(frm) {
	let liters = frm.doc.liters || 0;
	let liter_price = frm.doc.liter_price || 0;
	let total = liters * liter_price;
	
	frm.set_value('total', total);
}

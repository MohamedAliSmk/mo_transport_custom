frappe.ui.form.on('MI Nolon Table', {
	qty: function(frm, cdt, cdn) {
		calculate_nolon_amount(frm, cdt, cdn);
	},
	
	nolon_price: function(frm, cdt, cdn) {
		calculate_nolon_amount(frm, cdt, cdn);
	},
	
	nolon_amount: function(frm, cdt, cdn) {
		// Recalculate total when individual row amount changes
		calculate_total_nolon_amount(frm);
	}
});
// Calculate total nolon amount when child table changes
function calculate_total_nolon_amount(frm) {
    let total = 0;
    if (frm.doc.mi_nolon_table) {
        frm.doc.mi_nolon_table.forEach(function(row) {
            if (row.nolon_amount) {
                total += flt(row.nolon_amount);
            }
        });
    }
    console.log('Calculating total nolon amount:', total);
    frm.set_value('nolon_amount', total);
}
function calculate_nolon_amount(frm, cdt, cdn) {
	let row = locals[cdt][cdn];
	
	console.log('calculate_nolon_amount called with:', row.qty, row.nolon_price);
	
	if (row.qty && row.nolon_price) {
		row.nolon_amount = flt(row.qty) * flt(row.nolon_price);
		console.log('Calculated row amount:', row.nolon_amount);
	} else {
		row.nolon_amount = 0.0;
	}
	
	frm.refresh_field('mi_nolon_table');
	// Recalculate total after individual row calculation
	calculate_total_nolon_amount(frm);
}

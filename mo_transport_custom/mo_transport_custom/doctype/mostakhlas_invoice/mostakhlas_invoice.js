// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on("Mostakhlas Invoice", {
	refresh(frm) {
		// wire buttons if present
		if (frm.doc.policy_number) {
			frm.add_custom_button(__('تجميع الفواتير'), () => frm.trigger('get_invoices'));
		}
		
		// Add custom print button
		frm.add_custom_button(__("طباعة"), ()=>frm.trigger('print'));
		
		// Calculate total nolon amount on form refresh
		calculate_total_nolon_amount(frm);
	},

	recieved_amount(frm) {
		// Trigger receivable update when recieved_amount changes
		if (frm.doc.recieved_amount && frm.doc.customer) {
			frm.call({
				doc: frm.doc,
				method: 'create_or_update_receivable_entry',
				freeze: true,
				freeze_message: __('Updating receivable entry...')
			}).then((r) => {
				if (!r.exc) {
					frm.refresh_field('recievable');
					frm.refresh_field('receivable_created');
				}
			});
		}
	},

	get_invoices(frm) {
		frm.call({
			doc: frm.doc,
			method: 'get_invoices',
			freeze: true,
			freeze_message: __('Fetching entries for policy number...')
		}).then((r) => {
			if (!r.exc) {
				frm.refresh_fields(['mi_nolon_table','car_entry_expenses_table','amount','total_expenses','total_amount']);
				// Recalculate total nolon amount after fetching invoices
				calculate_total_nolon_amount(frm);
			}
		});
	},

	print(frm) {
		// Open print URL in new window/tab with all parameters
		const printUrl = `https://moselim-transport.site/printview?doctype=Mostakhlas%20Invoice&name=${frm.doc.name}&trigger_print=1&format=Mostakhlas%20Invoice&no_letterhead=1&letterhead=No%20Letterhead&settings=%7B%7D&_lang=en`;
		window.open(printUrl, '_blank');
	}
});

// Handle MI Nolon Table events
frappe.ui.form.on("MI Nolon Table", {
	qty: function(frm, cdt, cdn) {
		console.log('Mostakhlas Invoice - qty changed');
		setTimeout(() => calculate_total_nolon_amount(frm), 100);
	},
	nolon_price: function(frm, cdt, cdn) {
		console.log('Mostakhlas Invoice - nolon_price changed');
		setTimeout(() => calculate_total_nolon_amount(frm), 100);
	},
	nolon_amount: function(frm, cdt, cdn) {
		console.log('Mostakhlas Invoice - nolon_amount changed');
		setTimeout(() => calculate_total_nolon_amount(frm), 100);
	},
	mi_nolon_table_remove: function(frm, cdt, cdn) {
		console.log('Mostakhlas Invoice - row removed');
		calculate_total_nolon_amount(frm);
	},
	mi_nolon_table_add: function(frm, cdt, cdn) {
		console.log('Mostakhlas Invoice - row added');
		calculate_total_nolon_amount(frm);
	}
});

// Calculate total nolon amount from child table
function calculate_total_nolon_amount(frm) {
    let total = 0;
    console.log('Mostakhlas Invoice - calculate_total_nolon_amount called');
    if (frm.doc.mi_nolon_table) {
        frm.doc.mi_nolon_table.forEach(function(row) {
            if (row.nolon_amount) {
                total += flt(row.nolon_amount);
            }
        });
    }
    console.log('Mostakhlas Invoice - Total calculated:', total);
    frm.set_value('nolon_amount', total);
}

// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on('Receivables', {
	refresh: function(frm) {
		// Set default date to today for new documents
		if (frm.is_new() && !frm.doc.date) {
			frm.set_value('date', frappe.datetime.get_today());
		}
	},
	
	reference_doctype: function(frm) {
		// Check for duplicates when reference doctype changes
		frm.trigger('check_duplicate_validation');
		// Fetch car from Car Entry if reference is Car Entry
		frm.trigger('fetch_car_from_reference');
	},
	
	reference_name: function(frm) {
		// Check for duplicates when reference name changes
		frm.trigger('check_duplicate_validation');
		// Fetch car from Car Entry if reference is Car Entry
		frm.trigger('fetch_car_from_reference');
	},
	
	fetch_car_from_reference: function(frm) {
		// Fetch car from Car Entry if reference_doctype is Car Entry
		if (frm.doc.reference_doctype === "Car Entry" && frm.doc.reference_name) {
			frappe.db.get_value("Car Entry", frm.doc.reference_name, "car", (r) => {
				if (r && r.car) {
					frm.set_value("car_car_entry", r.car);
				}
			});
		}
	},
	
	amount: function(frm) {
		// Check for duplicates when amount changes
		frm.trigger('check_duplicate_validation');
	},
	
	type: function(frm) {
		// Check for duplicates when type changes
		frm.trigger('check_duplicate_validation');
		
		if (frm.doc.type !== "وصل تحت حساب سيارة") {
			frm.set_value('car', '');
		}
	},
	
	company_name: function(frm) {
		// Check for duplicates when company name changes
		frm.trigger('check_duplicate_validation');
	},
	
	subcontractor: function(frm) {
		// Check for duplicates when subcontractor changes
		frm.trigger('check_duplicate_validation');
	},
	
	ref_link_user_name: function(frm) {
		// Check for duplicates when ref_link_user_name changes
		frm.trigger('check_duplicate_validation');
	},
	
	check_duplicate_validation: function(frm) {
		// Check for duplicate receivables if all required fields are present
		if (frm.doc.amount && frm.doc.type && frm.doc.reference_doctype && frm.doc.reference_name) {
			
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.receivables.receivables.check_duplicate_receivable',
				args: {
					amount: frm.doc.amount,
					type: frm.doc.type,
					reference_doctype: frm.doc.reference_doctype,
					reference_name: frm.doc.reference_name,
					company_name: frm.doc.company_name,
					subcontractor: frm.doc.subcontractor,
					ref_link_user_name: frm.doc.ref_link_user_name,
					exclude_name: frm.doc.name
				},
				callback: function(r) {
					// Silently check for duplicates without showing error message
					// This prevents insertion of duplicate records without user notification
					if (r.message && r.message.has_duplicates) {
						// Duplicate found - do nothing (silent prevention)
						return;
					}
				}
			});
		}
	}
});

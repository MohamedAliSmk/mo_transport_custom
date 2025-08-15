// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on("Car Entry", {
	refresh(frm) {		
		frm.add_custom_button(__('انشاء عهدة سائق'), function() {
			frm.trigger('create_custom_driver_advance');
		}, __('Actions'));
		
		frm.add_custom_button(__('انشاء عهدة مقاولين ومستخلصين'), function() {
			frm.trigger('create_contractor_customer_advance');
		}, __('Actions'));
	},
	
	nolon: function(frm) {
		// Trigger amount calculation when nolon changes
		if (frm.doc.nolon && frm.doc.territory) {
			frm.trigger('calculate_amount');
		}
	},
	
	territory: function(frm) {
		// Trigger amount calculation when territory changes
		if (frm.doc.nolon && frm.doc.territory) {
			frm.trigger('calculate_amount');
		}
	},
	
	type: function(frm) {
		// Trigger amount calculation when type changes
		if (frm.doc.nolon && frm.doc.territory) {
			frm.trigger('calculate_amount');
		}
	},
	
	calculate_amount: function(frm) {
		// Call server method to calculate amount
		if (frm.doc.nolon && frm.doc.territory && frm.doc.type) {
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.calculate_amount_from_price_list',
				args: {
					doc_name: frm.doc.name,
					nolon: frm.doc.nolon,
					territory: frm.doc.territory,
					type: frm.doc.type
				},
				callback: function(r) {
					if (r.message && r.message.amount !== undefined) {
						frm.set_value('amount', r.message.amount);
					}
				}
			});
		}
	},
	
	create_custom_driver_advance: function(frm) {
		// Create custom driver advance with popup for cash/bank and amount
		if (!frm.doc.driver) {
			frappe.msgprint(__('اختر سائق أولاً'));
			return;
		}
		
		// Create popup dialog
		let d = new frappe.ui.Dialog({
			title: __('انشاء عهدة سائق'),
			fields: [
				{
					fieldtype: 'Link',
					fieldname: 'cashbank',
					label: __('Cash/Bank'),
					options: 'Cash and Banks',
					reqd: 1,
                     default:'العهده اليومية'
				},
				{
					fieldtype: 'Float',
					fieldname: 'amount',
					label: __('Amount'),
					reqd: 1
				}
			],
			primary_action_label: __('Create'),
			primary_action: function() {
				let values = d.get_values();
				if (!values) return;
				
				frm.call({
					method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_custom_driver_advance',
					args: {
						car_entry_name: frm.doc.name,
						driver: frm.doc.driver,
						cashbank: values.cashbank,
						amount: values.amount
					},
					callback: function(r) {
						if (r.message && r.message.payable_name) {
							d.hide();
							frappe.msgprint({
								title: __('Success'),
								message: __('Driver advance created successfully: {0}', [r.message.payable_name]),
								indicator: 'green'
							});
							// Open the created payable
							frappe.set_route('Form', 'Payables', r.message.payable_name);
						}
					}
				});
			}
		});
		
		d.show();
	},
	
	create_contractor_customer_advance: function(frm) {
		// Create contractor/customer advance with popup
		if (!frm.doc.type) {
			frappe.msgprint(__('اختر النوع أولاً'));
			return;
		}
		
		if (frm.doc.type === "مقاول" && !frm.doc.subcontractor) {
			frappe.msgprint(__('اختر المقاول أولاً'));
			return;
		}
		
		if (frm.doc.type === "مستخلص" && !frm.doc.customer) {
			frappe.msgprint(__('اختر المستخلص أولاً'));
			return;
		}
		
		// Create popup dialog
		let d = new frappe.ui.Dialog({
			title: __('انشاء عهدة مقاولين ومستخلصين'),
			fields: [
				{
					fieldtype: 'Link',
					fieldname: 'cashbank',
					label: __('Cash/Bank'),
					options: 'Cash and Banks',
					reqd: 1,
					default: 'العهده اليومية'
				},
				{
					fieldtype: 'Float',
					fieldname: 'amount',
					label: __('Amount'),
					reqd: 1
				}
			],
			primary_action_label: __('Create'),
			primary_action: function() {
				let values = d.get_values();
				if (!values) return;
				
				// Prepare arguments based on type
				let args = {
					car_entry_name: frm.doc.name,
					type: frm.doc.type,
					cashbank: values.cashbank,
					amount: values.amount
				};
				
				// Add type-specific parameters
				if (frm.doc.type === "مقاول") {
					args.subcontractor = frm.doc.subcontractor;
				} else if (frm.doc.type === "مستخلص") {
					args.customer = frm.doc.customer;
				}
				
				frm.call({
					method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_contractor_customer_advance',
					args: args,
					callback: function(r) {
						if (r.message && r.message.receivable_name) {
							d.hide();
							frappe.msgprint({
								title: __('Success'),
								message: __('Advance created successfully: {0}', [r.message.receivable_name]),
								indicator: 'green'
							});
							// Open the created receivable
							frappe.set_route('Form', 'Receivables', r.message.receivable_name);
						}
					}
				});
			}
		});
		
		d.show();
	}
});

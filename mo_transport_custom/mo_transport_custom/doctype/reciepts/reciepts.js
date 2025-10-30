// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on("Reciepts", {
	refresh(frm) {
        if (!frm.doc.created_by) {
            // get user full name from Python method
            frappe.call({
                method: "mo_transport_custom.mo_transport_custom.doctype.reciepts.reciepts.get_user_full_name",
                callback: function(r) {
                    if (r.message) {
                        frm.set_value("created_by", r.message);
                    }
                }
            });
        }

        // Add button to create Receipt Invoice
        if (frm.doc.name && !frm.doc.__islocal) {
            frm.add_custom_button(__('Create Receipt Invoice'), function() {
                create_receipt_invoice(frm);
            }, __('Create'));
        }
	},
});

function create_receipt_invoice(frm) {
    frappe.call({
        method: "mo_transport_custom.mo_transport_custom.doctype.reciepts.reciepts.create_receipt_invoice",
        args: {
            reciepts_doc: frm.doc.name
        },
        callback: function(r) {
            if (r.message) {
                frappe.msgprint(__('Receipt Invoice {0} created successfully', [r.message.name]));
                frappe.set_route('Form', 'Receipt Invoice', r.message.name);
            }
        }
    });
}

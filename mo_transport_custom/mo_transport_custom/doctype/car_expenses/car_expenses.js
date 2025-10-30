// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on("Car Expenses", {
	refresh(frm) {
		if(frm.is_new()){
			fetch_driver_expenses(frm);
		}
	},
	
	driver(frm) {
		if (frm.doc.driver) {
			fetch_driver_expenses(frm);
		}
	}
});

function fetch_driver_expenses(frm) {
	frappe.call({
		method: "mo_transport_custom.mo_transport_custom.doctype.car_expenses.car_expenses.get_driver_expenses",
		callback: function(r) {
			if (r.message && r.message.status === "success" && r.message.driver_expenses) {
				// Clear existing table
				frm.clear_table("driver_expenes_table");
				
				// Add driver expenses to the table
				r.message.driver_expenses.forEach(function(expense) {
					let row = frm.add_child("driver_expenes_table");
					row.expense = expense.expense;
					row.expense_amount = expense.expense_amount;
					row.notes = expense.notes;
				});
				
				// Refresh the table
				frm.refresh_field("driver_expenes_table");
				
				// Calculate total
				calculate_total_driver_expenses(frm);
			} else if (r.message && r.message.status === "error") {
				frappe.msgprint(__("Error fetching driver expenses: {0}", [r.message.message]));
			}
		}
	});
}

function calculate_total_driver_expenses(frm) {
	let total = 0;
	frm.doc.driver_expenes_table.forEach(function(row) {
		if (row.expense_amount) {
			total += parseFloat(row.expense_amount);
		}
	});
	frm.set_value("total_driver_expences", total);
}

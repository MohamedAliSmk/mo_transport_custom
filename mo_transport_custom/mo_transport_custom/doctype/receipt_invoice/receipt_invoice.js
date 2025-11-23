// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on("Receipt Invoice", {
	refresh(frm) {
		// Add button to fetch customer expenses from Car Entry Expenses
		if (frm.is_new()) {
				fetch_customer_expenses(frm);
		}
		// Calculate total nolon amount on form refresh
		calculate_total_nolon_amount(frm);
		// Calculate total expenses and total amount
		calculate_total_expenses(frm);
		calculate_total_amount(frm);
		
		// Update outstanding amount on refresh
		if (!frm.is_new()) {
			update_outstanding_amount(frm);
		}
		
		// Add payment creation button for submitted documents
		if (!frm.is_new() && frm.doc.total_amount > 0) {
			frm.add_custom_button(__('إنشاء دفع'), function() {
				create_payment_from_receipt_invoice(frm);
			}, __('Actions'));
		}
	},
});

// Handle MI Nolon Table events
frappe.ui.form.on("MI Nolon Table", {
	qty: function(frm, cdt, cdn) {
		console.log('Receipt Invoice - qty changed');
		setTimeout(() => calculate_total_nolon_amount(frm), 100);
	},
	nolon_price: function(frm, cdt, cdn) {
		console.log('Receipt Invoice - nolon_price changed');
		setTimeout(() => calculate_total_nolon_amount(frm), 100);
	},
	nolon_amount: function(frm, cdt, cdn) {
		console.log('Receipt Invoice - nolon_amount changed');
		setTimeout(() => calculate_total_nolon_amount(frm), 100);
	},
	mi_nolon_table_remove: function(frm, cdt, cdn) {
		console.log('Receipt Invoice - row removed');
		calculate_total_nolon_amount(frm);
	},
	mi_nolon_table_add: function(frm, cdt, cdn) {
		console.log('Receipt Invoice - row added');
		calculate_total_nolon_amount(frm);
	}
});

// Handle Mustakhlas Expenses Table events
frappe.ui.form.on("Car Entry Expenses Table", {
	expense_amount: function(frm, cdt, cdn) {
		console.log('Receipt Invoice - expense_amount changed');
		setTimeout(() => {
			calculate_total_expenses(frm);
			calculate_total_amount(frm);
		}, 100);
	},
	mustakhlas_expenses_remove: function(frm, cdt, cdn) {
		console.log('Receipt Invoice - expense row removed');
		calculate_total_expenses(frm);
		calculate_total_amount(frm);
	},
	mustakhlas_expenses_add: function(frm, cdt, cdn) {
		console.log('Receipt Invoice - expense row added');
		calculate_total_expenses(frm);
		calculate_total_amount(frm);
	}
});

// Calculate total nolon amount from child table
function calculate_total_nolon_amount(frm) {
    let total = 0;
    console.log('Receipt Invoice - calculate_total_nolon_amount called');
    if (frm.doc.mi_nolon_table) {
        frm.doc.mi_nolon_table.forEach(function(row) {
            if (row.nolon_amount) {
                total += flt(row.nolon_amount);
            }
        });
    }
    console.log('Receipt Invoice - Total calculated:', total);
    frm.set_value('nolon_amount', total);
    // Trigger total amount calculation when nolon amount changes
    calculate_total_amount(frm);
}

// Calculate total expenses from mustakhlas_expenses table
function calculate_total_expenses(frm) {
    let total = 0;
    console.log('Receipt Invoice - calculate_total_expenses called');
    if (frm.doc.mustakhlas_expenses) {
        frm.doc.mustakhlas_expenses.forEach(function(row) {
            if (row.expense_amount) {
                total += flt(row.expense_amount);
            }
        });
    }
    console.log('Receipt Invoice - Total expenses calculated:', total);
    frm.set_value('total_expenses', total);
}

// Calculate total amount (Amount + Total Expenses)
function calculate_total_amount(frm) {
    let nolon_amount = flt(frm.doc.nolon_amount) || 0;
    let total_expenses = flt(frm.doc.total_expenses) || 0;
    let total_amount = nolon_amount + total_expenses;
    
    console.log('Receipt Invoice - calculate_total_amount called');
    console.log('Nolon Amount:', nolon_amount);
    console.log('Total Expenses:', total_expenses);
    console.log('Total Amount:', total_amount);
    
    frm.set_value('total_amount', total_amount);
}

function fetch_customer_expenses(frm) {
	frappe.call({
		method: "mo_transport_custom.mo_transport_custom.doctype.receipt_invoice.receipt_invoice.fetch_customer_expenses_from_car_entry_expenses",
		callback: function(r) {
			if (r.message && r.message.expenses) {
				// Clear existing expenses
				frm.clear_table("mustakhlas_expenses");
				
				// Add new expenses
				if (r.message.expenses.length > 0) {
					r.message.expenses.forEach(function(expense) {
						let row = frm.add_child("mustakhlas_expenses");
						row.expense = expense.expense;
						row.quantity = expense.quantity || 1;
						row.expense_amount = expense.expense_amount;
						row.notes = expense.notes || "";
					});
					
					frm.refresh_field("mustakhlas_expenses");
					
					// Calculate totals after expenses are loaded
					calculate_total_expenses(frm);
					calculate_total_amount(frm);
					
					// frappe.msgprint({
					// 	title: __('Success'),
					// 	message: __('Customer expenses fetched successfully. {0} expenses added.', [r.message.expenses.length]),
					// 	indicator: 'green'
					// });
				} else {
					frappe.msgprint({
						title: __('No Data'),
						message: __('No customer expenses found in Car Entry Expenses.'),
						indicator: 'orange'
					});
				}
			}
		}
	});
}

// Update outstanding amount from server
function update_outstanding_amount(frm) {
	if (frm.doc.name) {
		frappe.call({
			method: "mo_transport_custom.mo_transport_custom.doctype.receipt_invoice.receipt_invoice.update_outstanding_amount",
			args: {
				receipt_invoice_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message && r.message.success) {
					frm.set_value('paid_amount', r.message.paid_amount);
					frm.set_value('outstanding_amount', r.message.outstanding_amount);
				}
			}
		});
	}
}

// Create payment from Receipt Invoice
function create_payment_from_receipt_invoice(frm) {
	if (!frm.doc.mostakhles) {
		frappe.msgprint({
			title: __('خطأ'),
			message: __('يجب تحديد اسم الشركة (المستخلص)'),
			indicator: 'red'
		});
		return;
	}
	
	// Create dialog for user to enter payment amount
	let d = new frappe.ui.Dialog({
		title: __('إنشاء دفع للمستخلص'),
		fields: [
			{
				label: __('المستخلص'),
				fieldtype: 'Data',
				fieldname: 'customer',
				default: frm.doc.mostakhles,
				read_only: 1
			},
			{
				label: __('الإجمالي'),
				fieldtype: 'Currency',
				fieldname: 'total_amount',
				default: frm.doc.total_amount || 0,
				read_only: 1
			},
			{
				label: __('المدفوع'),
				fieldtype: 'Currency',
				fieldname: 'paid_amount',
				default: frm.doc.paid_amount || 0,
				read_only: 1
			},
			{
				label: __('المتبقي'),
				fieldtype: 'Currency',
				fieldname: 'outstanding',
				default: frm.doc.outstanding_amount || 0,
				read_only: 1
			},
			{
				fieldtype: 'Column Break'
			},
			{
				label: __('مبلغ الدفع'),
				fieldtype: 'Currency',
				fieldname: 'amount',
				reqd: 1,
				default: frm.doc.outstanding_amount || frm.doc.total_amount || 0
			},
			{
				label: __('تاريخ الدفع'),
				fieldtype: 'Date',
				fieldname: 'date',
				reqd: 1,
				default: frm.doc.date || frappe.datetime.get_today()
			}
		],
		primary_action_label: __('إنشاء دفع'),
		primary_action(values) {
			if (!values.amount || values.amount <= 0) {
				frappe.msgprint({
					title: __('خطأ'),
					message: __('مبلغ الدفع يجب أن يكون أكبر من صفر'),
					indicator: 'red'
				});
				return;
			}
			
			// Check if amount exceeds outstanding
			let outstanding_amount = flt(frm.doc.outstanding_amount) || 0;
			if (values.amount > outstanding_amount && outstanding_amount > 0) {
				frappe.confirm(
					__('المبلغ المدخل ({0}) أكبر من المبلغ المتبقي ({1}). هل تريد المتابعة؟', 
						[format_currency(values.amount), format_currency(outstanding_amount)]),
					function() {
						// User confirmed, proceed with payment
						create_receivable_payment(frm, values, d);
					},
					function() {
						// User cancelled, do nothing
						return;
					}
				);
				return;
			}
			
			// Proceed with payment
			create_receivable_payment(frm, values, d);
		}
	});
	
	d.show();
}

// Helper function to create receivable payment
function create_receivable_payment(frm, values, dialog) {
	frappe.call({
		method: "mo_transport_custom.mo_transport_custom.doctype.receipt_invoice.receipt_invoice.create_payment_and_receivable",
		args: {
			receipt_invoice_name: frm.doc.name,
			amount: values.amount,
			customer: values.customer,
			date: values.date,
			policy_no: frm.doc.policy_no,
			certificate_no: frm.doc.certificate_no,
			company_name: frm.doc.company_name
		},
		callback: function(r) {
			if (r.message && r.message.success) {
				frappe.msgprint({
					title: __('نجح'),
					message: __('تم إنشاء الدفع بنجاح: {0}', [r.message.receivable_name]),
					indicator: 'green'
				});
				
				// Close dialog and refresh amounts
				dialog.hide();
				update_outstanding_amount(frm);
				frm.refresh_fields(['paid_amount', 'outstanding_amount']);
			} else {
				frappe.msgprint({
					title: __('خطأ'),
					message: r.message.error || __('حدث خطأ أثناء إنشاء الدفع'),
					indicator: 'red'
				});
			}
		}
	});
}

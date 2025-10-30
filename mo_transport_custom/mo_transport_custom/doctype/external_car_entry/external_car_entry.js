// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on("External Car Entry", {
	refresh(frm) {		

		// Fetch default expenses for new documents
		if (frm.doc.__islocal && (!frm.doc.car_entry_expenses_table || frm.doc.car_entry_expenses_table.length === 0)) {
			frm.trigger('fetch_default_expenses');
		}
		
		// Add button to create external car settlement payable
		if (!frm.doc.__islocal) {
			frm.add_custom_button(__('إنشاء تصفية سيارات خارجية'), function() {
				frm.trigger('create_external_car_settlement_payable');
			}, __('إنشاء'));
			
		}
	},
	
	nolon: function(frm) {
		// Trigger amount calculation when nolon changes
		if (frm.doc.nolon && frm.doc.territory) {
			frm.trigger('calculate_amount');
		}
	},
	
	nolon_amount: function(frm) {
		// Trigger company-specific calculations when nolon_amount changes
		frm.trigger('calculate_company_totals');
	},
	
	territory: function(frm) {
		// Trigger amount calculation when territory changes
		if (frm.doc.nolon && frm.doc.territory) {
			frm.trigger('calculate_amount');
		}
	},
	
	driver: function(frm) {
		// Trigger driver balance calculation when driver changes
		if (frm.doc.driver) {
			frm.trigger('calculate_driver_balance');
		}
	},
	
	driver_advance_amount: function(frm) {
		// Automatically create driver advance when amount is set (only if doc is saved)
		if (frm.doc.driver_advance_amount && frm.doc.driver && !frm.doc.driver_advance_entry && !frm.doc.__islocal) {
			frm.trigger('create_automatic_driver_advance');
		}
	},
	
	calculate_amount: function(frm) {
		// Call server method to calculate amount
		if (frm.doc.nolon && frm.doc.territory) {
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.calculate_amount_from_price_list',
				args: {
					doc_name: frm.doc.name,
					nolon: frm.doc.nolon,
					territory: frm.doc.territory,
					type: "مقاول"
				},
				callback: function(r) {
					if (r.message && r.message.amount !== undefined) {
						frm.set_value('nolon_amount', r.message.amount);
						
						// Set the auto freight price field
						if (r.message.auto_freight_price !== undefined) {
							frm.set_value('auto_freight_price', r.message.auto_freight_price);
						}
						
						// Recalculate total amount after nolon amount changes
						frm.trigger('calculate_expenses_amount');
						// Also calculate company-specific totals
						frm.trigger('calculate_company_totals');
					}
				}
			});
		}
	},
	
	create_automatic_driver_advance: function(frm) {
		// Automatically create driver advance with default cash/bank
		if (!frm.doc.driver) {
			frappe.msgprint(__('اختر سائق أولاً'));
			return;
		}
		
		if (!frm.doc.driver_advance_amount || frm.doc.driver_advance_amount <= 0) {
			frappe.msgprint(__('أدخل مبلغ العهدة أولاً'));
			return;
		}
		
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.create_automatic_driver_advance',
			args: {
				car_entry_name: frm.doc.name,
				driver: frm.doc.driver,
				amount: frm.doc.driver_advance_amount
			},
			callback: function(r) {
				if (r.message && r.message.payable_name) {
					frm.set_value('driver_advance_entry', r.message.payable_name);
					frappe.msgprint({
						title: __('تم بنجاح'),
						message: __('تم إنشاء عهدة السائق تلقائياً: {0}', [r.message.payable_name]),
						indicator: 'green'
					});
				}
			}
		});
	},
	
	after_save: function(frm) {
		// Create driver advance after document is saved if conditions are met
		if (frm.doc.driver_advance_amount && frm.doc.driver && !frm.doc.driver_advance_entry) {
			frm.trigger('create_automatic_driver_advance');
		}
		
		// Show summary of expense payables created
		frm.trigger('show_expense_payables_summary');
		
		// Show summary of company receivables created
		frm.trigger('show_company_receivables_summary');
	},
	
	show_expense_payables_summary: function(frm) {
		// Get expense payables created for this car entry
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.get_expense_payables_summary',
			args: {
				car_entry_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message && r.message.payables && r.message.payables.length > 0) {
					let message = __('تم إنشاء المصروفات التالية:') + '<br><br>';
					r.message.payables.forEach(function(payable) {
						message += __('• ') + payable.expenses + ': ' + payable.amount + '<br>';
					});
					
					frappe.msgprint({
						title: __('ملخص المصروفات'),
						message: message,
						indicator: 'green'
					});
				}
			}
		});
	},
	
	show_company_receivables_summary: function(frm) {
		// Get company receivables created for this car entry
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.get_company_receivables_summary',
			args: {
				car_entry_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message && r.message.receivables && r.message.receivables.length > 0) {
					let message = __('تم إنشاء مقبوضات اسم الشركة التالية:') + '<br><br>';
					r.message.receivables.forEach(function(receivable) {
						message += __('• ') + receivable.name + ': ' + receivable.amount + '<br>';
					});
					
					frappe.msgprint({
						title: __('ملخص مقبوضات اسم الشركة'),
						message: message,
						indicator: 'green'
					});
				}
			}
		});
	},
	fetch_default_expenses: function(frm) {
		// Fetch default expenses from Car Entry Expenses for company type
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.fetch_default_expenses',
			args: {
				type: "اسم الشركة"
			},
			callback: function(r) {
				if (r.message && r.message.expenses && r.message.expenses.length > 0) {
					// Clear existing expenses table
					frm.clear_table('car_entry_expenses_table');
					
					// Add fetched expenses to the table
					r.message.expenses.forEach(function(expense) {
						let row = frm.add_child('car_entry_expenses_table');
						row.expense = expense.expense;
						row.expense_amount = expense.expense_amount;
					});
					
					// Refresh the table
					frm.refresh_field('car_entry_expenses_table');
					
					// Calculate total expenses amount
					frm.trigger('calculate_expenses_amount');
				}
			}
		});
	},
	
	calculate_expenses_amount: function(frm) {
		// Calculate total expenses amount (quantity * expense_amount for each row)
		let total_expenses = 0;
		if (frm.doc.car_entry_expenses_table) {
			frm.doc.car_entry_expenses_table.forEach(function(row) {
				let quantity = parseFloat(row.quantity) || 1; // Default to 1 if quantity is empty
				let expense_amount = parseFloat(row.expense_amount) || 0;
				total_expenses += quantity * expense_amount;
			});
		}
		
		frm.set_value('expenses_amount', total_expenses);
		
		// Calculate company-specific totals
		frm.trigger('calculate_company_totals');
	},
	
	calculate_company_totals: function(frm) {
		let nolon_amount = parseFloat(frm.doc.nolon_amount) || 0;
		let expenses_amount = parseFloat(frm.doc.expenses_amount) || 0;
		let total_company_amount = nolon_amount + expenses_amount;
		// For company type: total_subcontractor_amount = nolon_amount
		frm.set_value('total_subcontractor_amount', total_company_amount);
	},
	
	calculate_driver_balance: function(frm) {
		// Call server method to calculate driver balance
		if (frm.doc.driver) {
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.calculate_driver_balance',
				args: {
					driver: frm.doc.driver
				},
				callback: function(r) {
					if (r.message && r.message.balance !== undefined) {
						frm.set_value('driver_balance', r.message.balance);
					}
				}
			});
		}
	},
	
	company_name: function(frm) {
		// Auto-fill subcontractor when company name is selected
		if (frm.doc.company_name) {
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.get_subcontractor_from_company',
				args: {
					company_name: frm.doc.company_name
				},
				callback: function(r) {
					if (r.message && r.message.subcontractor) {
						frm.set_value('subcontractor', r.message.subcontractor);
					}
				}
			});
		}
	}
});

// Event handlers for car_entry_expenses_table
frappe.ui.form.on("Car Entry Expenses Table", {
	quantity: function(frm, cdt, cdn) {
		// Recalculate expenses amount when quantity changes
		frm.trigger('calculate_expenses_amount');
	},
	
	expense_amount: function(frm, cdt, cdn) {
		// Recalculate expenses amount when expense amount changes
		frm.trigger('calculate_expenses_amount');
	},
	
	car_entry_expenses_table_remove: function(frm, cdt, cdn) {
		// Recalculate expenses amount when a row is removed
		frm.trigger('calculate_expenses_amount');
		
		// Show warning if row is removed and document is not new
		if (!frm.doc.__islocal) {
			frappe.show_alert(__('سيتم حذف المصروف المرتبط عند الحفظ'), 3);
		}
	},
	
	car_entry_expenses_table_add: function(frm, cdt, cdn) {
		// Recalculate expenses amount when a new row is added
		frm.trigger('calculate_expenses_amount');
	}
});

// Add the manual creation method
frappe.ui.form.on("External Car Entry", {
	create_expense_payables_manually: function(frm) {
		// Manually trigger expense payables creation
		if (!frm.doc.car_entry_expenses_table || frm.doc.car_entry_expenses_table.length === 0) {
			frappe.msgprint(__('لا توجد مصروفات لإنشاؤها'));
			return;
		}
		
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.create_expense_payables_manually',
			args: {
				car_entry_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message && r.message.success) {
					frappe.msgprint({
						title: __('تم بنجاح'),
						message: __('تم إنشاء ') + r.message.count + __(' مصروف بنجاح'),
						indicator: 'green'
					});
					// Refresh the form to show updated data
					frm.refresh();
				}
			}
		});
	},
	
	create_external_car_advance_payable_manually: function(frm) {
		// Manually create external car advance payable
		if (!frm.doc.advance_amount || frm.doc.advance_amount <= 0) {
			frappe.msgprint(__('أدخل مبلغ العهدة أولاً'));
			return;
		}
		
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.create_external_car_advance_payable_manually',
			args: {
				car_entry_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message && r.message.success) {
					frappe.msgprint({
						title: __('تم بنجاح'),
						message: r.message.message,
						indicator: 'green'
					});
					// Refresh the form to show updated data
					frm.refresh();
				}
			}
		});
	},
	
	create_external_car_settlement_payable: function(frm) {
		// Create external car settlement payable with user input amount
		let dialog = new frappe.ui.Dialog({
			title: __('إنشاء تصفية سيارات خارجية'),
			fields: [
				{
					label: __('المبلغ'),
					fieldname: 'amount',
					fieldtype: 'Currency',
					reqd: 1,
					description: __('أدخل المبلغ المراد إنشاء التصفية به')
				},
				{
					label: __('البيان'),
					fieldname: 'description',
					fieldtype: 'Text',
					description: __('وصف اختياري للتصفية')
				}
			],
			primary_action_label: __('إنشاء'),
			primary_action: function(values) {
				if (!values.amount || values.amount <= 0) {
					frappe.msgprint(__('يرجى إدخال مبلغ صحيح أكبر من الصفر'));
					return;
				}
				
				// Call server method to create settlement payable
				frm.call({
					method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.create_external_car_settlement_payable_manually',
					args: {
						car_entry_name: frm.doc.name,
						amount: values.amount,
						description: values.description || ''
					},
					callback: function(r) {
						if (r.message && r.message.success) {
							frappe.msgprint({
								title: __('تم بنجاح'),
								message: __('تم إنشاء تصفية سيارات خارجية بنجاح: ') + r.message.payable_name,
								indicator: 'green'
							});
							// Close dialog
							dialog.hide();
							// Refresh the form to show updated data
							frm.refresh();
						} else if (r.message && r.message.error) {
							frappe.msgprint({
								title: __('خطأ'),
								message: r.message.error,
								indicator: 'red'
							});
						}
					}
				});
			}
		});
		
		dialog.show();
	},
	
	cleanup_duplicate_settlement_payables: function(frm) {
		// Clean up duplicate settlement payables
		frappe.confirm(
			__('هل تريد تنظيف تصفيات سيارات خارجية المكررة؟ سيتم الاحتفاظ بأحدث تصفية وحذف الباقي.'),
			function() {
				frm.call({
					method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.cleanup_duplicate_settlement_payables',
					args: {
						car_entry_name: frm.doc.name
					},
					callback: function(r) {
						if (r.message && r.message.success) {
							frappe.msgprint({
								title: __('تم بنجاح'),
								message: r.message.message,
								indicator: 'green'
							});
							// Refresh the form to show updated data
							frm.refresh();
						} else if (r.message && r.message.error) {
							frappe.msgprint({
								title: __('خطأ'),
								message: r.message.error,
								indicator: 'red'
							});
						}
					}
				});
			}
		);
	}
});
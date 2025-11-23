// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

function set_manual_nolon_flag(frm, isManual) {
	const manual = !!isManual;
	frm._manual_nolon_amount = manual;
	frm.doc.__ignore_price_list = manual ? 1 : 0;
	if (frm.fields_dict && frm.fields_dict.__ignore_price_list) {
		frm.refresh_field('__ignore_price_list');
	}
}

function set_nolon_amount_from_server(frm, value, afterSetCallback) {
	frm._setting_nolon_amount_from_script = true;

	const finalize = function() {
		frm._setting_nolon_amount_from_script = false;
		set_manual_nolon_flag(frm, false);

		if (typeof afterSetCallback === 'function') {
			afterSetCallback();
		}
	};

	const setValuePromise = frm.set_value('nolon_amount', value);

	if (setValuePromise && typeof setValuePromise.then === 'function') {
		setValuePromise.then(finalize).catch(() => finalize());
	} else {
		finalize();
	}
}

frappe.ui.form.on("External Car Entry", {
	refresh(frm) {		
		if (frm.doc.__ignore_price_list) {
			frm._manual_nolon_amount = true;
		}

		// Fetch default expenses for new documents
		if (frm.doc.__islocal && (!frm.doc.car_entry_expenses_table || frm.doc.car_entry_expenses_table.length === 0)) {
			frm.trigger('fetch_default_expenses');
		}
		
		// Add button to create external car settlement payable
		if (!frm.doc.__islocal) {
			frm.add_custom_button(__('إنشاء تصفية سيارات خارجية'), function() {
				frm.trigger('create_external_car_settlement_payable');
			}, __('إنشاء'));
			
			frm.add_custom_button(__('إنشاء دفع'), function() {
				frm.trigger('create_external_payment');
			}, __('Actions'));

			frm.add_custom_button(__('إنشاء مصروفات السيارة'), function() {
				frm.trigger('create_car_expenses_doc');
			}, __('Actions'));

			frm.trigger('refresh_payment_status');
		}

		frm.trigger('update_external_totals_preview');

		if (frm.doc.nolon && frm.doc.territory) {
			frm.add_custom_button(__('إعادة حساب مبلغ النولون'), function() {
				set_manual_nolon_flag(frm, false);
				frm._force_calculate_nolon_amount = true;
				try {
					frm.trigger('calculate_amount');
				} finally {
					frm._force_calculate_nolon_amount = false;
				}
			}, __('Actions'));
		}
	},
	
	nolon: function(frm) {
		// Trigger amount calculation when nolon changes
		if (frm.doc.nolon && frm.doc.territory) {
			set_manual_nolon_flag(frm, false);
			frm.trigger('calculate_amount');
		}
	},
	
	nolon_amount: function(frm) {
		// Trigger company-specific calculations when nolon_amount changes

		if (!frm._setting_nolon_amount_from_script) {
			const hasManualValue = frm.doc.nolon_amount !== undefined &&
				frm.doc.nolon_amount !== null &&
				frm.doc.nolon_amount !== '';
			set_manual_nolon_flag(frm, hasManualValue);
		}

		frm.trigger('calculate_company_totals');
		frm.trigger('update_external_totals_preview');
	},
	
	territory: function(frm) {
		// Trigger amount calculation when territory changes
		if (frm.doc.nolon && frm.doc.territory) {
			set_manual_nolon_flag(frm, false);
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

	advance_amount: function(frm) {
		frm.trigger('update_external_totals_preview');
	},
	
	calculate_amount: function(frm) {
		// Call server method to calculate amount
		if ((frm._manual_nolon_amount || frm.doc.__ignore_price_list) && !frm._force_calculate_nolon_amount) {
			console.log('Manual nolon_amount detected; skipping automatic fetch.');
			return;
		}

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
						set_nolon_amount_from_server(frm, r.message.amount, function() {
							// Recalculate total amount after nolon amount changes
							frm.trigger('calculate_expenses_amount');
							// Also calculate company-specific totals
							frm.trigger('calculate_company_totals');
						});
						
						// Set the auto freight price field
						if (r.message.auto_freight_price !== undefined) {
							frm.set_value('auto_freight_price', r.message.auto_freight_price);
						}
						
						return;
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
		
		if (frm.doc.driver && !frm.doc.__islocal) {
			setTimeout(function() {
				frm.call({
					method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_car_expenses',
					args: {
						car_entry_name: frm.doc.name,
						source_doctype: 'External Car Entry'
					},
					callback: function(r) {
						if (r.message && r.message.car_expenses_name) {
							frm.set_value('car_expenses_entry', r.message.car_expenses_name);
							frappe.show_alert(__('تم تحديث/إنشاء مصروفات السيارة: {0}', [r.message.car_expenses_name]), 5);
						}
					}
				});
			}, 100);
		}
		
		// Show summary of expense payables created
		frm.trigger('show_expense_payables_summary');
		
		// Show summary of company receivables created
		frm.trigger('show_company_receivables_summary');
	},

	create_car_expenses_doc: function(frm) {
		if (frm.is_new()) {
			frappe.msgprint(__('احفظ المستند أولاً'));
			return;
		}

		if (!frm.doc.driver) {
			frappe.msgprint(__('يرجى تحديد السائق أولاً'));
			return;
		}

		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_car_expenses',
			args: {
				car_entry_name: frm.doc.name,
				source_doctype: 'External Car Entry'
			},
			callback: function(r) {
				if (r.message && r.message.car_expenses_name) {
					frm.set_value('car_expenses_entry', r.message.car_expenses_name);
					frappe.msgprint({
						title: __('تم بنجاح'),
						message: __('تم إنشاء مستند مصروفات السيارة: {0}', [r.message.car_expenses_name]),
						indicator: 'green'
					});
					frappe.set_route('Form', 'Car Expenses', r.message.car_expenses_name);
				}
			}
		});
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

	update_external_totals_preview: function(frm) {
		let nolon_amount = parseFloat(frm.doc.nolon_amount) || 0;
		let advance_amount = parseFloat(frm.doc.advance_amount) || 0;
		let calculated_total = nolon_amount - advance_amount;
		let current_total = parseFloat(frm.doc.total_external_amount) || 0;

		if (calculated_total !== current_total) {
			frm.set_value('total_external_amount', calculated_total);
		}

		let paid_amount = parseFloat(frm.doc.paid_amount) || 0;
		let new_outstanding = calculated_total - paid_amount;
		if (new_outstanding !== parseFloat(frm.doc.outstanding_amount) || isNaN(parseFloat(frm.doc.outstanding_amount))) {
			frm.set_value('outstanding_amount', new_outstanding);
		}
	},

	refresh_payment_status: function(frm) {
		if (!frm.doc.name || frm.doc.__islocal) {
			return;
		}

		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.get_external_car_payment_status',
			args: {
				car_entry_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message) {
					if (r.message.total_amount !== undefined) {
						frm.set_value('total_external_amount', r.message.total_amount);
					}
					if (r.message.paid_amount !== undefined) {
						frm.set_value('paid_amount', r.message.paid_amount);
					}
					if (r.message.outstanding_amount !== undefined) {
						frm.set_value('outstanding_amount', r.message.outstanding_amount);
					}
				}
			}
		});
	},

	create_external_payment: function(frm) {
		if (!frm.doc.company_name) {
			frappe.msgprint(__('اختر اسم الشركة أولاً'));
			return;
		}

		let totalAmount = parseFloat(frm.doc.total_external_amount) || 0;
		if (totalAmount <= 0) {
			frappe.msgprint(__('لا يوجد مبلغ لإنشاء دفعة'));
			return;
		}

		let paidAmount = parseFloat(frm.doc.paid_amount) || 0;
		let outstandingAmount = parseFloat(frm.doc.outstanding_amount);
		if (isNaN(outstandingAmount)) {
			outstandingAmount = totalAmount - paidAmount;
		}

		let dialog = new frappe.ui.Dialog({
			title: __('إنشاء دفع للسيارة الخارجية'),
			fields: [
				{
					fieldtype: 'Data',
					fieldname: 'company',
					label: __('اسم الشركة'),
					read_only: 1,
					default: frm.doc.company_name
				},
				{
					fieldtype: 'Currency',
					fieldname: 'total_amount',
					label: __('الإجمالي'),
					read_only: 1,
					default: totalAmount
				},
				{
					fieldtype: 'Currency',
					fieldname: 'paid_amount',
					label: __('المدفوع'),
					read_only: 1,
					default: paidAmount
				},
				{
					fieldtype: 'Currency',
					fieldname: 'outstanding',
					label: __('المتبقي'),
					read_only: 1,
					default: outstandingAmount
				},
				{
					fieldtype: 'Column Break'
				},
				{
					fieldtype: 'Link',
					fieldname: 'cashbank',
					label: __('نقدي/بنك'),
					options: 'Cash and Banks',
					reqd: 1,
					default: 'العهده اليومية'
				},
				{
					fieldtype: 'Currency',
					fieldname: 'amount',
					label: __('مبلغ الدفع'),
					reqd: 1,
					default: outstandingAmount > 0 ? outstandingAmount : totalAmount
				},
				{
					fieldtype: 'Date',
					fieldname: 'date',
					label: __('تاريخ الدفع'),
					reqd: 1,
					default: frm.doc.date || frappe.datetime.get_today()
				},
				{
					fieldtype: 'Text',
					fieldname: 'notes',
					label: __('ملاحظات'),
					default: `دفع من حركة السيارة الخارجية ${frm.doc.name}`
				}
			],
			primary_action_label: __('إنشاء الدفع'),
			primary_action(values) {
				if (!values.amount || values.amount <= 0) {
					frappe.msgprint(__('مبلغ الدفع يجب أن يكون أكبر من صفر'));
					return;
				}

				const proceed = () => submit_external_payment(frm, dialog, values);
				if (outstandingAmount > 0 && values.amount > outstandingAmount) {
					frappe.confirm(
						__('المبلغ المدخل ({0}) أكبر من المبلغ المتبقي ({1}). هل تريد المتابعة؟', [
							format_currency(values.amount),
							format_currency(outstandingAmount)
						]),
						proceed,
						function() {
							return;
						}
					);
				} else {
					proceed();
				}
			}
		});

		dialog.show();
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

function submit_external_payment(frm, dialog, values) {
	frm.call({
		method: 'mo_transport_custom.mo_transport_custom.doctype.external_car_entry.external_car_entry.create_external_car_payment',
		args: {
			car_entry_name: frm.doc.name,
			amount: values.amount,
			cashbank: values.cashbank,
			date: values.date,
			notes: values.notes
		},
		callback: function(r) {
			if (r.message && r.message.success) {
				dialog.hide();
				if (r.message.paid_amount !== undefined) {
					frm.set_value('paid_amount', r.message.paid_amount);
				}
				if (r.message.outstanding_amount !== undefined) {
					frm.set_value('outstanding_amount', r.message.outstanding_amount);
				}
				frappe.msgprint({
					title: __('تم بنجاح'),
					message: __('تم إنشاء الدفع: {0}', [r.message.receivable_name]),
					indicator: 'green'
				});
				setTimeout(function() {
					frm.refresh();
				}, 100);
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
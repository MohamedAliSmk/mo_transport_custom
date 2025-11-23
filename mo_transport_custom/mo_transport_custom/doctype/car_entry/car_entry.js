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

frappe.ui.form.on("Car Entry", {
	refresh(frm) {		
		if (frm.doc.__ignore_price_list) {
			frm._manual_nolon_amount = true;
		}

		// Removed manual contractor/customer advance button; now driven by fields
		
		// Add button to refresh driver balance if driver is selected
		if (frm.doc.driver && !frm.is_new()) {
			frm.add_custom_button(__('تحديث رصيد السائق'), function() {
				frm.trigger('calculate_driver_balance_with_breakdown');
			}, __('Actions'));
		}
		
		// Add payment creation button for contractor type (not for settled entries)
		if (frm.doc.type === "مقاول" && frm.doc.subcontractor && !frm.is_new()) {
			frm.add_custom_button(__('إنشاء دفع'), function() {
				frm.trigger('create_contractor_payment');
			}, __('Actions'));
		}
		
		// Add manual calculation button for debugging
		if (frm.doc.nolon && frm.doc.territory && frm.doc.type) {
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
		
		
		// Calculate driver balance for existing documents when form is loaded (only once)
		if (frm.doc.driver && !frm.is_new() && !frm.doc.__islocal && !frm.doc.driver_balance) {
			frm.trigger('calculate_driver_balance');
		}
		
		
		// Fetch default expenses for new documents
		if (frm.doc.__islocal && (!frm.doc.car_entry_expenses_table || frm.doc.car_entry_expenses_table.length === 0)) {
			frm.trigger('fetch_default_expenses');
		}
		
		// Auto-calculate amount if all required fields are present
		if (frm.is_new() && frm.doc.nolon && frm.doc.territory && frm.doc.type) {
			frm.trigger('calculate_amount');
		}
		
		// Add button to manually create expense payables
		if (!frm.is_new() && frm.doc.car_entry_expenses_table && frm.doc.car_entry_expenses_table.length > 0) {
			frm.add_custom_button(__('إنشاء مصروفات'), function() {
				frm.trigger('create_expense_payables_manually');
			}, __('Actions'));
			
			// Add button to clear existing expense payables
			frm.add_custom_button(__('مسح المصروفات'), function() {
				frm.trigger('clear_expense_payables');
			}, __('Actions'));
		}
		// frm.add_custom_button(__('جلب مصروفات السائق'), function() {
		// 	frm.trigger('fetch_driver_expenses');
		// }, __('Actions'));
	},
	
	driver: function(frm) {
		// Calculate and set driver balance when driver is selected (only for new documents)
		console.log('Driver field changed to:', frm.doc.driver);
		if (frm.doc.driver && frm.doc.__islocal) {
			console.log('Triggering calculate_driver_balance for new document');
			frm.trigger('calculate_driver_balance');
		} else if (frm.doc.driver && !frm.doc.driver_balance) {
			// Only calculate if balance is not already set
			console.log('Triggering calculate_driver_balance for existing document without balance');
			frm.trigger('calculate_driver_balance');
		} else if (!frm.doc.driver) {
			// Clear driver balance if no driver is selected
			console.log('Clearing driver balance');
			frm.set_value('driver_balance', 0);
		}
		
		// Fetch driver expenses when driver is selected
		if (frm.doc.driver) {
			frm.trigger('fetch_driver_expenses');
		}
	},
	
	calculate_driver_balance: function(frm) {
		// Call server method to calculate driver balance (without showing breakdown)
		console.log('calculate_driver_balance function called');
		if (frm.doc.driver) {
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.calculate_driver_balance',
				args: {
					driver: frm.doc.driver
				},
				callback: function(r) {
					if (r.message && r.message.balance !== undefined) {
						frm.set_value('driver_balance', r.message.balance);
						console.log('Driver balance set to:', r.message.balance);
					} else {
						frappe.show_alert(__('خطأ في حساب رصيد السائق'), 3);
					}
				},
				error: function(r) {
					frappe.show_alert(__('خطأ في حساب رصيد السائق'), 3);
				}
			});
		}
	},
	
	calculate_driver_balance_with_breakdown: function(frm) {
		// Call server method to calculate driver balance and show breakdown
		console.log('calculate_driver_balance_with_breakdown function called');
		if (frm.doc.driver) {
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.calculate_driver_balance',
				args: {
					driver: frm.doc.driver
				},
				callback: function(r) {
					if (r.message && r.message.balance !== undefined) {
						frm.set_value('driver_balance', r.message.balance);
						
						// Show detailed breakdown if available
						if (r.message.details) {
							frm.trigger('show_driver_balance_breakdown', r.message.details);
						}
					} else {
						frappe.show_alert(__('خطأ في حساب رصيد السائق'), 3);
					}
				},
				error: function(r) {
					frappe.show_alert(__('خطأ في حساب رصيد السائق'), 3);
				}
			});
		}
	},
	
	show_driver_balance_breakdown: function(frm, details) {
		// Show detailed breakdown of driver balance
		// When called via frm.trigger(), details is passed as the first argument after frm
		if (!details && arguments.length > 1) {
			details = arguments[1];
		}
		
		let message = __('تفاصيل رصيد السائق:') + '<br><br>';
		
		// Show receivables summary
		message += __('<strong>المقبوضات:</strong> {0}'.format(details.total_receivables)) + '<br>';
		if (details.receivables_by_type && Object.keys(details.receivables_by_type).length > 0) {
			Object.keys(details.receivables_by_type).forEach(function(type) {
				message += __('• {0}: {1}'.format(type, details.receivables_by_type[type])) + '<br>';
			});
		} else {
			message += __('• لا توجد مقبوضات') + '<br>';
		}
		
		message += '<br>';
		
		// Show payables summary
		message += __('<strong>المدفوعات:</strong> {0}'.format(details.total_payables)) + '<br>';
		if (details.payables_by_type && Object.keys(details.payables_by_type).length > 0) {
			Object.keys(details.payables_by_type).forEach(function(type) {
				message += __('• {0}: {1}'.format(type, details.payables_by_type[type])) + '<br>';
			});
		} else {
			message += __('• لا توجد مدفوعات') + '<br>';
		}
		
		message += '<br>';
		
		// Show final balance
		let balance = details.total_receivables - details.total_payables;
		let balance_text = balance >= 0 ? __('السائق مدين: {0}'.format(balance)) : __('السائق دائن: {0}'.format(Math.abs(balance)));
		message += __('<strong>الرصيد النهائي:</strong> {0}'.format(balance_text));
		
		// Add summary of transaction counts
		message += '<br><br>';
		message += __('<strong>ملخص المعاملات:</strong>') + '<br>';
		message += __('• عدد المقبوضات: {0}'.format(details.receivables_count)) + '<br>';
		message += __('• عدد المدفوعات: {0}'.format(details.payables_count));
		
		frappe.msgprint({
			title: __('تفاصيل رصيد السائق'),
			message: message,
			indicator: balance >= 0 ? 'red' : 'green'
		});
	},
	
	nolon: function(frm) {
		// Trigger amount calculation when nolon changes
		console.log('Nolon field changed to:', frm.doc.nolon);
		if (frm.doc.nolon && frm.doc.territory && frm.doc.type) {
			set_manual_nolon_flag(frm, false);
			console.log('Triggering calculate_amount from nolon change');
			frm.trigger('calculate_amount');
		} else {
			console.log('Missing required fields for calculation:', {
				nolon: frm.doc.nolon,
				territory: frm.doc.territory,
				type: frm.doc.type
			});
		}
	},
	
	nolon_amount: function(frm) {
		// Trigger type-specific calculations when nolon_amount changes
		console.log('Nolon amount changed to:', frm.doc.nolon_amount);

		if (!frm._setting_nolon_amount_from_script) {
			const hasManualValue = frm.doc.nolon_amount !== undefined &&
				frm.doc.nolon_amount !== null &&
				frm.doc.nolon_amount !== '';
			set_manual_nolon_flag(frm, hasManualValue);
		}

		frm.trigger('calculate_type_specific_totals');
	},
	
	territory: function(frm) {
		// Trigger amount calculation when territory changes
		console.log('Territory field changed to:', frm.doc.territory);
		if (frm.doc.nolon && frm.doc.territory && frm.doc.type) {
			set_manual_nolon_flag(frm, false);
			console.log('Triggering calculate_amount from territory change');
			frm.trigger('calculate_amount');
		} else {
			console.log('Missing required fields for calculation:', {
				nolon: frm.doc.nolon,
				territory: frm.doc.territory,
				type: frm.doc.type
			});
		}
	},
	
	type: function(frm) {
		// Trigger amount calculation when type changes
		console.log('Type field changed to:', frm.doc.type);
		if (frm.doc.nolon && frm.doc.territory && frm.doc.type) {
			set_manual_nolon_flag(frm, false);
			console.log('Triggering calculate_amount from type change');
			frm.trigger('calculate_amount');
		} else {
			console.log('Missing required fields for calculation:', {
				nolon: frm.doc.nolon,
				territory: frm.doc.territory,
				type: frm.doc.type
			});
		}
		
		// Calculate type-specific totals when type changes
		frm.trigger('calculate_type_specific_totals');

		// Re-fetch default expenses when the type is selected for a new document and the table is still empty
		if (frm.doc.__islocal && (!frm.doc.car_entry_expenses_table || frm.doc.car_entry_expenses_table.length === 0)) {
			frm.trigger('fetch_default_expenses');
		}
	},
	
	driver_advance_amount: function(frm) {
		// Just validate the amount, creation will happen in after_save
		if (frm.doc.driver_advance_amount && frm.doc.driver_advance_amount < 0) {
			frappe.msgprint(__('مبلغ العهدة لا يمكن أن يكون سالباً'));
			frm.set_value('driver_advance_amount', 0);
		}
	},
	
	calculate_amount: function(frm) {
		// Call server method to calculate amount
		console.log('calculate_amount function called with:', {
			nolon: frm.doc.nolon,
			territory: frm.doc.territory,
			type: frm.doc.type
		});
		
		if ((frm._manual_nolon_amount || frm.doc.__ignore_price_list) && !frm._force_calculate_nolon_amount) {
			console.log('Manual nolon_amount detected; skipping automatic fetch.');
			return;
		}

		if (frm.doc.nolon && frm.doc.territory && frm.doc.type) {
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.calculate_amount_from_price_list',
				args: {
					doc_name: frm.doc.name || 'NEW',
					nolon: frm.doc.nolon,
					territory: frm.doc.territory,
					type: frm.doc.type
				},
				callback: function(r) {
					console.log('Server response for amount calculation:', r);
					if (r.message && r.message.amount !== undefined) {
						let currentAmount = parseFloat(frm.doc.nolon_amount) || 0;
						let newAmount = parseFloat(r.message.amount) || 0;
						
						// Set the auto freight price field
						if (r.message.auto_freight_price !== undefined) {
							frm.set_value('auto_freight_price', r.message.auto_freight_price);
						}
						
						// Prevent overwriting nolon_amount only if calculated amount would be 0.0
						if (newAmount === 0 && currentAmount > 0) {
							console.log('Preventing overwrite: calculated amount is 0.0, keeping current value:', currentAmount);
							frappe.show_alert(__('تم الاحتفاظ بالقيمة الحالية لمنع الكتابة فوقها بقيمة صفرية'), 3);
						} else if (currentAmount !== newAmount) {
							console.log('Setting nolon_amount to:', r.message.amount, '(was:', currentAmount, ')');
							set_nolon_amount_from_server(frm, r.message.amount, function() {
								// Recalculate total amount after nolon amount changes
								frm.trigger('calculate_expenses_amount');
								// Also calculate type-specific totals
								frm.trigger('calculate_type_specific_totals');
							});
						} else {
							console.log('Amount unchanged, keeping current value:', currentAmount);
						}
					} else {
						console.log('No amount returned from server or invalid response');
						frappe.show_alert(__('لم يتم العثور على سعر للنولون المحدد'), 3);
					}
				},
				error: function(r) {
					console.log('Error in amount calculation:', r);
					frappe.show_alert(__('خطأ في حساب مبلغ النولون'), 3);
				}
			});
		} else {
			console.log('Missing required fields for amount calculation');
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
			method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_automatic_driver_advance',
			args: {
				car_entry_name: frm.doc.name,
				driver: frm.doc.driver,
				amount: frm.doc.driver_advance_amount
			},
			callback: function(r) {
				if (r.message && r.message.payable_name) {
					frm.set_value('driver_advance_entry', r.message.payable_name);
					
					if (r.message.existing) {
						frappe.msgprint({
							title: __('موجود مسبقاً'),
							message: __('عهدة السائق موجودة مسبقاً: {0}', [r.message.payable_name]),
							indicator: 'blue'
						});
					} else {
						frappe.msgprint({
							title: __('تم بنجاح'),
							message: __('تم إنشاء عهدة السائق تلقائياً: {0}', [r.message.payable_name]),
							indicator: 'green'
						});
					}
					
					// Save the form to persist the driver_advance_entry field
					setTimeout(function() {
						frm.save();
					}, 100);
				}
			}
		});
	},
	
	after_save: function(frm) {
		// Calculate type-specific totals on every save
		frm.trigger('calculate_type_specific_totals');
		
		// REMOVED: Automatic expense payables creation to prevent save issues
		// Create driver advance after document is saved if conditions are met
		if (frm.doc.driver_advance_amount && frm.doc.driver && !frm.doc.driver_advance_entry && frm.doc.driver_advance_amount > 0) {
			// Use setTimeout to avoid interfering with the save process
			setTimeout(function() {
				// Double check that advance hasn't been created in the meantime
				if (!frm.doc.driver_advance_entry) {
					frm.trigger('create_automatic_driver_advance');
				}
			}, 100);
		}
		
		// Auto-create contractor/customer advance if amount provided and no advance exists
		if (!frm.doc.__islocal && !frm.doc.advance_entry && frm.doc.contractor_advance_amount && frm.doc.contractor_advance_amount > 0) {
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

			let args = {
				car_entry_name: frm.doc.name,
				type: frm.doc.type,
				cashbank: frm.doc.contractor_cashbank || 'العهده اليومية',
				amount: frm.doc.contractor_advance_amount
			};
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
						frm.set_value('advance_amount', frm.doc.contractor_advance_amount);
						frm.set_value('advance_entry', r.message.receivable_name);
						frappe.msgprint({
							title: __('تم بنجاح'),
							message: __('تم إنشاء العهدة بنجاح: {0}', [r.message.receivable_name]),
							indicator: 'green'
						});
						setTimeout(function() { frm.save(); }, 100);
					}
				}
			});
		}

		// Auto-create or update Car Expenses document on save
		if (!frm.doc.__islocal) {
			setTimeout(function() {
				frm.call({
					method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_car_expenses',
					args: { car_entry_name: frm.doc.name },
					callback: function(r) {
						if (r.message && r.message.car_expenses_name) {
							frm.set_value('car_expenses_entry', r.message.car_expenses_name);
							frappe.show_alert(__('تم تحديث/إنشاء مصروفات السيارة: {0}', [r.message.car_expenses_name]), 5);
						}
					}
				});
			}, 100);
		}
	},
	
	show_expense_payables_summary: function(frm) {
		// Get expense payables created for this car entry
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.get_expense_payables_summary',
			args: {
				car_entry_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message && r.message.payables && r.message.payables.length > 0) {
					let message = __('تم إنشاء المصروفات التالية:') + '<br><br>';
					r.message.payables.forEach(function(payable) {
						message += __('• {0}: {1}'.format(payable.expenses, payable.amount)) + '<br>';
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
					label: __('نقدي/بنك'),
					options: 'Cash and Banks',
					reqd: 1,
					default: 'العهده اليومية'
				},
				{
					fieldtype: 'Float',
					fieldname: 'amount',
					label: __('المبلغ'),
					reqd: 1
				}
			],
			primary_action_label: __('إنشاء'),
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
							// Update advance amount and advance entry fields
							frm.set_value('advance_amount', values.amount);
							frm.set_value('advance_entry', r.message.receivable_name);
							frappe.msgprint({
								title: __('تم بنجاح'),
								message: __('تم إنشاء العهدة بنجاح: {0}', [r.message.receivable_name]),
								indicator: 'green'
							});
							// Save the form to persist the changes
							setTimeout(function() {
								frm.save();
							}, 100);
						}
					}
				});
			}
		});
		
		d.show();
	},
	
	fetch_default_expenses: function(frm) {
		// Fetch default expenses from Car Entry Expenses based on type
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.fetch_default_expenses',
			args: {
				type: frm.doc.type || 'مقاول'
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
						let quantity = (expense.quantity === undefined || expense.quantity === null) ? 1 : expense.quantity;
						row.quantity = quantity;
						row.notes = expense.notes || '';
					});
					
					// Refresh the table
					frm.refresh_field('car_entry_expenses_table');
					
					// Calculate total expenses amount
					frm.trigger('calculate_expenses_amount');
				}
			}
		});
	},
	
	fetch_driver_expenses: function(frm) {
		// Fetch driver expenses from Car Entry Expenses driver_expenses_table
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.fetch_driver_expenses',
			callback: function(r) {
				if (r.message && r.message.expenses && r.message.expenses.length > 0) {
					// Clear existing driver expenses table
					frm.clear_table('driver_expenes_table');
					
					// Add fetched expenses to the table
					r.message.expenses.forEach(function(expense) {
						let row = frm.add_child('driver_expenes_table');
						row.expense = expense.expense;
						row.expense_amount = expense.expense_amount;
						row.notes = expense.notes;
					});
					
					// Refresh the table
					frm.refresh_field('driver_expenes_table');
					
					// Calculate total driver expenses
					calculate_total_driver_expenses(frm);
					
					frappe.msgprint({
						title: __('تم بنجاح'),
						message: __('تم جلب {0} مصروف سائق من الإعدادات'.format(r.message.expenses.length)),
						indicator: 'green'
					});
				} else {
					frappe.msgprint({
						title: __('لا توجد مصروفات'),
						message: __('لا توجد مصروفات سائق محددة في الإعدادات'),
						indicator: 'orange'
					});
				}
			}
		});
	},
	
	calculate_expenses_amount: function(frm) {
		// Calculate total expenses amount
		let total_expenses = 0;
		if (frm.doc.car_entry_expenses_table) {
			frm.doc.car_entry_expenses_table.forEach(function(row) {
				if (row.expense_amount) {
					total_expenses += parseFloat(row.expense_amount) || 0;
				}
			});
		}
		
		frm.set_value('expenses_amount', total_expenses);
		
		// Calculate type-specific totals based on type field
		frm.trigger('calculate_type_specific_totals');
	},
	
	calculate_type_specific_totals: function(frm) {
		let nolon_amount = parseFloat(frm.doc.nolon_amount) || 0;
		let expenses_amount = parseFloat(frm.doc.expenses_amount) || 0;
		let contractor_advance_amount = parseFloat(frm.doc.contractor_advance_amount) || 0;
		if (frm.doc.type === "مقاول") {
			// For contractor type: total_subcontractor_amount = (nolon_amount + expenses_amount) - contractor_advance_amount
			let total_subcontractor_amount = (nolon_amount + expenses_amount) - contractor_advance_amount;

			frm.set_value('total_subcontractor_amount', total_subcontractor_amount);
			frm.set_value('total_customer_amount', 0);
		} else {
			// Reset both fields if type is not set
			frm.set_value('total_customer_amount', 0);
			frm.set_value('total_subcontractor_amount', 0);
		}
	},
	
	create_contractor_payment: function(frm) {
		// Create contractor payment (receipt) from car entry
		if (!frm.doc.subcontractor) {
			frappe.msgprint(__('اختر المقاول أولاً'));
			return;
		}
		
		if (!frm.doc.total_subcontractor_amount || frm.doc.total_subcontractor_amount <= 0) {
			frappe.msgprint(__('لا يوجد مبلغ للدفع'));
			return;
		}

		// Create popup dialog for payment details
		let d = new frappe.ui.Dialog({
			title: __('إنشاء دفع للمقاول'),
			fields: [
				{
					fieldtype: 'Link',
					fieldname: 'cashbank',
					label: __('نقدي/بنك'),
					options: 'Cash and Banks',
					reqd: 1,
					default: 'العهده اليومية'
				},
				{
					fieldtype: 'Float',
					fieldname: 'amount',
					label: __('المبلغ'),
					reqd: 1,
					default: frm.doc.total_subcontractor_amount
				},
				{
					fieldtype: 'Text',
					fieldname: 'notes',
					label: __('ملاحظات'),
					default: `دفع من حركة السيارة ${frm.doc.name}`
				}
			],
			primary_action_label: __('إنشاء الدفع'),
			primary_action: function() {
				let values = d.get_values();
				if (!values) return;

	frm.call({
		method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_contractor_payment',
		args: {
			car_entry_name: frm.doc.name,
			subcontractor: frm.doc.subcontractor,
			cashbank: values.cashbank,
			amount: values.amount,
						notes: values.notes
		},
		callback: function(r) {
			if (r.message && r.message.receivable_name) {
							d.hide();
				frappe.msgprint({
					title: __('تم بنجاح'),
					message: __('تم إنشاء دفع المقاول: {0}', [r.message.receivable_name]),
					indicator: 'green'
				});
							// Refresh the form to show updated data
					frm.refresh();
			}
		}
	});
}
		});
		
		d.show();
	}
});

// Event handlers for car_entry_expenses_table
frappe.ui.form.on("Car Entry Expenses Table", {
	expense_amount: function(frm, cdt, cdn) {
		// Recalculate expenses amount when expense amount changes
		frm.trigger('calculate_expenses_amount');
		
		// Show warning if amount is changed and document is not new
		if (!frm.doc.__islocal) {
			frappe.show_alert(__('سيتم تحديث المصروف المرتبط عند الحفظ'), 3);
		}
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

// Create Car Expenses document from Car Entry
frappe.ui.form.on("Car Entry", {
	create_car_expenses_doc: function(frm) {
		if (frm.is_new()) {
			frappe.msgprint(__('احفظ المستند أولاً'));
			return;
		}
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_car_expenses',
			args: { car_entry_name: frm.doc.name },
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
	}
});
// Add the manual creation method
frappe.ui.form.on("Car Entry", {
	create_expense_payables_manually: function(frm) {
		// Manually trigger expense payables creation
		if (!frm.doc.car_entry_expenses_table || frm.doc.car_entry_expenses_table.length === 0) {
			frappe.msgprint(__('لا توجد مصروفات لإنشاؤها'));
			return;
		}
		
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.create_expense_payables_manually',
			args: {
				car_entry_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message && r.message.success) {
					frappe.msgprint({
						title: __('تم بنجاح'),
						message: __('تم إنشاء {0} مصروف بنجاح'.format(r.message.count)),
						indicator: 'green'
					});
					// Refresh the form to show updated data
					setTimeout(function() {
						frm.refresh();
					}, 100);
				}
			}
		});
	},
	
	clear_expense_payables: function(frm) {
		// Clear all expense payables for this car entry
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.car_entry.car_entry.clear_expense_payables',
			args: {
				car_entry_name: frm.doc.name
			},
			callback: function(r) {
				if (r.message && r.message.success) {
					frappe.msgprint({
						title: __('تم بنجاح'),
						message: __('تم مسح المصروفات بنجاح'),
						indicator: 'green'
					});
					// Refresh the form to show updated data
					setTimeout(function() {
						frm.refresh();
					}, 100);
				} else {
					frappe.show_alert(__('خطأ في مسح المصروفات'), 3);
				}
			}
		});
	}
});

// Driver Expenses Table event handlers
frappe.ui.form.on("Car Entry Driver Expenses Table", {
	expense_amount: function(frm, cdt, cdn) {
		calculate_total_driver_expenses(frm);
	},
	driver_expenes_table_remove: function(frm, cdt, cdn) {
		calculate_total_driver_expenses(frm);
	}
});

// Function to calculate total driver expenses
function calculate_total_driver_expenses(frm) {
	let total = 0;
	if (frm.doc.driver_expenes_table) {
		frm.doc.driver_expenes_table.forEach(function(row) {
			if (row.expense_amount) {
				total += flt(row.expense_amount);
			}
		});
	}
	frm.set_value('total_driver_expences', total);
}


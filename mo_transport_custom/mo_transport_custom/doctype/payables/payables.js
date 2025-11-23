// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.ui.form.on('Payables', {
	refresh: function(frm) {
		// Set default date to end of current month for new documents
		if (frm.is_new() && !frm.doc.date) {
			const today = new Date();
			const endOfMonth = new Date(today.getFullYear(), today.getMonth() + 1, 0);
			frm.set_value('date', frappe.datetime.obj_to_str(endOfMonth));
		}
		
		// Add custom buttons for commission settlement
		if (frm.doc.type === "قومسيون") {
			frm.add_custom_button(__('حساب تسوية القومسيون'), function() {
				frm.trigger('calculate_commission_settlement');
			}, __('Actions'));
			
			frm.add_custom_button(__('حساب تسوية الشهر الحالي'), function() {
				frm.trigger('calculate_monthly_commission_settlement');
			}, __('Actions'));
			
			frm.add_custom_button(__('إنشاء تسوية القومسيون'), function() {
				frm.trigger('create_commission_settlement');
			}, __('Actions'));
		}
		
		// Add button to calculate driver balance for any driver-related type
		if (frm.doc.type === "عهدة سائق" || frm.doc.type === "قومسيون") {
			frm.add_custom_button(__('حساب رصيد السائق'), function() {
				frm.trigger('calculate_driver_balance');
			}, __('Actions'));
		}
		
		// Set query filter for office expenses
		frm.set_query('office_expenses', function() {
			return {
				filters: [
					['Expenses', 'expense_type', '=', 'مصاريف مكتب']
				]
			};
		});
	},
	
	type: function(frm) {
		// Clear fields when type changes
		if (frm.doc.type !== "قومسيون") {
			frm.set_value('driver_balance', 0);
		}
		if (frm.doc.type !== "عهدة سائق" && frm.doc.type !== "قومسيون") {
			frm.set_value('driver', '');
			frm.set_value('driver_balance', 0);
		}
		if (frm.doc.type !== "وصل تحت حساب سيارة") {
			frm.set_value('car', '');
		}
	},
	
	driver: function(frm) {
		// Calculate driver balance when driver is selected
		if (frm.doc.driver && (frm.doc.type === "عهدة سائق" || frm.doc.type === "قومسيون")) {
			frm.trigger('calculate_driver_balance');
		}
		if (frm.doc.type === "قومسيون") {
			frm.trigger('calculate_monthly_commission_settlement');
		}
		// Check for duplicates when driver changes
		frm.trigger('check_duplicate_validation');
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
	
	date: function(frm) {
		// Recalculate driver balance when date changes for commission settlements
		if (frm.doc.type === "قومسيون" && frm.doc.driver && frm.doc.date) {
			frm.trigger('calculate_driver_balance');
		}
	},
	
	office_expenses: function(frm) {
		// Set query filter for office expenses
		frm.set_query('office_expenses', function() {
			return {
				filters: [
					['Expenses', 'expense_type', '=', 'مصاريف مكتب']
				]
			};
		});
	},
	
	
	amount: function(frm) {
		// Check for duplicates when amount changes
		frm.trigger('check_duplicate_validation');
	},
	
	driver: function(frm) {
		// Check for duplicates when driver changes
		frm.trigger('check_duplicate_validation');
	},
	
	check_duplicate_validation: function(frm) {
		// Check for duplicate payables if all required fields are present
		if (frm.doc.driver && frm.doc.amount && frm.doc.type && 
			frm.doc.reference_doctype && frm.doc.reference_name) {
			
			frm.call({
				method: 'mo_transport_custom.mo_transport_custom.doctype.payables.payables.check_duplicate_payable',
				args: {
					driver: frm.doc.driver,
					amount: frm.doc.amount,
					type: frm.doc.type,
					reference_doctype: frm.doc.reference_doctype,
					reference_name: frm.doc.reference_name,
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
	},
	
	calculate_driver_balance: function(frm) {
		if (!frm.doc.driver) {
			frappe.msgprint(__('يرجى تحديد السائق أولاً'));
			return;
		}
		
		// Use end of month if no date is specified
		let as_of_date = frm.doc.date;
		if (!as_of_date) {
			const today = new Date();
			const endOfMonth = new Date(today.getFullYear(), today.getMonth() + 1, 0);
			as_of_date = frappe.datetime.str_to_obj(endOfMonth);
		}
		
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.payables.payables.calculate_driver_commission_settlement',
			args: {
				driver: frm.doc.driver,
				settlement_date: as_of_date
			},
			callback: function(r) {
				if (r.message && !r.message.error) {
					const data = r.message;
					frm.set_value('driver_balance', data.settlement_amount);
					
					// Show detailed breakdown
					let message = `<h4>تفاصيل رصيد السائق ${frm.doc.driver}</h4>`;
					message += `<p><strong>إجمالي القومسيون:</strong> ${data.total_commission}</p>`;
					message += `<p><strong>إجمالي العهد:</strong> ${data.total_advances}</p>`;
					message += `<p><strong>إجمالي المصروفات:</strong> ${data.total_expenses}</p>`;
					message += `<p><strong>إجمالي التسويات السابقة:</strong> ${data.total_settlements || 0}</p>`;
					message += `<p><strong>الرصيد المتبقي:</strong> ${data.settlement_amount}</p>`;
					message += `<p><strong>عدد حركات السيارات:</strong> ${data.car_entries_count}</p>`;
					
					frappe.msgprint({
						title: __('تفاصيل رصيد السائق'),
						message: message,
						indicator: 'green'
					});
				} else {
					frappe.msgprint({
						title: __('خطأ'),
						message: r.message.error || __('حدث خطأ في حساب رصيد السائق'),
						indicator: 'red'
					});
				}
			},
			error: function(r) {
				frappe.msgprint({
					title: __('خطأ'),
					message: __('حدث خطأ في حساب رصيد السائق'),
					indicator: 'red'
				});
			}
		});
	},
	
	calculate_commission_settlement: function(frm) {
		if (!frm.doc.driver || !frm.doc.date) {
			frappe.msgprint(__('يرجى تحديد السائق والتاريخ أولاً'));
			return;
		}
		
		frm.call({
			method: 'mo_transport_custom.mo_transport_custom.doctype.payables.payables.calculate_driver_commission_settlement',
			args: {
				driver: frm.doc.driver,
				settlement_date: frm.doc.date
			},
			callback: function(r) {
				if (r.message && !r.message.error) {
					const data = r.message;
					
					// Set the calculated amount
					frm.set_value('amount', data.settlement_amount);
					frm.set_value('driver_balance', data.settlement_amount);
					
					// Show detailed breakdown
					let message = `<h4>تفاصيل تسوية القومسيون</h4>`;
					message += `<p><strong>السائق:</strong> ${frm.doc.driver}</p>`;
					message += `<p><strong>التاريخ:</strong> ${frm.doc.date}</p>`;
					message += `<p><strong>إجمالي القومسيون (15% من النولون):</strong> ${data.total_commission}</p>`;
					message += `<p><strong>إجمالي العهد المدفوعة:</strong> ${data.total_advances}</p>`;
					message += `<p><strong>إجمالي المصروفات:</strong> ${data.total_expenses}</p>`;
					message += `<p><strong>مبلغ التسوية:</strong> ${data.settlement_amount}</p>`;
					message += `<p><strong>عدد حركات السيارات:</strong> ${data.car_entries_count}</p>`;
					
					// Add commission details if available
					if (data.commission_details && data.commission_details.length > 0) {
						message += `<h5>تفاصيل القومسيون:</h5>`;
						message += `<table class="table table-bordered">`;
						message += `<thead><tr><th>حركة السيارة</th><th>النولون</th><th>القومسيون (15%)</th><th>التاريخ</th></tr></thead>`;
						message += `<tbody>`;
						data.commission_details.forEach(function(detail) {
							message += `<tr>`;
							message += `<td>${detail.car_entry}</td>`;
							message += `<td>${detail.nolon_amount}</td>`;
							message += `<td>${detail.commission}</td>`;
							message += `<td>${detail.date}</td>`;
							message += `</tr>`;
						});
						message += `</tbody></table>`;
					}
					
					frappe.msgprint({
						title: __('تفاصيل تسوية القومسيون'),
						message: message,
						indicator: 'green'
					});
				} else {
					frappe.msgprint({
						title: __('خطأ'),
						message: r.message.error || __('حدث خطأ في حساب تسوية القومسيون'),
						indicator: 'red'
					});
				}
			},
			error: function(r) {
				frappe.msgprint({
					title: __('خطأ'),
					message: __('حدث خطأ في حساب تسوية القومسيون'),
					indicator: 'red'
				});
			}
		});
	},
	
	create_commission_settlement: function(frm) {
		if (!frm.doc.driver || !frm.doc.date || !frm.doc.amount) {
			frappe.msgprint(__('يرجى تحديد السائق والتاريخ والمبلغ أولاً'));
			return;
		}
		
		// Confirm the action
		frappe.confirm(
			__('هل أنت متأكد من إنشاء تسوية قومسيون للسائق {0} بمبلغ {1}؟', [frm.doc.driver, frm.doc.amount]),
			function() {
				// User confirmed
				frm.call({
					method: 'mo_transport_custom.mo_transport_custom.doctype.payables.payables.create_commission_settlement_payable',
					args: {
						driver: frm.doc.driver,
						settlement_date: frm.doc.date,
						amount: frm.doc.amount
					},
					callback: function(r) {
						if (r.message && r.message.success) {
							frappe.msgprint({
								title: __('نجح'),
								message: r.message.message,
								indicator: 'green'
							});
							
							// Open the created payable
							if (r.message.payable_name) {
								frappe.set_route('Form', 'Payables', r.message.payable_name);
							}
						} else {
							frappe.msgprint({
								title: __('خطأ'),
								message: r.message.error || __('حدث خطأ في إنشاء تسوية القومسيون'),
								indicator: 'red'
							});
						}
					},
					error: function(r) {
						frappe.msgprint({
							title: __('خطأ'),
							message: __('حدث خطأ في إنشاء تسوية القومسيون'),
							indicator: 'red'
						});
					}
				});
			},
			function() {
				// User cancelled
				frappe.msgprint(__('تم إلغاء العملية'));
			}
		);
	},
	
	calculate_monthly_commission_settlement: function(frm) {
		if (!frm.doc.driver) {
			frappe.msgprint(__('يرجى تحديد السائق أولاً'));
			return;
		}
		
		// Get date range for current month
		const from_date = frappe.datetime.month_start();
		const to_date = frappe.datetime.month_end();
		
		// Get month name for display
		const today = new Date();
		const currentYear = today.getFullYear();
		const currentMonth = today.getMonth() + 1;
		const monthNames = [
			'يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
			'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'
		];
		const monthName = monthNames[currentMonth - 1];
		
		frappe.confirm(
			__('هل تريد حساب تسوية قومسيون من {0} إلى {1}؟', [from_date, to_date]),
			function() {
				// User confirmed - proceed with calculation
				frm.call({
					method: 'mo_transport_custom.mo_transport_custom.doctype.payables.payables.calculate_driver_commission_settlement_by_date_range',
					args: {
						driver: frm.doc.driver,
						from_date: from_date,
						to_date: to_date
					},
					callback: function(r) {
						if (r.message && !r.message.error) {
							const data = r.message;
							console.log(data);
							// Set the calculated amount and date to end of month
							frm.set_value('amount', data.settlement_amount);
							frm.set_value('date', to_date);
							frm.set_value('driver_balance', data.settlement_amount);
							
							// Show warning if settlement amount is zero or negative
							if (data.settlement_amount <= 0) {
								frappe.msgprint({
									title: __('تنبيه'),
									message: __('مبلغ التسوية صفر أو سالب. لا يمكن إنشاء تسوية قومسيون.'),
									indicator: 'orange'
								});
							}
							
							// Show detailed breakdown
							let message = `<h4>تفاصيل تسوية قومسيون الشهر الحالي</h4>`;
							message += `<p><strong>السائق:</strong> ${frm.doc.driver}</p>`;
							message += `<p><strong>الفترة:</strong> ${monthName} ${currentYear}</p>`;
							message += `<p><strong>من تاريخ:</strong> ${from_date}</p>`;
							message += `<p><strong>إلى تاريخ:</strong> ${to_date}</p>`;
							message += `<p><strong>إجمالي القومسيون (15% من النولون):</strong> ${data.total_commission}</p>`;
							message += `<p><strong>إجمالي العهد المدفوعة:</strong> ${data.total_advances}</p>`;
							message += `<p><strong>إجمالي المصروفات:</strong> ${data.total_expenses}</p>`;
							message += `<p><strong>إجمالي التسويات السابقة:</strong> ${data.total_settlements || 0}</p>`;
							message += `<p><strong>مبلغ التسوية:</strong> ${data.settlement_amount}</p>`;
							message += `<p><strong>عدد حركات السيارات:</strong> ${data.car_entries_count}</p>`;
							
							// Add commission details if available
							if (data.commission_details && data.commission_details.length > 0) {
								message += `<h5>تفاصيل القومسيون:</h5>`;
								message += `<table class="table table-bordered">`;
								message += `<thead><tr><th>حركة السيارة</th><th>النولون</th><th>القومسيون (15%)</th><th>التاريخ</th></tr></thead>`;
								message += `<tbody>`;
								data.commission_details.forEach(function(detail) {
									message += `<tr>`;
									message += `<td>${detail.car_entry}</td>`;
									message += `<td>${detail.nolon_amount}</td>`;
									message += `<td>${detail.commission}</td>`;
									message += `<td>${detail.date}</td>`;
									message += `</tr>`;
								});
								message += `</tbody></table>`;
							}
							
							frappe.msgprint({
								title: __('تفاصيل تسوية قومسيون الشهر الحالي'),
								message: message,
								indicator: 'green'
							});
						} else {
							frappe.msgprint({
								title: __('خطأ'),
								message: r.message.error || __('حدث خطأ في حساب تسوية قومسيون الشهر الحالي'),
								indicator: 'red'
							});
						}
					},
					error: function(r) {
						frappe.msgprint({
							title: __('خطأ'),
							message: __('حدث خطأ في حساب تسوية قومسيون الشهر الحالي'),
							indicator: 'red'
						});
					}
				});
			},
			function() {
				// User cancelled
				frappe.msgprint(__('تم إلغاء العملية'));
			}
		);
	}
});

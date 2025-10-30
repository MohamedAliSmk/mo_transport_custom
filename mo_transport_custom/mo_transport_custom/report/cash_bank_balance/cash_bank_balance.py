# -*- coding: utf-8 -*-
import frappe
from frappe import _, _dict
from frappe.utils import getdate
from collections import OrderedDict
import copy

def execute(filters=None):
	"""
	Script Report to show Cash and Bank transactions with running balances.
	Shows all transactions in rows similar to General Ledger.
	"""
	
	if not filters:
		return [], []

	validate_filters(filters)
	
	columns = get_columns(filters)
	data = get_data(filters)
	
	return columns, data

def validate_filters(filters):
	"""Validate report filters"""
	filters["group_by"] = "تجميع حسب الخزنة والبنوك"
	
	if not filters.get("from_date") and not filters.get("to_date"):
		frappe.throw(_("{0} و {1} إلزاميان").format(
			frappe.bold(_("من تاريخ")), frappe.bold(_("إلى تاريخ"))
		))
	
	if filters.from_date > filters.to_date:
		frappe.throw(_("من تاريخ يجب أن يكون قبل إلى تاريخ"))

def get_columns(filters):
	"""Define report columns"""
	columns = [
		{
			"label": _("تاريخ الإدخال"),
			"fieldname": "posting_date",
			"fieldtype": "Date",
			"width": 150
		},
		{
			"label": _("نوع المعاملة"),
			"fieldname": "transaction_type",
			"fieldtype": "Data",
			"width": 120
		},
		{
			"label": _("نوع المستند"),
			"fieldname": "voucher_type",
			"fieldtype": "Data",
			"width": 120
		},
		{
			"label": _("رقم المستند"),
			"fieldname": "voucher_no",
			"fieldtype": "Data",
			"width": 150
		},
		{
			"label": _("الخزنة والبنوك"),
			"fieldname": "cash_bank",
			"fieldtype": "Link",
			"options": "Cash and Banks",
			"width": 160
		},
		{
			"label": _("حركة السيارة"),
			"fieldname": "car_entry",
			"fieldtype": "Link",
			"options": "Car Entry",
			"width": 150
		},
		{
			"label": _("الوصف"),
			"fieldname": "description",
			"fieldtype": "Data",
			"width": 300
		},
		{
			"label": _("دواخل"),
			"fieldname": "in_amount",
			"fieldtype": "Currency",
			"width": 170
		},
		{
			"label": _("خوارج"),
			"fieldname": "out_amount",
			"fieldtype": "Currency",
			"width": 170
		},
		{
			"label": _("المتبقي"),
			"fieldname": "balance",
			"fieldtype": "Currency",
			"width": 170
		}
	]
	
	return columns

def get_data(filters):
	"""Get data for the report with running balances"""
	
	# Get all transactions
	transactions = get_all_transactions(filters)
	
	# Group transactions by cash/bank if needed
	if filters.get("group_by") == "تجميع حسب الخزنة والبنوك":
		data = get_grouped_data(transactions, filters)
	else:
		data = get_ungrouped_data(transactions, filters)
	
	# Calculate running balances
	data = calculate_running_balances(data)
	
	return data

def get_all_transactions(filters):
	"""Get all transactions from the three sources"""
	transactions = []
	
	# Get transaction type filter
	transaction_type = filters.get("transaction_type")
	
	# Get Receivables transactions (only if no specific transaction type or if "دواخل" is selected)
	if not transaction_type or transaction_type == "دواخل":
		receivables = get_receivables_transactions(filters)
		transactions.extend(receivables)
	
	# Get Payables transactions (only if no specific transaction type or if "خوارج" is selected)
	if not transaction_type or transaction_type == "خوارج":
		payables = get_payables_transactions(filters)
		transactions.extend(payables)
	
	# Get Cash Transfer transactions (only if no specific transaction type or if "تحويل نقدي" is selected)
	if not transaction_type or transaction_type == "تحويل نقدي":
		transfers = get_cash_transfer_transactions(filters)
		transactions.extend(transfers)
	
	# Sort by date and creation time
	transactions.sort(key=lambda x: (x.get("posting_date"), x.get("creation")))
	
	return transactions

def get_receivables_transactions(filters):
	"""Get receivables transactions"""
	conditions = get_receivables_conditions(filters)
	
	receivables = frappe.db.sql("""
		SELECT 
			name as voucher_no,
			'مقبوضات' as voucher_type,
			type as transaction_type,
			date as posting_date,
			cashbank as cash_bank,
			COALESCE(reference_name, '') as car_entry,
			amount as in_amount,
			0 as out_amount,
			creation,
			CONCAT(type, ' - ', COALESCE(customer, subcontractor, '')) as description
		FROM `tabReceivables`
		WHERE 1 = 1 {conditions}
	""".format(conditions=conditions), filters, as_dict=1)
	
	return receivables

def get_payables_transactions(filters):
	"""Get payables transactions"""
	conditions = get_payables_conditions(filters)
	
	payables = frappe.db.sql("""
		SELECT 
			name as voucher_no,
			'مدفوعات' as voucher_type,
			type as transaction_type,
			date as posting_date,
			cashbank as cash_bank,
			COALESCE(reference_name, '') as car_entry,
			0 as in_amount,
			amount as out_amount,
			creation,
			CONCAT(type, ' - ', COALESCE(driver, subcontractor, expenses, '')) as description
		FROM `tabPayables`
		WHERE 1 = 1 {conditions}
	""".format(conditions=conditions), filters, as_dict=1)
	
	return payables

def get_cash_transfer_transactions(filters):
	"""Get cash transfer transactions"""
	conditions = get_transfer_conditions(filters)
	
	transfers = frappe.db.sql("""
		SELECT 
			name as voucher_no,
			'تحويل نقدي' as voucher_type,
			'تحويل نقدي' as transaction_type,
			date as posting_date,
			`from` as cash_bank,
			'' as car_entry,
			0 as in_amount,
			amount as out_amount,
			creation,
			CONCAT('تحويل إلى ', `to`) as description
		FROM `tabCash Transfer`
		WHERE 1 = 1 {conditions}
		
		UNION ALL
		
		SELECT 
			name as voucher_no,
			'تحويل نقدي' as voucher_type,
			'تحويل نقدي' as transaction_type,
			date as posting_date,
			`to` as cash_bank,
			'' as car_entry,
			amount as in_amount,
			0 as out_amount,
			creation,
			CONCAT('تحويل من ', `from`) as description
		FROM `tabCash Transfer`
		WHERE 1 = 1 {conditions}
	""".format(conditions=conditions), filters, as_dict=1)
	
	return transfers

def get_receivables_conditions(filters):
	"""Get conditions for receivables query"""
	conditions = []
	
	if filters.get("cash_bank"):
		conditions.append("AND cashbank = %(cash_bank)s")
	
	if filters.get("from_date"):
		conditions.append("AND date >= %(from_date)s")
	
	if filters.get("to_date"):
		conditions.append("AND date <= %(to_date)s")
	
	return " ".join(conditions)

def get_payables_conditions(filters):
	"""Get conditions for payables query"""
	conditions = []
	
	if filters.get("cash_bank"):
		conditions.append("AND cashbank = %(cash_bank)s")
	
	if filters.get("from_date"):
		conditions.append("AND date >= %(from_date)s")
	
	if filters.get("to_date"):
		conditions.append("AND date <= %(to_date)s")
	
	return " ".join(conditions)

def get_transfer_conditions(filters):
	"""Get conditions for cash transfer query"""
	conditions = []
	
	if filters.get("cash_bank"):
		conditions.append("AND (`from` = %(cash_bank)s OR `to` = %(cash_bank)s)")
	
	if filters.get("from_date"):
		conditions.append("AND date >= %(from_date)s")
	
	if filters.get("to_date"):
		conditions.append("AND date <= %(to_date)s")
	
	return " ".join(conditions)

def get_grouped_data(transactions, filters):
	"""Group transactions by cash/bank"""
	data = []
	
	# Group transactions by cash/bank
	grouped = OrderedDict()
	for trans in transactions:
		cash_bank = trans.get("cash_bank")
		if cash_bank not in grouped:
			grouped[cash_bank] = []
		grouped[cash_bank].append(trans)
	
	# Add opening balance row for each cash/bank
	for cash_bank, trans_list in grouped.items():
		# Add opening balance row
		data.append({
			"posting_date": None,
			"cash_bank": cash_bank,
			"transaction_type": "رصيد افتتاحي",
			"voucher_type": "رصيد افتتاحي",
			"voucher_no": "",
			"car_entry": "",
			"description": "رصيد افتتاحي",
			"in_amount": 0,
			"out_amount": 0,
			"balance": 0,
			"is_opening": True
		})
		
		# Add transactions
		data.extend(trans_list)
		
		# Add separator
		data.append({
			"posting_date": None,
			"cash_bank": "",
			"transaction_type": "",
			"voucher_type": "",
			"voucher_no": "",
			"car_entry": "",
			"description": "",
			"in_amount": None,
			"out_amount": None,
			"balance": None,
			"is_separator": True
		})
	
	return data

def get_ungrouped_data(transactions, filters):
	"""Return transactions without grouping"""
	data = []
	
	# Add opening balance row
	data.append({
		"posting_date": None,
		"cash_bank": "جميع الخزائن والبنوك",
		"transaction_type": "رصيد افتتاحي",
		"voucher_type": "رصيد افتتاحي",
		"voucher_no": "",
		"car_entry": "",
		"description": "رصيد افتتاحي",
		"in_amount": 0,
		"out_amount": 0,
		"balance": 0,
		"is_opening": True
	})
	
	# Add transactions
	data.extend(transactions)
	
	return data

def calculate_running_balances(data):
	"""Calculate running balances for the data"""
	balance = 0.0
	total_in = 0.0
	total_out = 0.0
	
	for row in data:
		if row.get("is_opening"):
			balance = 0.0  # Reset balance for opening
		elif row.get("is_separator"):
			continue  # Skip separators
		else:
			# Calculate running balance
			in_amount = row.get("in_amount", 0) or 0
			out_amount = row.get("out_amount", 0) or 0
			balance += in_amount - out_amount
			
			# Accumulate totals for final summary
			total_in += in_amount
			total_out += out_amount
		
		row["balance"] = balance
	
	# Add total row at the end
	if data:
		data.append({
			"posting_date": None,
			"cash_bank": "",
			"transaction_type": "إجمالي",
			"voucher_type": "إجمالي",
			"voucher_no": "",
			"car_entry": "",
			"description": "إجمالي",
			"in_amount": total_in,
			"out_amount": total_out,
			"balance": total_in - total_out,
			"is_total": True
		})
	
	return data

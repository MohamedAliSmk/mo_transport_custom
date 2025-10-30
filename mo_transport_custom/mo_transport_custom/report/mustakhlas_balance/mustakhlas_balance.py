# -*- coding: utf-8 -*-
import frappe
from frappe import _, _dict
from frappe.utils import getdate
from collections import OrderedDict
import copy

def execute(filters=None):
	"""
	Script Report to show Mustakhlas (مستخلص) transactions balance.
	Shows positive transactions from Car Entry and negative transactions from Receivables.
	"""
	
	if not filters:
		return [], []

	validate_filters(filters)
	
	columns = get_columns(filters)
	data = get_data(filters)
	
	return columns, data

def validate_filters(filters):
	"""Validate report filters"""
	if not filters.get("from_date") and not filters.get("to_date"):
		frappe.throw(_("{0} و {1} إلزاميان").format(
			frappe.bold(_("من تاريخ")), frappe.bold(_("إلى تاريخ"))
		))
	
	if filters.from_date > filters.to_date:
		frappe.throw(_("تاريخ البداية يجب أن يكون قبل تاريخ النهاية"))

def get_columns(filters):
	"""Define report columns matching Excel format"""
	columns = [
		# {
		# 	"label": _("م"),
		# 	"fieldname": "serial_number",
		# 	"fieldtype": "Int",
		# 	"width": 50
		# },
		{
			"label": _("رقم الشهاده"),
			"fieldname": "certificate_number",
			"fieldtype": "Data",
			"width": 120
		},
		{
			"label": _("B / L"),
			"fieldname": "bill_of_lading",
			"fieldtype": "Data",
			"width": 150
		},
		{
			"label": _("تاريخ النقل"),
			"fieldname": "transfer_date",
			"fieldtype": "Date",
			"width": 120
		},
		{
			"label": _("عدد الحاويات"),
			"fieldname": "container_count",
			"fieldtype": "Int",
			"width": 100
		},
		{
			"label": _("سعر الوحدة"),
			"fieldname": "unit_price",
			"fieldtype": "Currency",
			"width": 120
		},
		{
			"label": _("قيمة النقل"),
			"fieldname": "transfer_value",
			"fieldtype": "Currency",
			"width": 120
		},
		{
			"label": _("قيمة الايصالات"),
			"fieldname": "receipts_value",
			"fieldtype": "Currency",
			"width": 130
		},
		{
			"label": _("الإجمالي"),
			"fieldname": "total_amount",
			"fieldtype": "Currency",
			"width": 120
		},
		{
			"label": _("قيمة دفعات الفواتير"),
			"fieldname": "invoice_payment_value",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("الدفعات المستلمة"),
			"fieldname": "received_payments",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("الباقي"),
			"fieldname": "remaining_balance",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("ملاحظات"),
			"fieldname": "notes",
			"fieldtype": "Data",
			"width": 200
		}
	]
	
	return columns

def get_data(filters):
	"""Get data for the report matching Excel format"""
	
	# Get all receipt invoices
	receipt_invoices = get_receipt_invoice_transactions(filters)
	
	# Process data
	data = process_receipt_invoice_data(receipt_invoices, filters)
	
	# Add summary and total rows
	data = add_summary_totals(data)
	
	return data


def get_receipt_invoice_transactions(filters):
	"""Get Receipt Invoice transactions"""
	conditions = get_receipt_invoice_conditions(filters)
	
	receipt_invoices = frappe.db.sql("""
		SELECT 
			certificate_no as certificate_number,
			policy_no as bill_of_lading,
			date as transfer_date,
			1 as container_count,
			nolon_amount as unit_price,
			nolon_amount as transfer_value,
			total_expenses as receipts_value,
			total_amount as total_amount,
			total_amount as invoice_payment_value,
			mostakhles as customer,
			company_name,
			CONCAT('يوم ', DATE_FORMAT(date, '%%d/%%m'), ' علي حساب الشركه') as notes
		FROM `tabReceipt Invoice`
		WHERE 1=1 {conditions}
		ORDER BY date, name
	""".format(conditions=conditions), filters, as_dict=1)
	
	return receipt_invoices


def process_receipt_invoice_data(receipt_invoices, filters):
	"""Process receipt invoice data and get received payments"""
	data = []
	
	for invoice in receipt_invoices:
		# Get received payments for this invoice
		received_payments = get_received_payments_for_invoice(invoice.get("customer"), invoice.get("transfer_date"))
		
		# Calculate remaining balance
		total_amount = invoice.get("total_amount", 0) or 0
		received = received_payments or 0
		remaining_balance = total_amount - received
		
		row = {
			"certificate_number": invoice.get("certificate_number"),
			"bill_of_lading": invoice.get("bill_of_lading"),
			"transfer_date": invoice.get("transfer_date"),
			"container_count": invoice.get("container_count", 0),
			"unit_price": invoice.get("unit_price", 0),
			"transfer_value": invoice.get("transfer_value", 0),
			"receipts_value": invoice.get("receipts_value", 0),
			"total_amount": total_amount,
			"invoice_payment_value": invoice.get("invoice_payment_value", 0),
			"received_payments": received,
			"remaining_balance": remaining_balance,
			"notes": invoice.get("notes")
		}
		data.append(row)
	
	return data

def get_received_payments_for_invoice(customer, invoice_date):
	"""Get total received payments for a specific customer and date range"""
	if not customer:
		return 0
	
	# Get receivables with type 'مقبوضات مستخلص' for this customer
	received_payments = frappe.db.sql("""
		SELECT SUM(amount) as total_received
		FROM `tabReceivables`
		WHERE type = 'مقبوضات مستخلص'
		AND customer = %s
		AND date <= %s
	""", (customer, invoice_date), as_dict=1)
	
	if received_payments and received_payments[0].get("total_received") is not None:
		return received_payments[0].get("total_received", 0)
	else:
		return 0

def add_summary_totals(data):
	"""Add summary row with totals and remaining balance"""
	if not data:
		return data
	
	# Calculate totals
	total_received_payments = sum(row.get("received_payments", 0) for row in data)
	total_invoice_payment_value = sum(row.get("invoice_payment_value", 0) for row in data)
	total_amount = sum(row.get("total_amount", 0) for row in data)
	total_remaining_balance = sum(row.get("remaining_balance", 0) for row in data)
	total_remaining = total_invoice_payment_value - total_received_payments
	
	# Add summary row
	summary_row = {
		"certificate_number": "",
		"bill_of_lading": "",
		"transfer_date": None,
		"container_count": None,
		"unit_price": None,
		"transfer_value": None,
		"receipts_value": None,
		"total_amount": total_amount,
		"invoice_payment_value": total_invoice_payment_value,
		"received_payments": total_received_payments,
		"remaining_balance": total_remaining_balance,
		"notes": "",
		"is_summary": True
	}
	data.append(summary_row)
	
	# Add remaining balance row
	remaining_row = {
		"certificate_number": "",
		"bill_of_lading": "",
		"transfer_date": None,
		"container_count": None,
		"unit_price": None,
		"transfer_value": None,
		"receipts_value": None,
		"total_amount": total_remaining,
		"invoice_payment_value": None,
		"received_payments": None,
		"remaining_balance": total_remaining,
		"notes": _("إجمالي المتبقى"),
		"is_remaining": True
	}
	data.append(remaining_row)
	
	return data

def get_receipt_invoice_conditions(filters):
	"""Get conditions for Receipt Invoice query"""
	conditions = []
	
	if filters.get("customer"):
		conditions.append("AND mostakhles = %(customer)s")
	
	if filters.get("from_date"):
		conditions.append("AND date >= %(from_date)s")
	
	if filters.get("to_date"):
		conditions.append("AND date <= %(to_date)s")
	
	return " ".join(conditions)



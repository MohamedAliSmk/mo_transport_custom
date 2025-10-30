# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt


class ReceiptInvoice(Document):
	pass


@frappe.whitelist()
def fetch_customer_expenses_from_car_entry_expenses():
	"""Fetch customer_expenses_table from Car Entry Expenses and return the expenses"""
	try:
		# Get the Car Entry Expenses document (it's a single document)
		car_entry_expenses_doc = frappe.get_doc("Car Entry Expenses")
		
		expenses = []
		
		# Get expenses from customer_expenses_table
		if car_entry_expenses_doc.customer_expenses_table:
			for row in car_entry_expenses_doc.customer_expenses_table:
				expenses.append({
					"expense": row.expense,
					"quantity": row.quantity if hasattr(row, 'quantity') else 1,
					"expense_amount": row.expense_amount,
					"notes": row.notes
				})
		
		return {"expenses": expenses}
		
	except Exception as e:
		frappe.log_error(f"Error fetching customer expenses from Car Entry Expenses: {str(e)}")
		return {"expenses": []}


@frappe.whitelist()
def create_payment_and_receivable(receipt_invoice_name, amount, customer, date, policy_no=None, certificate_no=None, company_name=None):
	"""Create a receivable entry with type 'مقبوضات مستخلص' from Receipt Invoice"""
	try:
		# Validate inputs
		if not receipt_invoice_name:
			frappe.throw("Receipt Invoice name is required")
		
		amount = flt(amount)
		if not amount or amount <= 0:
			frappe.throw("Amount must be greater than zero")
		
		if not customer:
			frappe.throw("Customer is required")
		
		# Check if a receivable already exists for this receipt invoice
		existing_receivable = frappe.get_all(
			"Receivables",
			filters={
				"type": "مقبوضات مستخلص",
				"customer": customer,
				"amount": amount,
				"date": date
			},
			fields=["name"]
		)
		
		if existing_receivable:
			return {
				"success": True,
				"receivable_name": existing_receivable[0].name,
				"message": "Receivable already exists"
			}
		
		# Create new receivable entry
		receivable = frappe.new_doc("Receivables")
		receivable.date = date
		receivable.type = "مقبوضات مستخلص"
		receivable.amount = amount
		receivable.company_name = customer
		receivable.reference_doctype = "Receipt Invoice"
		receivable.reference_name = receipt_invoice_name
		
		# Set default cashbank if not specified
		receivable.cashbank = "العهده اليومية"
		
		receivable.insert()
		receivable.submit()
		
		frappe.msgprint(
			f"تم إنشاء قيد مقبوضات مستخلص: {receivable.name}",
			indicator="green",
			alert=True
		)
		
		return {
			"success": True,
			"receivable_name": receivable.name,
			"message": "Receivable created successfully"
		}
		
	except Exception as e:
		frappe.log_error(f"Error creating receivable from Receipt Invoice {receipt_invoice_name}: {str(e)}")
		return {
			"success": False,
			"error": str(e)
		}

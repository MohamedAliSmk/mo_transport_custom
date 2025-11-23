# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe.exceptions import ValidationError
from frappe.model.document import Document
from frappe.utils import flt


class ReceiptInvoice(Document):
	def validate(self):
		self.calculate_paid_and_outstanding_amount()
	
	def on_update(self):
		self.calculate_paid_and_outstanding_amount()
	
	def calculate_paid_and_outstanding_amount(self):
		"""Calculate total paid amount and outstanding amount"""
		# Calculate total paid amount from Receivables
		paid_amount = 0
		if self.name:
			receivables = frappe.get_all(
				"Receivables",
				filters={
					"reference_doctype": "Receipt Invoice",
					"reference_name": self.name
				},
				fields=["amount"]
			)
			
			for receivable in receivables:
				paid_amount += flt(receivable.amount)
		
		self.paid_amount = paid_amount
		
		# Calculate outstanding amount
		total_amount = flt(self.total_amount)
		self.outstanding_amount = total_amount - paid_amount


@frappe.whitelist()
def fetch_customer_expenses_from_car_entry_expenses():
	"""Fetch customer_expenses_table from Car Entry Expenses and return the expenses"""
	try:
		# Get the Car Entry Expenses document (it's a single document)
		car_entry_expenses_doc = frappe.get_doc("Car Entry Expenses")
		
		expenses = []
		
		# Get expenses from customer_expenses_table
		if car_entry_expenses_doc.customer_expenses_table:
			# Sort by idx to maintain the same order as in the doctype
			sorted_rows = sorted(
				car_entry_expenses_doc.customer_expenses_table,
				key=lambda x: x.idx or 0
			)
			
			for row in sorted_rows:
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
		
		# Check if the payment amount exceeds the outstanding amount
		receipt_invoice = frappe.get_doc("Receipt Invoice", receipt_invoice_name)
		receipt_invoice.reload()
		outstanding = flt(receipt_invoice.total_amount) - flt(receipt_invoice.paid_amount)
		
		if amount > outstanding:
			frappe.msgprint(
				f"المبلغ المدخل ({amount}) أكبر من المبلغ المتبقي ({outstanding}). سيتم إنشاء الدفع بالمبلغ المدخل.",
				indicator="orange",
				alert=True
			)
		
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
		
		# Update the receipt invoice to recalculate outstanding amount
		receipt_invoice = frappe.get_doc("Receipt Invoice", receipt_invoice_name)
		receipt_invoice.calculate_paid_and_outstanding_amount()
		frappe.db.set_value(
			"Receipt Invoice",
			receipt_invoice.name,
			{
				"paid_amount": receipt_invoice.paid_amount,
				"outstanding_amount": receipt_invoice.outstanding_amount,
			},
			update_modified=False,
		)

		return {
			"success": True,
			"receivable_name": receivable.name,
			"paid_amount": receipt_invoice.paid_amount,
			"outstanding_amount": receipt_invoice.outstanding_amount,
		}
		
	except ValidationError as e:
		error_message = f"Validation error creating receivable from Receipt Invoice {receipt_invoice_name}: {str(e)}"
		frappe.log_error(message=error_message, title="Receipt Invoice Receivable Error")
		return {
			"success": False,
			"error": str(e),
		}
	except Exception as e:
		error_message = f"Error creating receivable from Receipt Invoice {receipt_invoice_name}: {str(e)}"
		frappe.log_error(message=error_message, title="Receipt Invoice Receivable Error")
		return {
			"success": False,
			"error": f"Error creating receivable: {str(e)}",
		}


@frappe.whitelist()
def update_outstanding_amount(receipt_invoice_name):
	"""Update the outstanding amount for a receipt invoice"""
	try:
		if not receipt_invoice_name:
			return {"success": False, "error": "Receipt Invoice name is required"}
		
		receipt_invoice = frappe.get_doc("Receipt Invoice", receipt_invoice_name)
		receipt_invoice.calculate_paid_and_outstanding_amount()
		frappe.db.set_value(
			"Receipt Invoice",
			receipt_invoice_name,
			{
				"paid_amount": receipt_invoice.paid_amount,
				"outstanding_amount": receipt_invoice.outstanding_amount
			},
			update_modified=False
		)
		
		return {
			"success": True,
			"paid_amount": receipt_invoice.paid_amount,
			"outstanding_amount": receipt_invoice.outstanding_amount
		}
	except Exception as e:
		frappe.log_error(f"Error updating outstanding amount for Receipt Invoice {receipt_invoice_name}: {str(e)}")
		return {
			"success": False,
			"error": str(e)
		}

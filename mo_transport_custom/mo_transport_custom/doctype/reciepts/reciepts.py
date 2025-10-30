# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class Reciepts(Document):
	pass


@frappe.whitelist()
def get_user_full_name():
	"""Get the full name of the current user"""
	user = frappe.get_doc("User", frappe.session.user)
	return user.full_name


@frappe.whitelist()
def create_receipt_invoice(reciepts_doc):
	"""Create a Receipt Invoice record from Reciepts document"""
	try:
		# Get the Reciepts document
		reciepts = frappe.get_doc("Reciepts", reciepts_doc)
		
		# Create new Receipt Invoice document
		receipt_invoice = frappe.new_doc("Receipt Invoice")
		
		# Map fields from Reciepts to Receipt Invoice
		# receipt_invoice.date = reciepts.date
		receipt_invoice.employee = reciepts.employee
		receipt_invoice.created_by = frappe.session.user
		receipt_invoice.agency = reciepts.agency
		receipt_invoice.container_no = reciepts.container_no
		receipt_invoice.policy_no = reciepts.policy_no
		receipt_invoice.certificate_no = reciepts.certificate_no
		receipt_invoice.mostakhles = reciepts.mostakhles
		receipt_invoice.mediator_name = reciepts.mediator_name
		receipt_invoice.company_name = reciepts.company_name
		
		# Copy attachments if they exist
		if reciepts.attachments:
			for attachment in reciepts.attachments:
				new_attachment = receipt_invoice.append("attachments")
				new_attachment.attach_eynf = attachment.attach_eynf
		
		# Fetch customer expenses from Car Entry Expenses Table
		try:
			car_entry_expenses_doc = frappe.db.get_all("Car Entry Expenses Table", filters={"parent": "Car Entry Expenses", "parenttype": "Car Entry Expenses", "parentfield": "customer_expenses_table"}, fields=["expense", "expense_amount", "notes"])
			if car_entry_expenses_doc:
				for expense_row in car_entry_expenses_doc:
					new_expense = receipt_invoice.append("mustakhlas_expenses")
					new_expense.expense = expense_row.expense
					new_expense.expense_amount = expense_row.expense_amount
					new_expense.notes = expense_row.notes or ""
		except Exception as e:
			frappe.log_error(f"Error fetching customer expenses for Receipt Invoice: {str(e)}")
		# Save the document
		receipt_invoice.insert()
		
		# Return the created document
		return receipt_invoice
		
	except Exception as e:
		frappe.log_error(f"Error creating Receipt Invoice from Reciepts {reciepts_doc}: {str(e)}")
		frappe.throw(f"Failed to create Receipt Invoice: {str(e)}")

# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt
from frappe.model.document import Document


class CarExpenses(Document):
	def validate(self):
		"""Validate and calculate total driver expenses"""
		try:
			# Calculate total driver expenses
			self.calculate_total_driver_expenses()
			
			# Validate expense amounts
			self.validate_expense_amounts()
				
		except Exception as e:
			frappe.log_error(f"Error in validate for Car Expenses {self.name}: {str(e)}")
			raise
	
	def calculate_total_driver_expenses(self):
		"""Calculate total driver expenses from driver_expenes_table"""
		total = 0
		if self.driver_expenes_table:
			for row in self.driver_expenes_table:
				if row.expense_amount:
					total += flt(row.expense_amount)
		self.total_driver_expences = total
	
	def validate_expense_amounts(self):
		"""Validate expense amounts in the expenses table"""
		if not self.driver_expenes_table:
			return
		
		for i, expense_row in enumerate(self.driver_expenes_table):
			if expense_row.expense_amount:
				try:
					amount = float(expense_row.expense_amount)
					if amount < 0:
						frappe.throw(f"مبلغ المصروف في الصف {i+1} لا يمكن أن يكون سالباً")
				except (ValueError, TypeError):
					frappe.throw(f"مبلغ المصروف في الصف {i+1} يجب أن يكون رقماً صحيحاً")

@frappe.whitelist()
def get_driver_expenses():
	"""Fetch driver expenses from Car Entry Expenses doctype"""
	try:
		# Get the Car Entry Expenses single doctype
		driver_expenses_table = frappe.db.get_all(
			"Car Entry Expenses Table",
			filters={"parent": "Car Entry Expenses", "parentfield": "driver_expenses_table"},
			fields=["expense", "expense_amount", "notes"]
		)
		
		driver_expenses = []
		if driver_expenses_table:
			for expense in driver_expenses_table:
				driver_expenses.append({
					"expense": expense.expense,
					"expense_amount": expense.expense_amount,
					"notes": expense.notes
				})
		
		return {
			"status": "success",
			"driver_expenses": driver_expenses
		}
		
	except Exception as e:
		frappe.log_error(f"Error fetching driver expenses: {str(e)}")
		return {
			"status": "error",
			"message": str(e)
		}

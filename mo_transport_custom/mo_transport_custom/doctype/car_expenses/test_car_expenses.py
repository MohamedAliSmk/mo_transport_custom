# Copyright (c) 2025, Mo Transport Custom and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase


class TestCarExpenses(FrappeTestCase):
	def test_calculate_total_driver_expenses(self):
		"""Test calculation of total driver expenses"""
		# Create a Car Expenses document
		car_expenses = frappe.new_doc("Car Expenses")
		car_expenses.date = "2025-01-01"
		car_expenses.type = "مقاول"
		car_expenses.driver = "Test Driver"
		car_expenses.car = "Test Car"
		car_expenses.nolon = "Test Nolon"
		car_expenses.territory = "Test Territory"
		
		# Add some driver expenses
		car_expenses.append("driver_expenes_table", {
			"expense": "Test Expense 1",
			"expense_amount": 100.0,
			"notes": "Test note 1"
		})
		car_expenses.append("driver_expenes_table", {
			"expense": "Test Expense 2", 
			"expense_amount": 250.0,
			"notes": "Test note 2"
		})
		car_expenses.append("driver_expenes_table", {
			"expense": "Test Expense 3",
			"expense_amount": 50.0,
			"notes": "Test note 3"
		})
		
		# Save the document (this will trigger validation and calculation)
		car_expenses.insert()
		
		# Verify the total is calculated correctly
		self.assertEqual(car_expenses.total_driver_expences, 400.0)
		
		# Clean up
		car_expenses.delete()
	
	def test_calculate_total_driver_expenses_empty_table(self):
		"""Test calculation with empty driver expenses table"""
		# Create a Car Expenses document without driver expenses
		car_expenses = frappe.new_doc("Car Expenses")
		car_expenses.date = "2025-01-01"
		car_expenses.type = "مقاول"
		car_expenses.driver = "Test Driver"
		car_expenses.car = "Test Car"
		car_expenses.nolon = "Test Nolon"
		car_expenses.territory = "Test Territory"
		
		# Save the document
		car_expenses.insert()
		
		# Verify the total is 0 when no expenses
		self.assertEqual(car_expenses.total_driver_expences, 0.0)
		
		# Clean up
		car_expenses.delete()

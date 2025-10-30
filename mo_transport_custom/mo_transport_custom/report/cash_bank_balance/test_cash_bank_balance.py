# -*- coding: utf-8 -*-
import frappe
import unittest

class TestCashBankBalance(unittest.TestCase):
	def setUp(self):
		"""Set up test data"""
		# Create test cash and bank
		if not frappe.db.exists("Cash and Banks", "Test Bank"):
			doc = frappe.get_doc({
				"doctype": "Cash and Banks",
				"vault": "Test Bank",
				"acc_num": "TB001"
			})
			doc.insert()
	
	def test_report_execution(self):
		"""Test that the report executes without errors"""
		from mo_transport_custom.report.cash_bank_balance.cash_bank_balance import execute
		
		# Execute the report with basic filters
		filters = {
			"from_date": "2025-01-01",
			"to_date": "2025-12-31"
		}
		
		columns, data = execute(filters)
		
		# Verify columns structure
		self.assertIsInstance(columns, list)
		self.assertGreater(len(columns), 0)
		
		# Verify data structure
		self.assertIsInstance(data, list)
		
		# Verify required columns exist
		column_names = [col["fieldname"] for col in columns]
		required_columns = [
			"posting_date", "cash_bank", "description",
			"in_amount", "out_amount", "balance"
		]
		
		for col in required_columns:
			self.assertIn(col, column_names)
	
	def test_filters_validation(self):
		"""Test filter validation"""
		from mo_transport_custom.report.cash_bank_balance.cash_bank_balance import validate_filters
		
		# Test invalid date range
		filters = frappe._dict({
			"from_date": "2025-12-31",
			"to_date": "2025-01-01"
		})
		
		with self.assertRaises(frappe.ValidationError):
			validate_filters(filters)
	
	def test_running_balance_calculation(self):
		"""Test running balance calculation"""
		from mo_transport_custom.report.cash_bank_balance.cash_bank_balance import calculate_running_balances
		
		test_data = [
			{"in_amount": 100, "out_amount": 0, "balance": 0},
			{"in_amount": 0, "out_amount": 30, "balance": 0},
			{"in_amount": 50, "out_amount": 0, "balance": 0},
			{"in_amount": 0, "out_amount": 20, "balance": 0}
		]
		
		result = calculate_running_balances(test_data)
		
		# Check running balances
		self.assertEqual(result[0]["balance"], 100)  # 100 - 0
		self.assertEqual(result[1]["balance"], 70)   # 100 - 30
		self.assertEqual(result[2]["balance"], 120)  # 70 + 50
		self.assertEqual(result[3]["balance"], 100)  # 120 - 20
	
	def test_arabic_translations(self):
		"""Test that Arabic translations are working"""
		from mo_transport_custom.report.cash_bank_balance.cash_bank_balance import get_columns
		
		columns = get_columns({})
		
		# Check that column labels are in Arabic
		arabic_labels = [
			"تاريخ الإدخال",
			"الخزنة والبنوك", 
			"الوصف",
			"مبلغ وارد",
			"مبلغ صادر",
			"الرصيد"
		]
		
		column_labels = [col["label"] for col in columns]
		
		for arabic_label in arabic_labels:
			self.assertIn(arabic_label, column_labels)
	
	def tearDown(self):
		"""Clean up test data"""
		# Clean up test cash and bank
		if frappe.db.exists("Cash and Banks", "Test Bank"):
			frappe.delete_doc("Cash and Banks", "Test Bank", force=True)
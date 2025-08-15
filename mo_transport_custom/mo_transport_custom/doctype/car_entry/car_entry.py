# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class CarEntry(Document):
	def validate(self):
		# Trigger amount calculation when nolon or territory changes
		if self.has_value_changed('nolon') or self.has_value_changed('territory'):
			self.calculate_amount_from_price_list()
	
	def calculate_amount_from_price_list(self):
		"""Calculate amount from Price List per territory based on type, nolon, and territory"""
		if not self.nolon or not self.territory:
			return
		
		try:
			# Get the Price List per territory document (it's a single document)
			price_list_doc = frappe.get_doc("Price List per territory")
			
			if self.type == "مقاول":
				# Get amount from subcontractor_price_table
				amount = self.get_amount_from_table(
					price_list_doc.subcontractor_price_table, 
					self.nolon, 
					self.territory
				)
			elif self.type == "مستخلص":
				# Get amount from customer_price_table
				amount = self.get_amount_from_table(
					price_list_doc.customer_price_table, 
					self.nolon, 
					self.territory
				)
			else:
				amount = 0
			
			if amount is not None:
				self.amount = amount
				
		except Exception as e:
			frappe.log_error(f"Error calculating amount for Car Entry {self.name}: {str(e)}")
	
	def get_amount_from_table(self, table_data, nolon, territory):
		"""Get amount from table data based on nolon and territory"""
		if not table_data:
			return 0
		
		for row in table_data:
			if row.items == nolon and row.territory == territory:
				try:
					return float(row.price) if row.price else 0
				except (ValueError, TypeError):
					return 0
		
		return 0
	
	def on_update(self):
		"""Trigger when document is updated"""
		self.calculate_amount_from_price_list()


@frappe.whitelist()
def calculate_amount_from_price_list(doc_name, nolon, territory, type):
	"""Server method to calculate amount from price list - called from client-side"""
	try:
		# Get the Price List per territory document (it's a single document)
		price_list_doc = frappe.get_doc("Price List per territory")
		
		amount = 0
		
		if type == "مقاول":
			# Get amount from subcontractor_price_table
			amount = get_amount_from_table_data(
				price_list_doc.subcontractor_price_table, 
				nolon, 
				territory
			)
		elif type == "مستخلص":
			# Get amount from customer_price_table
			amount = get_amount_from_table_data(
				price_list_doc.customer_price_table, 
				nolon, 
				territory
			)
		
		return {"amount": amount}
		
	except Exception as e:
		frappe.log_error(f"Error calculating amount for Car Entry {doc_name}: {str(e)}")
		return {"amount": 0}


def get_amount_from_table_data(table_data, nolon, territory):
	"""Helper function to get amount from table data"""
	if not table_data:
		return 0
	
	for row in table_data:
		if row.items == nolon and row.territory == territory:
			try:
				return float(row.price) if row.price else 0
			except (ValueError, TypeError):
				return 0
	
	return 0


@frappe.whitelist()
def create_driver_advance(car_entry_name, driver, amount):
	"""Create a driver advance payable with default cash/bank"""
	try:
		# Get default cash/bank for daily advances
		default_cashbank = frappe.db.get_value("Cash and Banks", 
			{"vault": ["like", "%عهدة يومية%"]}, "name")
		
		if not default_cashbank:
			# If no specific daily advance cash/bank found, get the first one
			default_cashbank = frappe.db.get_value("Cash and Banks", {}, "name")
		
		if not default_cashbank:
			frappe.throw("No Cash/Bank found. Please create a Cash and Banks record first.")
		
		# Create new Payable
		payable_doc = frappe.new_doc("Payables")
		payable_doc.date = frappe.utils.today()
		payable_doc.type = "عهدة سائق"
		payable_doc.cashbank = default_cashbank
		payable_doc.amount = float(amount)
		payable_doc.driver = driver
		payable_doc.car_entry_driver = car_entry_name
		
		payable_doc.insert()
		
		return {"payable_name": payable_doc.name}
		
	except Exception as e:
		frappe.log_error(f"Error creating driver advance for Car Entry {car_entry_name}: {str(e)}")
		frappe.throw(f"Error creating driver advance: {str(e)}")


@frappe.whitelist()
def create_custom_driver_advance(car_entry_name, driver, cashbank, amount):
	"""Create a custom driver advance payable with specified cash/bank and amount"""
	try:
		# Create new Payable
		payable_doc = frappe.new_doc("Payables")
		payable_doc.date = frappe.utils.today()
		payable_doc.type = "عهدة سائق"
		payable_doc.cashbank = cashbank
		payable_doc.amount = float(amount)
		payable_doc.driver = driver
		payable_doc.car_entry_driver = car_entry_name
		
		payable_doc.insert()
		
		return {"payable_name": payable_doc.name}
		
	except Exception as e:
		frappe.log_error(f"Error creating custom driver advance for Car Entry {car_entry_name}: {str(e)}")
		frappe.throw(f"Error creating custom driver advance: {str(e)}")


@frappe.whitelist()
def create_contractor_customer_advance(car_entry_name, type, subcontractor=None, customer=None, cashbank=None, amount=None):
	"""Create a contractor or customer advance receivable"""
	try:
		# Create new Receivable
		receivable_doc = frappe.new_doc("Receivables")
		receivable_doc.date = frappe.utils.today()
		receivable_doc.cashbank = cashbank
		receivable_doc.amount = float(amount) if amount else 0
		
		# Set type and related fields based on car entry type
		if type == "مقاول":
			receivable_doc.type = "عهدة مقاول"
			receivable_doc.subcontractor = subcontractor
			receivable_doc.car_entry_subcontractor = car_entry_name
		elif type == "مستخلص":
			receivable_doc.type = "عهدة مستخلص"
			receivable_doc.customer = customer
			receivable_doc.car_entry_customer = car_entry_name
		else:
			frappe.throw("Invalid type. Must be 'مقاول' or 'مستخلص'")
		
		receivable_doc.insert()
		
		return {"receivable_name": receivable_doc.name}
		
	except Exception as e:
		frappe.log_error(f"Error creating contractor/customer advance for Car Entry {car_entry_name}: {str(e)}")
		frappe.throw(f"Error creating contractor/customer advance: {str(e)}")
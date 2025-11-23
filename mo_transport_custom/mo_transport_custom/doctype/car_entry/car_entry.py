# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt
from frappe.model.document import Document


def log_short_error(title: str, message: str):
	"""Log errors with safe title length to avoid truncation issues."""
	safe_title = (title or "Error")[:100]
	frappe.log_error(message=message, title=safe_title)


class CarEntry(Document):
	def validate(self):
		try:
			ignore_price = bool(self.get("__ignore_price_list"))

			# Always calculate amount from price list if required fields are present
			if self.nolon and self.territory and self.type and not ignore_price:
				self.calculate_amount_from_price_list()
			
			# Calculate total driver expenses
			self.calculate_total_driver_expenses()
			
			# Validate expense amounts
			self.validate_expense_amounts()
				
		except Exception as e:
			log_short_error("Car Entry Validate", f"Error in validate for Car Entry {self.name}: {str(e)}")
			raise
	
	def calculate_total_driver_expenses(self):
		"""Calculate total driver expenses from car_entry_expenses_table"""
		total = 0
		if self.car_entry_expenses_table:
			for row in self.car_entry_expenses_table:
				if row.expense_amount:
					total += flt(row.expense_amount)
		self.total_driver_expences = total
	
	def validate_expense_amounts(self):
		"""Validate expense amounts in the expenses table"""
		if not self.car_entry_expenses_table:
			return
		
		for i, expense_row in enumerate(self.car_entry_expenses_table):
			if expense_row.expense_amount:
				try:
					amount = float(expense_row.expense_amount)
					if amount < 0:
						frappe.throw(f"مبلغ المصروف في الصف {i+1} لا يمكن أن يكون سالباً")
				except (ValueError, TypeError):
					frappe.throw(f"مبلغ المصروف في الصف {i+1} يجب أن يكون رقماً صحيحاً")
	
	def handle_expense_payables(self):
		"""Create or update Payables records for expenses with amount > 0"""
		if not self.car_entry_expenses_table:
			return
		
		# Get existing expense payables for this car entry
		existing_payables = frappe.get_all("Payables", 
			filters={
				"type": "مصروفات",
				"reference_doctype": "Car Entry",
				"reference_name": self.name
			}, 
			fields=["name", "expenses", "amount", "subcontractor"]
		)
		
		# Create a map of existing payables by expense
		existing_payables_map = {p.expenses: p for p in existing_payables}
		
		# Track created/updated payables for logging
		created_count = 0
		updated_count = 0
		
		# Process each expense row
		for expense_row in self.car_entry_expenses_table:
			if not expense_row.expense:
				continue
			
			expense_amount = float(expense_row.expense_amount) or 0
			
			if expense_amount > 0:
				# Check if payable already exists for this expense
				if expense_row.expense in existing_payables_map:
					existing_payable = existing_payables_map[expense_row.expense]
					# Update amount if different
					if float(existing_payable.amount) != expense_amount:
						frappe.db.set_value("Payables", existing_payable.name, "amount", expense_amount)
						updated_count += 1
					
					# Update subcontractor if type is contractor and subcontractor changed
					if self.type == "مقاول" and self.subcontractor:
						if existing_payable.subcontractor != self.subcontractor:
							frappe.db.set_value("Payables", existing_payable.name, "subcontractor", self.subcontractor)
				else:
					# Create new payable
					new_payable = self.create_expense_payable(expense_row.expense, expense_amount)
					if new_payable:
						existing_payables_map[expense_row.expense] = frappe._dict({
							"name": new_payable.name,
							"expenses": expense_row.expense,
							"amount": expense_amount
						})
					created_count += 1
			else:
				# If amount is 0 or negative, delete existing payable if exists
				if expense_row.expense in existing_payables_map:
					existing_payable = existing_payables_map[expense_row.expense]
					frappe.delete_doc("Payables", existing_payable.name)
		
		# Log the results only if there were changes
		if created_count > 0 or updated_count > 0:
			frappe.msgprint(f"تم إنشاء {created_count} مصروفات جديدة وتحديث {updated_count} مصروفات موجودة")
	
	def create_expense_payable(self, expense, amount):
		"""Create a new Payable record for an expense"""
		try:
			# Get default cash/bank for expenses
			default_cashbank = frappe.db.get_value("Cash and Banks", 
				{"vault": ["like", "%مصروفات%"]}, "name")
			
			if not default_cashbank:
				# If no specific expenses cash/bank found, get the first one
				default_cashbank = frappe.db.get_value("Cash and Banks", {}, "name")
			
			if not default_cashbank:
				frappe.throw("No Cash/Bank found. Please create a Cash and Banks record first.")
			
			# Create new Payable
			payable_doc = frappe.new_doc("Payables")
			payable_doc.date = self.date or frappe.utils.today()
			payable_doc.type = "مصروفات"
			payable_doc.cashbank = default_cashbank
			payable_doc.amount = amount
			payable_doc.expenses = expense
			payable_doc.reference_doctype = "Car Entry"
			payable_doc.reference_name = self.name
			payable_doc.driver = self.driver
			
			# Add subcontractor information if this is a contractor type car entry
			if self.type == "مقاول" and self.subcontractor:
				payable_doc.subcontractor = self.subcontractor
						
			payable_doc.insert()
			
			# Don't show message during save process to avoid "Not saved" issues
			# Messages will be shown from client-side after save
			
			return payable_doc
		except Exception as e:
			log_short_error("Car Entry Expense Payable", f"Error creating expense payable for {self.name}: {str(e)}")
			frappe.throw(f"Error creating expense payable: {str(e)}")
	
	def calculate_amount_from_price_list(self):
		"""Calculate amount from Price List per territory based on type, nolon, and territory"""
		if not self.nolon or not self.territory or not self.type:
			frappe.log_error(f"Missing required fields for amount calculation: nolon={self.nolon}, territory={self.territory}, type={self.type}")
			return
		
		try:
			# Get the Price List per territory document (it's a single document)
			price_list_doc = frappe.get_doc("Price List per territory")
			
			amount = 0
			
			amount = self.get_amount_from_table(
				price_list_doc.subcontractor_price_table, 
				self.nolon, 
				self.territory
			)

			
			# Set the auto freight price field with the calculated amount
			self.auto_freight_price = amount
			
			# Only set the amount if it's not None and greater than 0, or if it's explicitly 0
			if amount is not None:
				old_amount = getattr(self, 'nolon_amount', 0)
				# Prevent overwriting nolon_amount only if calculated amount would be 0.0 and current amount > 0
				if amount == 0 and old_amount > 0:
					frappe.log_error(f"Preventing overwrite: calculated amount is 0.0, keeping current value {old_amount} for Car Entry {self.name}")
				else:
					self.nolon_amount = amount
					self.set("__ignore_price_list", 0)
					frappe.log_error(f"Amount calculated for Car Entry {self.name}: nolon={self.nolon}, territory={self.territory}, type={self.type}, old_amount={old_amount}, new_amount={amount}")
			else:
				frappe.log_error(f"No amount found for Car Entry {self.name}: nolon={self.nolon}, territory={self.territory}, type={self.type}")
	
		except Exception as e:
			log_short_error("Car Entry Amount", f"Error calculating amount for Car Entry {self.name}: {str(e)}")
			# Don't set amount to 0 on error, keep existing value if any
			if not hasattr(self, 'nolon_amount') or self.nolon_amount is None:
				self.nolon_amount = 0
			# Set auto freight price to 0 on error
			self.auto_freight_price = 0
	
	def get_amount_from_table(self, table_data, nolon, territory):
		"""Get amount from table data based on nolon and territory"""
		if not table_data:
			frappe.log_error(f"No table data available for nolon={nolon}, territory={territory}")
			return 0
		
		for row in table_data:
			if row.items == nolon and row.territory == territory:
				try:
					amount = float(row.price) if row.price else 0
					frappe.log_error(f"Found amount in table: nolon={nolon}, territory={territory}, amount={amount}")
					return amount
				except (ValueError, TypeError) as e:
					log_short_error("Car Entry Amount", f"Error converting price to float: {row.price}, error: {str(e)}")
					return 0
		
		frappe.log_error(f"No matching row found in table for nolon={nolon}, territory={territory}")
		return 0
	
	def after_insert(self):
		"""Trigger after document is inserted"""
		try:
			# Handle expense payables after document is saved
			self.handle_expense_payables()
			
			# Ensure all expenses have corresponding payables
			self.ensure_all_expense_payables_exist()

			# Create/refresh related Car Expenses document
			create_car_expenses(self.name)
			
			# Commission payables removed as per requirement
			# if self.nolon_amount and self.driver:
			# 	self.create_driver_commission_entry()
		except Exception as e:
			log_short_error("Car Entry After Insert", f"Error in after_insert for Car Entry {self.name}: {str(e)}")
			# Don't raise the exception to avoid blocking the document creation
			frappe.msgprint(f"Warning: Some related records could not be created: {str(e)}")
	
	def on_update(self):
		"""Trigger when document is updated"""
		try:
			ignore_price = bool(self.get("__ignore_price_list"))

			# Recalculate amount if required fields are present
			if self.nolon and self.territory and self.type and not ignore_price:
				self.calculate_amount_from_price_list()
			
			# Handle expense payables when document is updated
			self.handle_expense_payables()
			
			# Ensure all expenses have corresponding payables
			self.ensure_all_expense_payables_exist()
			
			# Commission payables removed as per requirement
			# if self.nolon_amount and self.driver:
			# 	self.create_driver_commission_entry()
		except Exception as e:
			log_short_error("Car Entry Update", f"Error in on_update for Car Entry {self.name}: {str(e)}")
			# Don't raise the exception to avoid blocking the document update
			frappe.msgprint(f"Warning: Some related records could not be updated: {str(e)}")
	
	def on_trash(self):
		"""Delete related expense payables when car entry is deleted"""
		try:
			# Delete all expense payables related to this car entry
			expense_payables = frappe.get_all("Payables", 
				filters={
					"type": "مصروفات",
					"reference_doctype": "Car Entry",
					"reference_name": self.name
				}, 
				fields=["name"]
			)
			
			for payable in expense_payables:
				try:
					frappe.delete_doc("Payables", payable.name)
				except Exception as e:
					log_short_error("Car Entry Delete Payable", f"Error deleting expense payable {payable.name}: {str(e)}")
		except Exception as e:
			log_short_error("Car Entry Trash", f"Error in on_trash for Car Entry {self.name}: {str(e)}")
	
	# Note: on_cancel method removed since Car Entry is not submitable
	
	def create_driver_commission_entry(self):
		"""Create a commission entry for the driver (15% of nolon amount)"""
		try:
			if not self.nolon_amount or not self.driver:
				return
			
			# Calculate commission (15% of nolon amount)
			commission_amount = flt(self.nolon_amount) * 0.15
			
			if commission_amount <= 0:
				return
			
			# Check if commission entry already exists for this car entry
			existing_commission = frappe.get_all("Payables",
				filters={
					"type": "قومسيون",
					"reference_doctype": "Car Entry",
					"reference_name": self.name,
					"driver": self.driver,
					"docstatus": ["!=", 2]  # Exclude cancelled entries
				}
			)
			
			if existing_commission:
				# Update existing commission entry
				commission_doc = frappe.get_doc("Payables", existing_commission[0].name)
				commission_doc.amount = commission_amount
				commission_doc.save()
			else:
				# Create new commission entry
				commission_doc = frappe.new_doc("Payables")
				commission_doc.type = "قومسيون"
				commission_doc.driver = self.driver
				commission_doc.date = self.date or frappe.utils.today()
				commission_doc.amount = commission_amount
				commission_doc.reference_doctype = "Car Entry"
				commission_doc.reference_name = self.name
				
				# Get default cash/bank for commission
				default_cashbank = frappe.db.get_value("Cash and Banks", 
					{"vault": ["like", "%قومسيون%"]}, "name")
				
				if not default_cashbank:
					# If no specific commission cash/bank found, get the first one
					default_cashbank = frappe.db.get_value("Cash and Banks", {}, "name")
				
				if default_cashbank:
					commission_doc.cashbank = default_cashbank
				
				commission_doc.insert()
			
		except Exception as e:
			log_short_error("Car Entry Commission", f"Error creating driver commission entry for Car Entry {self.name}: {str(e)}")
			# Don't throw error to avoid blocking car entry validation
			frappe.msgprint(f"Warning: Could not create commission entry: {str(e)}")
	
	def update_expense_payables(self):
		"""Safely update expense payables - can be called manually"""
		try:
			self.handle_expense_payables()
		except Exception as e:
			log_short_error("Car Entry Expense Payables", f"Error updating expense payables for Car Entry {self.name}: {str(e)}")
			frappe.throw(f"Error updating expense payables: {str(e)}")
	
	def ensure_all_expense_payables_exist(self):
		"""Ensure all expenses in the table have corresponding payables"""
		if not self.car_entry_expenses_table:
			return 0
		
		# Get existing expense payables for this car entry
		existing_payables = frappe.get_all("Payables", 
			filters={
				"type": "مصروفات",
				"reference_doctype": "Car Entry",
				"reference_name": self.name
			}, 
			fields=["name", "expenses", "amount"]
		)
		
		# Create a set of existing expense types
		existing_expenses = {p.expenses for p in existing_payables}
		
		# Check each expense in the table
		missing_expenses = []
		for expense_row in self.car_entry_expenses_table:
			if expense_row.expense and expense_row.expense not in existing_expenses:
				expense_amount = float(expense_row.expense_amount) or 0
				if expense_amount > 0:
					missing_expenses.append({
						"expense": expense_row.expense,
						"amount": expense_amount
					})
		
		# Create payables for missing expenses
		created_count = 0
		for missing_expense in missing_expenses:
			try:
				self.create_expense_payable(missing_expense["expense"], missing_expense["amount"])
				created_count += 1
			except Exception as e:
				log_short_error("Car Entry Missing Payable", f"Error creating missing expense payable for {missing_expense['expense']}: {str(e)}")
		
		# Only show message if expenses were created
		if created_count > 0:
			frappe.msgprint(f"تم إنشاء {created_count} مصروفات مفقودة")
		
		return created_count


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
		else:
			frappe.log_error(f"Invalid type in server method: {type}")
			amount = 0
		
		frappe.log_error(f"Server method result for {doc_name}: nolon={nolon}, territory={territory}, type={type}, amount={amount}")
		return {"amount": amount, "auto_freight_price": amount}
		
	except Exception as e:
		log_short_error("Car Entry Amount API", f"Error calculating amount for Car Entry {doc_name}: {str(e)}")
		return {"amount": 0, "auto_freight_price": 0}


def get_amount_from_table_data(table_data, nolon, territory):
	"""Helper function to get amount from table data"""
	if not table_data:
		frappe.log_error(f"No table data in helper function for nolon={nolon}, territory={territory}")
		return 0
	
	for row in table_data:
		if row.items == nolon and row.territory == territory:
			try:
				amount = float(row.price) if row.price else 0
				frappe.log_error(f"Helper function found amount: nolon={nolon}, territory={territory}, amount={amount}")
				return amount
			except (ValueError, TypeError) as e:
				log_short_error("Car Entry Amount Helper", f"Error in helper function converting price: {row.price}, error: {str(e)}")
				return 0
	
	frappe.log_error(f"Helper function no matching row for nolon={nolon}, territory={territory}")
	return 0


@frappe.whitelist()
def get_auto_freight_price(nolon, territory, type):
	"""Get auto freight price for debugging purposes"""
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
		else:
			frappe.log_error(f"Invalid type for auto freight price: {type}")
			amount = 0
		
		return {"auto_freight_price": amount}
		
	except Exception as e:
		log_short_error("Car Entry Auto Freight", f"Error getting auto freight price: {str(e)}")
		return {"auto_freight_price": 0}


@frappe.whitelist()
def create_automatic_driver_advance(car_entry_name, driver, amount):
	"""Create a driver advance payable automatically with default cash/bank"""
	try:
		# Check if a payable already exists for this car entry and driver
		existing_payable = frappe.get_all("Payables", 
			filters={
				"type": "عهدة سائق",
				"driver": driver,
				"reference_doctype": "Car Entry",
				"reference_name": car_entry_name,
				"docstatus": ["!=", 2]  # Exclude cancelled documents
			},
			fields=["name", "amount"]
		)
		
		if existing_payable:
			# Return existing payable name instead of creating duplicate
			frappe.log_error(f"Driver advance already exists for Car Entry {car_entry_name} and Driver {driver}: {existing_payable[0].name}")
			return {"payable_name": existing_payable[0].name, "existing": True}
		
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
		payable_doc.reference_doctype = "Car Entry"
		payable_doc.reference_name = car_entry_name
		
		payable_doc.insert()
		
		return {"payable_name": payable_doc.name, "existing": False}
		
	except Exception as e:
		log_short_error("Car Entry Driver Advance", f"Error creating automatic driver advance for Car Entry {car_entry_name}: {str(e)}")
		frappe.throw(f"Error creating automatic driver advance: {str(e)}")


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
		payable_doc.reference_doctype = "Car Entry"
		payable_doc.reference_name = car_entry_name
		
		payable_doc.insert()
		
		return {"payable_name": payable_doc.name}
		
	except Exception as e:
		log_short_error("Car Entry Driver Advance", f"Error creating driver advance for Car Entry {car_entry_name}: {str(e)}")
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
		payable_doc.reference_doctype = "Car Entry"
		payable_doc.reference_name = car_entry_name
		
		payable_doc.insert()
		
		return {"payable_name": payable_doc.name}
		
	except Exception as e:
		log_short_error("Car Entry Driver Advance", f"Error creating custom driver advance for Car Entry {car_entry_name}: {str(e)}")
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
			receivable_doc.reference_doctype = "Car Entry"
			receivable_doc.reference_name = car_entry_name
		elif type == "مستخلص":
			receivable_doc.type = "عهدة مستخلص"
			receivable_doc.company_name = customer
			receivable_doc.reference_doctype = "Car Entry"
			receivable_doc.reference_name = car_entry_name
		else:
			frappe.throw("Invalid type. Must be 'مقاول' or 'مستخلص'")
		
		receivable_doc.insert()
		
		return {"receivable_name": receivable_doc.name}
		
	except Exception as e:
		log_short_error("Car Entry Contractor Advance", f"Error creating contractor/customer advance for Car Entry {car_entry_name}: {str(e)}")
		frappe.throw(f"Error creating contractor/customer advance: {str(e)}")


@frappe.whitelist()
def fetch_default_expenses(type=None):
	"""Fetch default expenses from Car Entry Expenses based on type.

	If no type is provided, defaults to contractor expenses.
	"""
	try:
		# Get the Car Entry Expenses document (it's a single document)
		car_entry_expenses_doc = frappe.db.get_all(
			"Car Entry Expenses Table",
			filters={
				"parent": "Car Entry Expenses",
				"parentfield": "subcontractor_expenses_table"
			},
			fields=["expense", "expense_amount", "quantity", "notes"]
		)
		
		expenses = []
		
		# Get expenses from subcontractor_expenses_table
		if car_entry_expenses_doc:
			for row in car_entry_expenses_doc:
				quantity = row.quantity if row.quantity is not None else 1
				expenses.append({
					"expense": row.expense,
					"expense_amount": row.expense_amount,
					"quantity": quantity,
					"notes": row.notes or ""
				})

		
		return {"expenses": expenses}
		
	except Exception as e:
		log_short_error("Car Entry Expenses", f"Error fetching default expenses for type {type}: {str(e)}")
		return {"expenses": []}


@frappe.whitelist()
def get_expense_payables_summary(car_entry_name):
	"""Get summary of expense payables created for a car entry"""
	try:
		payables = frappe.get_all("Payables", 
			filters={
				"type": "مصروفات",
				"reference_doctype": "Car Entry",
				"reference_name": car_entry_name
			}, 
			fields=["name", "expenses", "amount", "date"]
		)
		
		return {"payables": payables}
		
	except Exception as e:
		log_short_error("Car Entry Expenses", f"Error getting expense payables summary for Car Entry {car_entry_name}: {str(e)}")
		return {"payables": []}


@frappe.whitelist()
def create_expense_payables_manually(car_entry_name):
	"""Manually create expense payables for a car entry"""
	try:
		car_entry = frappe.get_doc("Car Entry", car_entry_name)
		count = 0
		
		if car_entry.car_entry_expenses_table:
			for expense_row in car_entry.car_entry_expenses_table:
				if expense_row.expense and expense_row.expense_amount:
					expense_amount = float(expense_row.expense_amount) or 0
					if expense_amount > 0:
						car_entry.create_expense_payable(expense_row.expense, expense_amount)
						count += 1
		
		return {"success": True, "count": count}
		
	except Exception as e:
		log_short_error("Car Entry Expenses", f"Error manually creating expense payables for Car Entry {car_entry_name}: {str(e)}")
		return {"success": False, "error": str(e)}


@frappe.whitelist()
def update_expense_payables(car_entry_name):
	"""Update expense payables for a car entry"""
	try:
		car_entry = frappe.get_doc("Car Entry", car_entry_name)
		car_entry.update_expense_payables()
		return {"success": True}
		
	except Exception as e:
		log_short_error("Car Entry Expenses", f"Error updating expense payables for Car Entry {car_entry_name}: {str(e)}")
		return {"success": False, "error": str(e)}


@frappe.whitelist()
def calculate_driver_balance(driver):
	"""Calculate driver balance by getting all receivables and payables for the driver"""
	try:
		if not driver:
			return {"balance": 0, "details": {}}
		
		# Get all payables for the driver (what we owe the driver)
		driver_advance_payables = frappe.get_all("Payables", 
			filters={
				"driver": driver,
				"type": "عهدة سائق",
				"docstatus": ["!=", 2]  # Exclude cancelled entries
			}, 
			fields=["amount", "type", "name", "date"]
		)
		
		# Calculate total payables (what we owe the driver)
		total_payables = sum([float(pay.amount) for pay in driver_advance_payables]) if driver_advance_payables else 0
		
		# Group payables by type for detailed breakdown
		payables_by_type = {}
		for pay in driver_advance_payables:
			pay_type = pay.type or "غير محدد"
			if pay_type not in payables_by_type:
				payables_by_type[pay_type] = 0
			payables_by_type[pay_type] += float(pay.amount)
		
		# Get receivables for the driver (what the driver owes us)
		total_driver_expenses = 0
		
		# Use OR logic to find receivables in either field
		driver_expenses = frappe.get_all("Payables", 
			filters={
				"driver": driver,
				"type": "مصروفات",
				"docstatus": ["!=", 2]  # Exclude cancelled entries
			}, 
			fields=["amount", "type", "name", "date"]
		)
		for rec in driver_expenses:
			total_driver_expenses += float(rec.amount)
		
		driver_balance =  total_payables - total_driver_expenses
		
		
		return {"balance": driver_balance}
		
	except Exception as e:
		log_short_error("Car Entry Driver Balance", f"Error calculating driver balance for driver {driver}: {str(e)}")
		return {"balance": 0, "details": {}}


@frappe.whitelist()
def clear_expense_payables(car_entry_name):
	"""Clear all expense payables for a car entry"""
	try:
		# Delete all expense payables related to this car entry
		expense_payables = frappe.get_all("Payables", 
			filters={
				"type": "مصروفات",
				"reference_doctype": "Car Entry",
				"reference_name": car_entry_name
			}, 
			fields=["name"]
		)
		
		count = 0
		for payable in expense_payables:
			try:
				frappe.delete_doc("Payables", payable.name)
				count += 1
			except Exception as e:
				log_short_error("Car Entry Delete Payable", f"Error deleting expense payable {payable.name}: {str(e)}")
		
		return {"success": True, "count": count}
		
	except Exception as e:
		log_short_error("Car Entry Expenses", f"Error clearing expense payables for Car Entry {car_entry_name}: {str(e)}")
		return {"success": False, "error": str(e)}


@frappe.whitelist()
def ensure_all_expense_payables_exist(car_entry_name):
	"""Ensure all expenses in a car entry have corresponding payables"""
	try:
		car_entry = frappe.get_doc("Car Entry", car_entry_name)
		created_count = car_entry.ensure_all_expense_payables_exist()
		
		return {"success": True, "created_count": created_count}
		
	except Exception as e:
		log_short_error("Car Entry Expenses", f"Error ensuring expense payables exist for Car Entry {car_entry_name}: {str(e)}")
		return {"success": False, "error": str(e)}


@frappe.whitelist()
def get_missing_expense_payables(car_entry_name):
	"""Get list of expenses that don't have corresponding payables"""
	try:
		car_entry = frappe.get_doc("Car Entry", car_entry_name)
		
		if not car_entry.car_entry_expenses_table:
			return {"missing_expenses": []}
		
		# Get existing expense payables for this car entry
		existing_payables = frappe.get_all("Payables", 
			filters={
				"type": "مصروفات",
				"reference_doctype": "Car Entry",
				"reference_name": car_entry_name
			}, 
			fields=["expenses"]
		)
		
		# Create a set of existing expense types
		existing_expenses = {p.expenses for p in existing_payables}
		
		# Find missing expenses
		missing_expenses = []
		for expense_row in car_entry.car_entry_expenses_table:
			if expense_row.expense and expense_row.expense not in existing_expenses:
				expense_amount = float(expense_row.expense_amount) or 0
				if expense_amount > 0:
					missing_expenses.append({
						"expense": expense_row.expense,
						"amount": expense_amount
					})
		
		return {"missing_expenses": missing_expenses}
		
	except Exception as e:
		log_short_error("Car Entry Expenses", f"Error getting missing expense payables for Car Entry {car_entry_name}: {str(e)}")
		return {"missing_expenses": [], "error": str(e)}


@frappe.whitelist()
def fetch_driver_expenses():
	"""Fetch driver expenses from Car Entry Expenses driver_expenses_table"""
	try:
		# Get the Car Entry Expenses document (it's a single document)
		car_entry_expenses_doc = frappe.get_doc("Car Entry Expenses")
		
		expenses = []
		
		# Debug: Log the document structure
		frappe.log_error(f"Car Entry Expenses document found: {car_entry_expenses_doc.name}")
		frappe.log_error(f"Driver expenses table exists: {hasattr(car_entry_expenses_doc, 'driver_expenses_table')}")
		
		# Get expenses from driver_expenses_table
		if hasattr(car_entry_expenses_doc, 'driver_expenses_table') and car_entry_expenses_doc.driver_expenses_table:
			frappe.log_error(f"Driver expenses table has {len(car_entry_expenses_doc.driver_expenses_table)} rows")
			for i, row in enumerate(car_entry_expenses_doc.driver_expenses_table):
				frappe.log_error(f"Row {i}: expense={row.expense}, amount={row.expense_amount}, notes={row.notes}")
				expenses.append({
					"expense": row.expense,
					"expense_amount": row.expense_amount,
					"notes": row.notes
				})
		else:
			frappe.log_error("Driver expenses table is empty or does not exist")
		
		frappe.log_error(f"Returning {len(expenses)} expenses")
		return {"expenses": expenses}
		
	except Exception as e:
		log_short_error("Car Entry Driver Expenses", f"Error fetching driver expenses: {str(e)}")
		return {"expenses": []}


@frappe.whitelist()
def create_contractor_payment(car_entry_name, subcontractor, cashbank, amount, notes=None):
	"""Create a contractor payment (receipt) from car entry"""
	try:
		# Create new Receivable for contractor payment
		receivable_doc = frappe.new_doc("Receivables")
		receivable_doc.date = frappe.utils.today()
		receivable_doc.type = "مقبوضات مقاول"
		receivable_doc.cashbank = cashbank
		receivable_doc.amount = float(amount)
		receivable_doc.ref_link_user_name = subcontractor
		receivable_doc.reference_doctype = "Car Entry"
		receivable_doc.reference_name = car_entry_name
		
		if notes:
			receivable_doc.notes = notes
		else:
			receivable_doc.notes = f"دفع من حركة السيارة {car_entry_name}"
		
		receivable_doc.insert()
		
		# Payment created successfully
		
		return {"receivable_name": receivable_doc.name}
		
	except Exception as e:
		log_short_error("Car Entry Contractor Payment", f"Error creating contractor payment for Car Entry {car_entry_name}: {str(e)}")
		frappe.throw(f"Error creating contractor payment: {str(e)}")


@frappe.whitelist()
def create_car_expenses(car_entry_name=None, source_doctype=None):
	"""Create or update a Car Expenses document populated from Car Entry records."""
	try:
		if not car_entry_name:
			form_dict = getattr(frappe.local, "form_dict", {}) or {}
			car_entry_name = form_dict.get("car_entry_name") or form_dict.get("docname") or form_dict.get("name")
			source_doctype = source_doctype or form_dict.get("source_doctype")
		
		if not car_entry_name:
			frappe.throw(_("Car Entry name is required to create Car Expenses."))

		source_doctype = source_doctype or "Car Entry"
		if source_doctype not in ("Car Entry", "External Car Entry"):
			frappe.throw(_("Unsupported source DocType for Car Expenses creation."))

		car_entry = frappe.get_doc(source_doctype, car_entry_name)

		driver = getattr(car_entry, "driver", None)
		car_value = getattr(car_entry, "car", None) or getattr(car_entry, "car_no", None)

		if not driver:
			frappe.throw(_("Driver is required to create Car Expenses."))
		if not car_value:
			frappe.throw(_("Car is required to create Car Expenses."))

		allowed_types = {"مقاول", "مستخلص"}
		expense_type = getattr(car_entry, "type", None)
		if expense_type not in allowed_types:
			if getattr(car_entry, "customer", None) or getattr(car_entry, "company_name", None):
				expense_type = "مستخلص"
			else:
				expense_type = "مقاول"

		filters = {
			"date": car_entry.date or frappe.utils.today(),
			"type": expense_type,
			"driver": driver,
			"car": car_value,
			"nolon": getattr(car_entry, "nolon", None),
			"territory": getattr(car_entry, "territory", None),
		}

		if expense_type == "مقاول":
			filters["subcontractor"] = getattr(car_entry, "subcontractor", None)
			if not filters["subcontractor"]:
				frappe.throw(_("Subcontractor is required to create contractor Car Expenses."))
		else:
			filters["customer"] = getattr(car_entry, "customer", None) or getattr(car_entry, "company_name", None)
			if not filters["customer"]:
				frappe.throw(_("Customer is required to create customer Car Expenses."))

		existing = frappe.get_all("Car Expenses", filters=filters, fields=["name"], limit=1)

		if existing:
			car_expenses = frappe.get_doc("Car Expenses", existing[0].name)
		else:
			car_expenses = frappe.new_doc("Car Expenses")
			car_expenses.date = filters["date"]
			car_expenses.type = filters["type"]
			car_expenses.driver = filters["driver"]
			car_expenses.car = filters["car"]
			car_expenses.nolon = filters["nolon"]
			car_expenses.territory = filters["territory"]
			if "subcontractor" in filters:
				car_expenses.subcontractor = filters["subcontractor"]
			if "customer" in filters:
				car_expenses.customer = filters["customer"]

		# Update scalar amounts
		car_expenses.driver_advance_amount = getattr(car_entry, "driver_advance_amount", 0) or 0
		car_expenses.nolon_amount = getattr(car_entry, "nolon_amount", 0) or 0
		car_expenses.auto_freight_price = getattr(car_entry, "auto_freight_price", 0) or 0

		# Replace driver expenses child table with values from Car Entry Expenses doctype
		car_expenses.set("driver_expenes_table", [])
		
		try:
			driver_expenses = frappe.db.get_all("Car Entry Expenses Table", 
				filters={
					"parent": "Car Entry Expenses",
					"parenttype": "Car Entry Expenses",
					"parentfield": "driver_expenses_table"
				}, 
				fields=["expense", "expense_amount", "notes"]
			)
			if driver_expenses:
				for row in driver_expenses:
					child = car_expenses.append("driver_expenes_table", {})
					child.expense = row.expense
					child.expense_amount = row.expense_amount or 0
					child.notes = row.notes
			else:
				if getattr(car_entry, "car_entry_expenses_table", None):
					for row in car_entry.car_entry_expenses_table:
						child = car_expenses.append("driver_expenes_table", {})
						child.expense = getattr(row, "expense", None)
						child.expense_amount = getattr(row, "expense_amount", 0) or 0
						child.notes = getattr(row, "notes", None)
		except Exception as e:
			log_short_error("Car Entry Expenses", f"Error fetching driver expenses from Car Entry Expenses: {str(e)}")
			if getattr(car_entry, "car_entry_expenses_table", None):
				for row in car_entry.car_entry_expenses_table:
					child = car_expenses.append("driver_expenes_table", {})
					child.expense = getattr(row, "expense", None)
					child.expense_amount = getattr(row, "expense_amount", 0) or 0
					child.notes = getattr(row, "notes", None)

		car_expenses.total_driver_expences = getattr(car_entry, "total_driver_expences", 0) or 0

		if car_expenses.get("name"):
			car_expenses.save()
		else:
			car_expenses.insert()

		source_meta = frappe.get_meta(source_doctype)
		if source_meta.has_field("car_expenses_entry"):
			frappe.db.set_value(source_doctype, car_entry_name, "car_expenses_entry", car_expenses.name)
			car_entry.car_expenses_entry = car_expenses.name

		return {"car_expenses_name": car_expenses.name}
	except Exception as e:
		log_short_error("Car Entry -> Car Expenses", f"Error creating Car Expenses from {source_doctype} {car_entry_name}: {str(e)}")
		frappe.throw(_(f"Error creating Car Expenses: {str(e)}"))
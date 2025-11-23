# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt
from frappe.model.document import Document


class ExternalCarEntry(Document):
	def validate(self):
		ignore_price = bool(self.get("__ignore_price_list"))

		# Trigger amount calculation when nolon or territory changes
		if (self.has_value_changed('nolon') or self.has_value_changed('territory')) and not ignore_price:
			self.calculate_amount_from_price_list()
		
		# Validate expense amounts
		self.validate_expense_amounts()
		self.update_totals_and_payments()
	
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
	
	def after_insert(self):
		"""Handle expense payables creation after document is inserted"""
		self.handle_expense_payables()
		# Note: external car settlement payable will be created manually via button
		# Note: external car advance payable will be created in on_update when advance_amount is set
	
	def on_update(self):
		"""Handle expense payables creation/update when document is updated"""
		self.handle_expense_payables()
		if not bool(self.get("__ignore_price_list")):
			self.calculate_amount_from_price_list()
		# Create receivables entry for company
		# self.create_company_receivable()
		# Handle external car advance payable - create/update/delete based on advance_amount
		# Only process if advance_amount field has changed or if this is the first save
		if self.has_value_changed('advance_amount') or (not self.advance_entry and self.advance_amount and self.advance_amount > 0):
			self.create_external_car_advance_payable()
		self.update_totals_and_payments()

	def update_totals_and_payments(self):
		"""Update derived total and payment fields"""
		self.update_external_total_amount()
		self.update_payment_status()

	def update_external_total_amount(self):
		"""Calculate total for external car movements as nolon - advance"""
		nolon_amount = flt(self.nolon_amount) if self.nolon_amount is not None else 0
		advance_amount = flt(self.advance_amount) if self.advance_amount is not None else 0
		self.total_external_amount = nolon_amount - advance_amount

	def update_payment_status(self):
		"""Calculate paid and outstanding amounts based on related receivables"""
		total_reference = flt(self.total_external_amount) if self.total_external_amount is not None else 0
		paid_amount = 0

		if self.name:
			payables = frappe.get_all(
				"Payables",
				filters={
					"reference_doctype": "External Car Entry",
					"reference_name": self.name,
					"type": "تصفية سيارات خارجية",
					"docstatus": ["!=", 2]
				},
				fields=["amount"]
			)
			paid_amount = sum(flt(rec.amount) for rec in payables) if payables else 0

		self.paid_amount = paid_amount
		self.outstanding_amount = total_reference - paid_amount
	
	def handle_expense_payables(self):
		"""Create or update Payables records for expenses with amount > 0"""
		if not self.car_entry_expenses_table:
			return
		
		# Get existing expense payables for this car entry
		existing_payables = frappe.get_all("Payables", 
			filters={
				"type": "مصروفات",
				"reference_doctype": "External Car Entry",
				"reference_name": self.name
			}, 
			fields=["name", "expenses", "amount", "subcontractor"]
		)
		
		# Create a map of existing payables by expense
		existing_payables_map = {p.expenses: p for p in existing_payables}
		
		# Process each expense row
		for expense_row in self.car_entry_expenses_table:
			if not expense_row.expense or not expense_row.expense_amount:
				continue
			
			# Calculate expense amount: quantity * expense_amount
			quantity = float(expense_row.quantity) if expense_row.quantity else 1
			expense_unit_amount = float(expense_row.expense_amount) or 0
			expense_amount = quantity * expense_unit_amount
			
			if expense_amount > 0:
				# Check if payable already exists for this expense
				if expense_row.expense in existing_payables_map:
					existing_payable = existing_payables_map[expense_row.expense]
					# Update amount if different
					if float(existing_payable.amount) != expense_amount:
						frappe.db.set_value("Payables", existing_payable.name, "amount", expense_amount)
					
					# Update subcontractor if subcontractor changed
					if self.subcontractor:
						if existing_payable.subcontractor != self.subcontractor:
							frappe.db.set_value("Payables", existing_payable.name, "subcontractor", self.subcontractor)
				else:
					# Create new payable
					self.create_expense_payable(expense_row.expense, expense_amount)
			else:
				# If amount is 0 or negative, delete existing payable if exists
				if expense_row.expense in existing_payables_map:
					existing_payable = existing_payables_map[expense_row.expense]
					frappe.delete_doc("Payables", existing_payable.name)
	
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
			payable_doc.reference_doctype = "External Car Entry"
			payable_doc.reference_name = self.name
			payable_doc.driver = self.driver  # Set driver for expense tracking
			payable_doc.subcontractor = self.subcontractor
			
			payable_doc.insert()
			
		except Exception as e:
			frappe.log_error(f"Error creating expense payable for External Car Entry {self.name}: {str(e)}")
			frappe.throw(f"Error creating expense payable: {str(e)}")
	
	def create_company_receivable(self):
		"""Create a new Receivable record for company services"""
		if not self.nolon_amount or self.nolon_amount <= 0:
			return
		
		# Check if receivable already exists for this car entry
		existing_receivable = frappe.get_all("Receivables", 
			filters={
				"type": "عهدة مستخلص",
				"reference_doctype": "External Car Entry",
				"reference_name": self.name
			}, 
			fields=["name", "amount"]
		)
		
		if existing_receivable:
			# Update existing receivable if amount changed
			existing = existing_receivable[0]
			if float(existing.amount) != float(self.nolon_amount):
				frappe.db.set_value("Receivables", existing.name, "amount", self.nolon_amount)
			return
		
		try:
			# Get default cash/bank for company receivables
			default_cashbank = frappe.db.get_value("Cash and Banks", 
				{"vault": ["like", "%اسم الشركة%"]}, "name")
			
			if not default_cashbank:
				# If no specific company cash/bank found, get the first one
				default_cashbank = frappe.db.get_value("Cash and Banks", {}, "name")
			
			if not default_cashbank:
				frappe.throw("No Cash/Bank found. Please create a Cash and Banks record first.")
			
			# Create new Receivable
			receivable_doc = frappe.new_doc("Receivables")
			receivable_doc.date = self.date or frappe.utils.today()
			receivable_doc.type = "عهدة مستخلص"
			receivable_doc.cashbank = default_cashbank
			receivable_doc.amount = self.nolon_amount
			receivable_doc.subcontractor = self.subcontractor
			receivable_doc.reference_doctype = "External Car Entry"
			receivable_doc.reference_name = self.name
			receivable_doc.driver = self.driver
			
			receivable_doc.insert()
			
		except Exception as e:
			frappe.log_error(f"Error creating company receivable for External Car Entry {self.name}: {str(e)}")
			frappe.throw(f"Error creating company receivable: {str(e)}")
	
	def create_external_car_settlement_payable(self):
		"""Create external car settlement payable entry"""
		try:
			if not self.nolon_amount or self.nolon_amount <= 0:
				return
			
			# Check if settlement payable already exists for this car entry
			if frappe.db.exists("Payables", {"type": "تصفية سيارات خارجية", "reference_doctype": "External Car Entry", "reference_name": self.name}):
				return
				
			# Create new Payable for external car settlement
			payable_doc = frappe.new_doc("Payables")
			payable_doc.date = self.date or frappe.utils.today()
			payable_doc.type = "تصفية سيارات خارجية"
			payable_doc.cashbank = 'العهده اليومية'
			payable_doc.reference_doctype = "External Car Entry"
			payable_doc.reference_name = self.name
			# Calculate total driver expenses from the expenses table
			total_driver_expenses = 0
			if self.car_entry_expenses_table:
				for expense_row in self.car_entry_expenses_table:
					if expense_row.expense_amount:
						quantity = float(expense_row.quantity) if expense_row.quantity else 1
						expense_amount = float(expense_row.expense_amount) or 0
						total_driver_expenses += quantity * expense_amount
			
			payable_doc.amount = float(self.nolon_amount) - total_driver_expenses
			
			# Set related fields if provided
			if self.subcontractor:
				payable_doc.subcontractor = self.subcontractor
			if self.driver:
				payable_doc.driver = self.driver
			
			payable_doc.insert()
			
		except Exception as e:
			frappe.log_error(f"Error creating external car settlement payable for External Car Entry {self.name}: {str(e)}")
			# Don't throw error to avoid breaking the document save process
			pass
	
	def create_external_car_advance_payable(self):
		"""Create or update external car advance payable entry from advance_amount"""
		try:
			# Add a flag to prevent multiple executions
			if hasattr(self, '_creating_advance_payable'):
				return
			self._creating_advance_payable = True
			
			# First, check if there are any existing payables of this type for this car entry
			existing_payables = frappe.get_all("Payables", 
				filters={
					"type": "عهدة سيارات خارجية", 
					"reference_doctype": "External Car Entry",
					"reference_name": self.name
				}, 
				fields=["name"]
			)
				
			# Delete all existing payables of this type first
			for payable in existing_payables:
				try:
					frappe.delete_doc("Payables", payable.name)
				except Exception as e:
					frappe.log_error(f"Error deleting existing advance payable {payable.name}: {str(e)}")
			
			# Clear the advance_entry field
			frappe.db.set_value("External Car Entry", self.name, "advance_entry", "")
			
			# If advance_amount is 0 or negative, don't create new payable
			if not self.advance_amount or self.advance_amount <= 0:
				delattr(self, '_creating_advance_payable')
				return
			
			# IMPORTANT: Always use advance_amount, never nolon_amount
			# Validate that we're using the correct field
			advance_amount_value = float(self.advance_amount)
			
			# Log a warning if advance_amount equals nolon_amount (potential user error)
			if self.nolon_amount and abs(advance_amount_value - float(self.nolon_amount)) < 0.01:
				frappe.log_error(
					f"External Car Entry {self.name}: advance_amount ({advance_amount_value}) equals nolon_amount ({self.nolon_amount}). "
					"Please verify this is intentional.",
					"Advance Amount Equals Nolon Amount"
				)
			
			# Create new Payable for external car advance
			# Get default cash/bank for external car advances
			default_cashbank = frappe.db.get_value("Cash and Banks", 
				{"vault": ["like", "%عهدة%"]}, "name")
			
			if not default_cashbank:
				# If no specific advance cash/bank found, get the first one
				default_cashbank = frappe.db.get_value("Cash and Banks", {}, "name")
			
			if not default_cashbank:
				frappe.throw("No Cash/Bank found. Please create a Cash and Banks record first.")
			
			payable_doc = frappe.new_doc("Payables")
			payable_doc.date = self.date or frappe.utils.today()
			payable_doc.type = "عهدة سيارات خارجية"
			payable_doc.cashbank = default_cashbank
			# CRITICAL: Always use advance_amount field, never nolon_amount
			payable_doc.amount = advance_amount_value
			payable_doc.reference_doctype = "External Car Entry"
			payable_doc.reference_name = self.name
			
			# Set related fields if provided
			if self.subcontractor:
				payable_doc.subcontractor = self.subcontractor
			if self.driver:
				payable_doc.driver = self.driver
			
			payable_doc.insert()
			
			# Update the advance_entry field with the created payable
			frappe.db.set_value("External Car Entry", self.name, "advance_entry", payable_doc.name)
			
			# Remove the flag
			delattr(self, '_creating_advance_payable')
			
		except Exception as e:
			# Remove the flag in case of error
			if hasattr(self, '_creating_advance_payable'):
				delattr(self, '_creating_advance_payable')
			frappe.log_error(f"Error creating/updating external car advance payable for External Car Entry {self.name}: {str(e)}")
			frappe.throw(f"Error creating/updating external car advance payable: {str(e)}")
	
	def calculate_amount_from_price_list(self):
		"""Calculate amount from price list based on nolon and territory"""
		if not self.nolon or not self.territory:
			return
		
		try:
			# Get the Price List per territory document (it's a single document)
			price_list_doc = frappe.get_doc("Price List per territory")
			
			# Get amount from subcontractor_price_table for contractor type
			amount = self.get_amount_from_table(
				price_list_doc.subcontractor_price_table, 
				self.nolon, 
				self.territory
			)
			
			# Set the auto freight price field with the calculated amount
			self.auto_freight_price = amount
			
			if amount is not None:
				self.nolon_amount = amount
				self.set("__ignore_price_list", 0)
				
		except Exception as e:
			frappe.log_error(f"Error calculating amount for External Car Entry {self.name}: {str(e)}")
			# Set auto freight price to 0 on error
			self.auto_freight_price = 0
	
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
	
	def on_trash(self):
		"""Delete related expense payables and receivables when car entry is deleted"""
		# Delete all expense payables related to this external car entry
		expense_payables = frappe.get_all("Payables", 
			filters={
				"type": "مصروفات",
				"reference_doctype": "External Car Entry",
				"reference_name": self.name
			}, 
			fields=["name"]
		)
		
		for payable in expense_payables:
			try:
				frappe.delete_doc("Payables", payable.name)
			except Exception as e:
				frappe.log_error(f"Error deleting expense payable {payable.name}: {str(e)}")
		
		# Delete external car advance payables
		advance_payables = frappe.get_all("Payables", 
			filters={
				"type": "عهدة سيارات خارجية",
				"reference_doctype": "External Car Entry",
				"reference_name": self.name
			}, 
			fields=["name"]
		)
		
		for payable in advance_payables:
			try:
				frappe.delete_doc("Payables", payable.name)
			except Exception as e:
				frappe.log_error(f"Error deleting external car advance payable {payable.name}: {str(e)}")
		
		# Delete external car settlement payables
		settlement_payables = frappe.get_all("Payables", 
			filters={
				"type": "تصفية سيارات خارجية",
				"reference_doctype": "External Car Entry",
				"reference_name": self.name
			}, 
			fields=["name"]
		)
		
		for payable in settlement_payables:
			try:
				frappe.delete_doc("Payables", payable.name)
			except Exception as e:
				frappe.log_error(f"Error deleting external car settlement payable {payable.name}: {str(e)}")
		
		# Delete all company receivables related to this external car entry
		company_receivables = frappe.get_all("Receivables", 
			filters={
				"type": "عهدة مستخلص",
				"reference_doctype": "External Car Entry",
				"reference_name": self.name
			}, 
			fields=["name"]
		)
		
		for receivable in company_receivables:
			try:
				frappe.delete_doc("Receivables", receivable.name)
			except Exception as e:
				frappe.log_error(f"Error deleting company receivable {receivable.name}: {str(e)}")
	
	def on_cancel(self):
		"""Handle cancellation of external car entry"""
		# Optionally, you can add logic here to handle cancelled car entries
		# For example, you might want to mark related payables as cancelled
		pass
	
	def on_submit(self):
		"""Handle submission of external car entry"""
		# Optionally, you can add logic here to handle submitted car entries
		# For example, you might want to prevent further modifications to related payables
		pass


@frappe.whitelist()
def calculate_amount_from_price_list(doc_name, nolon, territory, type):
	"""Server method to calculate amount from price list - called from client-side"""
	try:
		# Get the Price List per territory document (it's a single document)
		price_list_doc = frappe.get_doc("Price List per territory")
		
		# Get amount from subcontractor_price_table for contractor type
		amount = get_amount_from_table_data(
			price_list_doc.subcontractor_price_table, 
			nolon, 
			territory
		)
		
		return {"amount": amount, "auto_freight_price": amount}
		
	except Exception as e:
		frappe.log_error(f"Error calculating amount from price list: {str(e)}")
		return {"amount": 0, "auto_freight_price": 0}


def get_amount_from_table_data(table_data, nolon, territory):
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


@frappe.whitelist()
def get_auto_freight_price(nolon, territory):
	"""Get auto freight price for debugging purposes"""
	try:
		# Get the Price List per territory document (it's a single document)
		price_list_doc = frappe.get_doc("Price List per territory")
		
		# Get amount from subcontractor_price_table for contractor type
		amount = get_amount_from_table_data(
			price_list_doc.subcontractor_price_table, 
			nolon, 
			territory
		)
		
		return {"auto_freight_price": amount}
		
	except Exception as e:
		frappe.log_error(f"Error getting auto freight price: {str(e)}")
		return {"auto_freight_price": 0}


@frappe.whitelist()
def create_automatic_driver_advance(car_entry_name, driver, amount):
	"""Create automatic driver advance with default cash/bank"""
	try:
		# Check if a payable already exists for this external car entry and driver
		existing_payable = frappe.get_all("Payables", 
			filters={
				"type": "عهدة سائق",
				"driver": driver,
				"reference_doctype": "External Car Entry",
				"reference_name": car_entry_name,
				"docstatus": ["!=", 2]  # Exclude cancelled documents
			},
			fields=["name", "amount"]
		)
		
		if existing_payable:
			# Return existing payable name instead of creating duplicate
			frappe.log_error(f"Driver advance already exists for External Car Entry {car_entry_name} and Driver {driver}: {existing_payable[0].name}")
			return {"payable_name": existing_payable[0].name, "existing": True}
		
		# Get default cash/bank for driver advances
		default_cashbank = frappe.db.get_value("Cash and Banks", 
			{"vault": ["like", "%عهدة%"]}, "name")
		
		if not default_cashbank:
			# If no specific advance cash/bank found, get the first one
			default_cashbank = frappe.db.get_value("Cash and Banks", {}, "name")
		
		if not default_cashbank:
			frappe.throw("No Cash/Bank found. Please create a Cash and Banks record first.")
		
		# Create new Payable for driver advance
		payable_doc = frappe.new_doc("Payables")
		payable_doc.date = frappe.utils.today()
		payable_doc.type = "عهدة سائق"
		payable_doc.cashbank = default_cashbank
		payable_doc.amount = float(amount) if amount else 0
		payable_doc.driver = driver
		payable_doc.reference_doctype = "External Car Entry"
		payable_doc.reference_name = car_entry_name
		
		payable_doc.insert()
		
		return {"payable_name": payable_doc.name, "existing": False}
		
	except Exception as e:
		frappe.log_error(f"Error creating automatic driver advance for External Car Entry {car_entry_name}: {str(e)}")
		frappe.throw(f"Error creating automatic driver advance: {str(e)}")


@frappe.whitelist()
def create_company_customer_advance(car_entry_name, type, cashbank, amount, subcontractor=None, customer=None):
	"""Create company advance with popup"""
	try:
		# Create new Receivable
		receivable_doc = frappe.new_doc("Receivables")
		receivable_doc.date = frappe.utils.today()
		receivable_doc.cashbank = cashbank
		receivable_doc.amount = float(amount) if amount else 0
		receivable_doc.reference_doctype = "External Car Entry"
		receivable_doc.reference_name = car_entry_name
		
		# Set type and related fields for company type
		receivable_doc.type = "عهدة مقاول"
		receivable_doc.subcontractor = subcontractor
		
		receivable_doc.insert()
		
		return {"receivable_name": receivable_doc.name}
		
	except Exception as e:
		frappe.log_error(f"Error creating company advance for External Car Entry {car_entry_name}: {str(e)}")
		frappe.throw(f"Error creating company advance: {str(e)}")


@frappe.whitelist()
def fetch_default_expenses(type):
	"""Fetch default expenses from Car Entry Expenses for company type"""
	try:
		# Get the Car Entry Expenses document (it's a single document)
		car_entry_expenses_doc = frappe.get_doc("Car Entry Expenses")
		
		expenses = []
		
		# Get expenses from subcontractor_expenses_table for company type
		if car_entry_expenses_doc.subcontractor_expenses_table:
			for row in car_entry_expenses_doc.subcontractor_expenses_table:
				expenses.append({
					"expense": row.expense,
					"expense_amount": row.expense_amount
				})
		
		return {"expenses": expenses}
		
	except Exception as e:
		frappe.log_error(f"Error fetching default expenses for company type: {str(e)}")
		return {"expenses": []}


@frappe.whitelist()
def get_expense_payables_summary(car_entry_name):
	"""Get summary of expense payables created for an external car entry"""
	try:
		payables = frappe.get_all("Payables", 
			filters={
				"type": "مصروفات",
				"reference_doctype": "External Car Entry",
				"reference_name": car_entry_name
			}, 
			fields=["name", "expenses", "amount", "date"]
		)
		
		return {"payables": payables}
		
	except Exception as e:
		frappe.log_error(f"Error getting expense payables summary for External Car Entry {car_entry_name}: {str(e)}")
		return {"payables": []}


@frappe.whitelist()
def get_company_receivables_summary(car_entry_name):
	"""Get summary of company receivables created for an external car entry"""
	try:
		receivables = frappe.get_all("Receivables", 
			filters={
				"type": "عهدة مستخلص",
				"reference_doctype": "External Car Entry",
				"reference_name": car_entry_name
			}, 
			fields=["name", "amount", "date"]
		)
		
		return {"receivables": receivables}
		
	except Exception as e:
		frappe.log_error(f"Error getting company receivables summary for External Car Entry {car_entry_name}: {str(e)}")
		return {"receivables": []}


@frappe.whitelist()
def create_expense_payables_manually(car_entry_name):
	"""Manually create expense payables for an external car entry"""
	try:
		car_entry = frappe.get_doc("External Car Entry", car_entry_name)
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
		frappe.log_error(f"Error manually creating expense payables for External Car Entry {car_entry_name}: {str(e)}")
		return {"success": False, "error": str(e)}


@frappe.whitelist()
def create_external_car_advance_payable_manually(car_entry_name):
	"""Manually create external car advance payable for an external car entry"""
	try:
		car_entry = frappe.get_doc("External Car Entry", car_entry_name)
		car_entry.create_external_car_advance_payable()
		
		return {"success": True, "message": "تم إنشاء عهدة السيارة الخارجية بنجاح"}
		
	except Exception as e:
		frappe.log_error(f"Error manually creating external car advance payable for External Car Entry {car_entry_name}: {str(e)}")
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
				"type": "عهدة سائق"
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
				"type": "مصروفات"
			}, 
			fields=["amount", "type", "name", "date"]
		)
		for rec in driver_expenses:
			total_driver_expenses += float(rec.amount)
		
		driver_balance =  total_payables - total_driver_expenses
		
		
		return {"balance": driver_balance}
		
	except Exception as e:
		frappe.log_error(f"Error calculating driver balance for driver {driver}: {str(e)}")
		return {"balance": 0, "details": {}}


@frappe.whitelist()
def get_subcontractor_from_company(company_name):
	"""Get subcontractor associated with company name"""
	try:
		if not company_name:
			return {"subcontractor": None}
		
		# Look for subcontractor with the same name as company
		subcontractor = frappe.db.get_value("Subcontractor", 
			{"name": company_name}, "name")
		
		if subcontractor:
			return {"subcontractor": subcontractor}
		
		# If not found, look for subcontractor with similar name
		subcontractors = frappe.get_all("Subcontractor", 
			filters={"name": ["like", f"%{company_name}%"]}, 
			fields=["name"])
		
		if subcontractors:
			return {"subcontractor": subcontractors[0].name}
		
		return {"subcontractor": None}
		
	except Exception as e:
		frappe.log_error(f"Error getting subcontractor for company {company_name}: {str(e)}")
		return {"subcontractor": None}


@frappe.whitelist()
def create_external_car_settlement_payable_manually(car_entry_name, amount, description=""):
	"""Manually create external car settlement payable with custom amount"""
	try:
		if not car_entry_name:
			frappe.throw("Car Entry name is required")
		
		if not amount or float(amount) <= 0:
			frappe.throw("Amount must be greater than zero")
		
		# Get the external car entry document
		car_entry = frappe.get_doc("External Car Entry", car_entry_name)
		
		# Check if settlement payable already exists for this car entry
		existing_payables = frappe.get_all("Payables", 
			filters={
				"type": "تصفية سيارات خارجية",
				"reference_doctype": "External Car Entry",
				"reference_name": car_entry_name,
				"docstatus": ["!=", 2]  # Exclude cancelled documents
			},
			fields=["name"]
		)
		
		if existing_payables:
			if len(existing_payables) > 1:
				frappe.throw(f"Multiple settlement payables already exist for this car entry. Please delete them first: {', '.join([p.name for p in existing_payables])}")
			else:
				frappe.throw(f"Settlement payable already exists for this car entry: {existing_payables[0].name}. Please delete the existing one first if you want to create a new one.")
		
		# Get default cash/bank for external car settlement
		default_cashbank = frappe.db.get_value("Cash and Banks", 
			{"vault": ["like", "%عهدة%"]}, "name")
		
		if not default_cashbank:
			# If no specific advance cash/bank found, get the first one
			default_cashbank = frappe.db.get_value("Cash and Banks", {}, "name")
		
		if not default_cashbank:
			frappe.throw("No Cash/Bank found. Please create a Cash and Banks record first.")
		
		# Create new Payable for external car settlement
		payable_doc = frappe.new_doc("Payables")
		payable_doc.date = car_entry.date or frappe.utils.today()
		payable_doc.type = "تصفية سيارات خارجية"
		payable_doc.cashbank = default_cashbank
		payable_doc.amount = float(amount)
		payable_doc.reference_doctype = "External Car Entry"
		payable_doc.reference_name = car_entry_name
		
		# Set related fields if provided
		if car_entry.subcontractor:
			payable_doc.subcontractor = car_entry.subcontractor
		if car_entry.driver:
			payable_doc.driver = car_entry.driver
		
		# Add description if provided
		if description:
			payable_doc.notes = description
		
		payable_doc.insert()
		
		return {"success": True, "payable_name": payable_doc.name}
		
	except Exception as e:
		frappe.log_error(f"Error manually creating external car settlement payable for External Car Entry {car_entry_name}: {str(e)}")
		return {"success": False, "error": str(e)}


@frappe.whitelist()
def cleanup_duplicate_settlement_payables(car_entry_name):
	"""Clean up duplicate settlement payables for a car entry (helper method)"""
	try:
		if not car_entry_name:
			frappe.throw("Car Entry name is required")
		
		# Get all settlement payables for this car entry
		existing_payables = frappe.get_all("Payables", 
			filters={
				"type": "تصفية سيارات خارجية",
				"reference_doctype": "External Car Entry",
				"reference_name": car_entry_name,
				"docstatus": ["!=", 2]  # Exclude cancelled documents
			},
			fields=["name", "amount", "date"],
			order_by="creation desc"
		)
		
		if len(existing_payables) <= 1:
			return {"success": True, "message": "No duplicates found", "count": len(existing_payables)}
		
		# Keep the most recent one, delete the rest
		payable_to_keep = existing_payables[0]
		payables_to_delete = existing_payables[1:]
		
		deleted_count = 0
		for payable in payables_to_delete:
			try:
				frappe.delete_doc("Payables", payable.name)
				deleted_count += 1
			except Exception as e:
				frappe.log_error(f"Error deleting duplicate settlement payable {payable.name}: {str(e)}")
		
		return {
			"success": True, 
			"message": f"Cleaned up {deleted_count} duplicate settlement payables. Kept: {payable_to_keep.name}",
			"deleted_count": deleted_count,
			"kept_payable": payable_to_keep.name
		}
		
	except Exception as e:
		frappe.log_error(f"Error cleaning up duplicate settlement payables for External Car Entry {car_entry_name}: {str(e)}")
		return {"success": False, "error": str(e)}


@frappe.whitelist()
def get_external_car_payment_status(car_entry_name):
	"""Return total, paid, and outstanding amounts for an external car entry"""
	if not car_entry_name:
		frappe.throw("External Car Entry name is required")

	car_entry = frappe.get_doc("External Car Entry", car_entry_name)
	car_entry.update_totals_and_payments()

	frappe.db.set_value(
		"External Car Entry",
		car_entry.name,
		{
			"total_external_amount": car_entry.total_external_amount,
			"paid_amount": car_entry.paid_amount,
			"outstanding_amount": car_entry.outstanding_amount
		},
		update_modified=False
	)

	return {
		"total_amount": car_entry.total_external_amount,
		"paid_amount": car_entry.paid_amount,
		"outstanding_amount": car_entry.outstanding_amount
	}


@frappe.whitelist()
def create_external_car_payment(car_entry_name, amount, cashbank, date=None, notes=None):
	"""Create a payment (payable) entry for an external car entry"""
	try:
		if not car_entry_name:
			frappe.throw("External Car Entry name is required")

		amount = flt(amount)
		if amount <= 0:
			frappe.throw("Amount must be greater than zero")

		if not cashbank:
			frappe.throw("Cash/Bank is required")

		car_entry = frappe.get_doc("External Car Entry", car_entry_name)

		receivable_doc = frappe.new_doc("Payables")
		receivable_doc.date = date or car_entry.date or frappe.utils.today()
		receivable_doc.type = "تصفية سيارات خارجية"
		receivable_doc.cashbank = cashbank
		receivable_doc.amount = amount
		if car_entry.company_name:
			receivable_doc.company_name = car_entry.company_name
		if car_entry.subcontractor:
			receivable_doc.subcontractor = car_entry.subcontractor
		receivable_doc.reference_doctype = "External Car Entry"
		receivable_doc.reference_name = car_entry_name
		if notes:
			receivable_doc.notes = notes

		receivable_doc.insert()

		car_entry.update_totals_and_payments()
		frappe.db.set_value(
			"External Car Entry",
			car_entry.name,
			{
				"total_external_amount": car_entry.total_external_amount,
				"paid_amount": car_entry.paid_amount,
				"outstanding_amount": car_entry.outstanding_amount
			},
			update_modified=False
		)
		return {
			"success": True,
			"receivable_name": receivable_doc.name,
			"paid_amount": car_entry.paid_amount,
			"outstanding_amount": car_entry.outstanding_amount
		}
	except Exception as e:
		frappe.log_error(message=f"Error creating payment for External Car Entry {car_entry_name}: {str(e)}", title="External Car Payment")
		return {
			"success": False,
			"error": str(e)
		}



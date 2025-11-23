# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt
from frappe.model.document import Document
from datetime import timedelta


class Payables(Document):
	def autoname(self):
		if not self.naming_series:
			self.naming_series = "PAY-.MM.-.DD.-"
		self.name = frappe.model.naming.make_autoname(self.naming_series, "Payables")

	def validate(self):
		self.validate_amount()
		self.validate_car_reference()
		self.validate_driver_commission_settlement()
		self.validate_duplicate_records()
		self.calculate_driver_balance_for_commission()

	def validate_amount(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("المبلغ يجب أن يكون أكبر من صفر"))

	def validate_driver_commission_settlement(self):
		"""Validate commission settlement specific fields"""
		if self.type == "قومسيون":
			if not self.driver:
				frappe.throw(_("يجب تحديد السائق لتسوية القومسيون"))
			if not self.date:
				frappe.throw(_("يجب تحديد التاريخ لتسوية القومسيون"))
			if flt(self.amount) < 0:
				frappe.throw(_("مبلغ تسوية القومسيون لا يمكن أن يكون سالباً"))

	def validate_car_reference(self):
		if self.type == "وصل تحت حساب سيارة" and not self.car:
			frappe.throw(_("يجب تحديد السيارة لوصل تحت حساب سيارة"))

	def validate_duplicate_records(self):
		"""Validate and prevent duplicate payable records"""
		if not self.driver or not self.amount or not self.type:
			return
		
		# Build filters for duplicate check
		filters = {
			"driver": self.driver,
			"amount": self.amount,
			"type": self.type,
			"docstatus": ["!=", 2]  # Exclude cancelled documents
		}
		
		# Add reference-specific filters for better duplicate detection
		if self.reference_doctype and self.reference_name:
			filters["reference_doctype"] = self.reference_doctype
			filters["reference_name"] = self.reference_name
		
		# Exclude current document if updating
		if not self.is_new():
			filters["name"] = ["!=", self.name]
		
		# Check for existing duplicates
		existing_payables = frappe.get_all("Payables", 
			filters=filters,
			fields=["name", "date", "type", "reference_doctype", "reference_name"]
		)
		
		if existing_payables:
			duplicate_info = []
			for dup in existing_payables:
				duplicate_info.append(f"• {dup.name} - {dup.date} - {dup.type}")
				if dup.reference_doctype and dup.reference_name:
					duplicate_info[-1] += f" - المرجع: {dup.reference_doctype} - {dup.reference_name}"
			
			message = f"""المبلغ: {self.amount}
النوع: {self.type}
السجلات المكررة:
{chr(10).join(duplicate_info)}"""
			
			frappe.throw(_(message), title=_("سجل مكرر"))

	def calculate_driver_balance_for_commission(self):
		"""Calculate and set driver balance up to the settlement date for commission entries"""
		if self.type == "قومسيون" and self.driver and self.date:
			balance_info = self.get_driver_balance_up_to_date(self.driver, self.date)
			self.driver_balance = balance_info.get('balance', 0)

	def get_driver_balance_up_to_date(self, driver, as_of_date):
		"""Calculate driver balance up to a specific date"""
		try:
			# Get all car entries for the driver up to the date
			car_entries = frappe.get_all("Car Entry",
				filters={
					"driver": driver,
					"date": ["<=", as_of_date],
					"docstatus": 1  # Only submitted entries
				},
				fields=["name", "nolon_amount", "driver_advance_amount", "date"]
			)

			# Calculate total commission (15% of nolon for each car entry)
			total_commission = 0
			for entry in car_entries:
				if entry.nolon_amount:
					commission = flt(entry.nolon_amount) * 0.15  # 15% commission
					total_commission += commission

			# Get total driver advances up to the date
			total_advances = frappe.get_all("Payables",
				filters={
					"driver": driver,
					"type": "عهدة سائق",
					"date": ["<=", as_of_date],
					"docstatus": 1
				},
				fields=["amount"]
			)
			total_advance_amount = sum([flt(adv.amount) for adv in total_advances])

			# Get total driver expenses up to the date
			total_expenses = frappe.get_all("Payables",
				filters={
					"driver": driver,
					"type": "مصروفات",
					"date": ["<=", as_of_date],
					"docstatus": 1
				},
				fields=["amount"]
			)
			total_expense_amount = sum([flt(exp.amount) for exp in total_expenses])

			# Get total commission settlements up to the date (to avoid double counting)
			total_commission_settlements = frappe.get_all("Payables",
				filters={
					"driver": driver,
					"type": "قومسيون",
					"date": ["<=", as_of_date],
					"docstatus": 1
				},
				fields=["amount"]
			)
			total_settlement_amount = sum([flt(settlement.amount) for settlement in total_commission_settlements])

			# Calculate balance: Commission - Advances - Expenses - Previous Settlements
			balance = total_commission - total_advance_amount - total_expense_amount - total_settlement_amount

			return {
				"balance": balance,
				"total_commission": total_commission,
				"total_advances": total_advance_amount,
				"total_expenses": total_expense_amount,
				"total_settlements": total_settlement_amount,
				"car_entries_count": len(car_entries)
			}

		except Exception as e:
			frappe.log_error(f"Error calculating driver balance for {driver} up to {as_of_date}: {str(e)}")
			return {"balance": 0}

	def on_submit(self):
		"""Handle submission based on type"""
		if self.type == "قومسيون":
			self.create_commission_settlement_ledger_entry()
		else:
			self.create_standard_ledger_entry()

	def create_commission_settlement_ledger_entry(self):
		"""Create ledger entry for commission settlement"""
		try:
			ledger_entry = frappe.new_doc("Party Balance Ledger")
			ledger_entry.posting_date = self.date
			ledger_entry.party_type = "Driver"
			ledger_entry.party = self.driver
			ledger_entry.voucher_type = "Payables"
			ledger_entry.voucher_no = self.name
			ledger_entry.debit = 0
			ledger_entry.credit = self.amount
			ledger_entry.remarks = f"تسوية قومسيون سائق - {self.name}"
			ledger_entry.company = frappe.defaults.get_global_default('company')
			ledger_entry.insert()
			ledger_entry.submit()
		except Exception as e:
			frappe.log_error(f"Error creating commission settlement ledger entry: {str(e)}")
			frappe.throw(f"Error creating ledger entry: {str(e)}")

	def create_standard_ledger_entry(self):
		"""Create standard ledger entry for other payable types"""
		try:
			ledger_entry = frappe.new_doc("Party Balance Ledger")
			ledger_entry.posting_date = self.date
			
			# Set party type based on payable type
			if self.type in ["عهدة سائق", "قومسيون"]:
				ledger_entry.party_type = "Driver"
				ledger_entry.party = self.driver
			elif self.type in ["عهدة مقاول", "مدفوعات", "مصروفات"]:
				ledger_entry.party_type = "Contractor"
				ledger_entry.party = self.subcontractor
			
			ledger_entry.voucher_type = "Payables"
			ledger_entry.voucher_no = self.name
			ledger_entry.debit = self.amount
			ledger_entry.credit = 0
			ledger_entry.remarks = f"{self.type} - {self.name}"
			ledger_entry.company = frappe.defaults.get_global_default('company')
			ledger_entry.insert()
			ledger_entry.submit()
		except Exception as e:
			frappe.log_error(f"Error creating standard ledger entry: {str(e)}")
			frappe.throw(f"Error creating ledger entry: {str(e)}")

	def on_cancel(self):
		"""Handle cancellation by reversing ledger entries"""
		try:
			ledger_entries = frappe.get_all("Party Balance Ledger", 
				filters={"voucher_type": "Payables", "voucher_no": self.name})
			for entry in ledger_entries:
				ledger = frappe.get_doc("Party Balance Ledger", entry.name)
				ledger.cancel()
		except Exception as e:
			frappe.log_error(f"Error cancelling ledger entries: {str(e)}")
			frappe.throw(f"Error cancelling ledger entries: {str(e)}")


@frappe.whitelist()
def calculate_driver_commission_settlement(driver, settlement_date):
	"""Calculate driver commission settlement amount up to a specific date"""
	try:
		if not driver or not settlement_date:
			return {"error": "Driver and settlement date are required"}

		# Get all car entries for the driver up to the date
		car_entries = frappe.get_all("Car Entry",
			filters={
				"driver": driver,
				"date": ["<=", settlement_date],
				"docstatus": 1
			},
			fields=["name", "nolon_amount", "date"]
		)

		# Calculate total commission (15% of nolon for each car entry)
		total_commission = 0
		commission_details = []
		
		for entry in car_entries:
			if entry.nolon_amount:
				commission = flt(entry.nolon_amount) * 0.15
				total_commission += commission
				commission_details.append({
					"car_entry": entry.name,
					"nolon_amount": entry.nolon_amount,
					"commission": commission,
					"date": entry.date
				})

		# Get total advances and expenses
		total_advances = frappe.get_all("Payables",
			filters={
				"driver": driver,
				"type": "عهدة سائق",
				"date": ["<=", settlement_date],
				"docstatus": 1
			},
			fields=["amount"]
		)
		total_advance_amount = sum([flt(adv.amount) for adv in total_advances])

		total_expenses = frappe.get_all("Payables",
			filters={
				"driver": driver,
				"type": "مصروفات",
				"date": ["<=", settlement_date],
				"docstatus": 1
			},
			fields=["amount"]
		)
		total_expense_amount = sum([flt(exp.amount) for exp in total_expenses])

		# Calculate settlement amount
		settlement_amount = total_commission - total_advance_amount - total_expense_amount

		return {
			"total_commission": total_commission,
			"total_advances": total_advance_amount,
			"total_expenses": total_expense_amount,
			"settlement_amount": settlement_amount,
			"commission_details": commission_details,
			"car_entries_count": len(car_entries)
		}

	except Exception as e:
		frappe.log_error(f"Error calculating driver commission settlement: {str(e)}")
		return {"error": str(e)}


@frappe.whitelist()
def create_commission_settlement_payable(driver, settlement_date, amount):
	"""Create a commission settlement payable entry"""
	try:
		if not driver or not settlement_date or not amount:
			return {"error": "Driver, settlement date, and amount are required"}

		# Get default cash/bank for commission settlements
		default_cashbank = frappe.db.get_value("Cash and Banks", 
			{"vault": ["like", "%قومسيون%"]}, "name")
		
		if not default_cashbank:
			# If no specific commission cash/bank found, get the first one
			default_cashbank = frappe.db.get_value("Cash and Banks", {}, "name")

		if not default_cashbank:
			frappe.throw(_("لم يتم العثور على خزنة أو بنك افتراضي"))

		# Create the payable entry
		payable_doc = frappe.new_doc("Payables")
		payable_doc.type = "قومسيون"
		payable_doc.driver = driver
		payable_doc.date = settlement_date
		payable_doc.amount = flt(amount)
		payable_doc.cashbank = default_cashbank
		payable_doc.insert()

		return {
			"success": True,
			"payable_name": payable_doc.name,
			"message": f"تم إنشاء تسوية قومسيون للسائق {driver}"
		}

	except Exception as e:
		frappe.log_error(f"Error creating commission settlement payable: {str(e)}")
		return {"error": str(e)}


@frappe.whitelist()
def calculate_monthly_commission_settlement(driver, year, month):
	"""Calculate driver commission settlement for a specific month"""
	try:
		if not driver or not year or not month:
			return {"error": "Driver, year, and month are required"}

		# Calculate start and end of month
		from frappe.utils import getdate
		start_date = getdate(f"{year}-{month:02d}-01")  # First day of month (e.g., 2025-08-01)
		
		# Get last day of month (e.g., 2025-08-31)
		if month == 12:
			end_date = getdate(f"{year + 1}-01-01") - timedelta(days=1)
		else:
			end_date = getdate(f"{year}-{month + 1:02d}-01") - timedelta(days=1)

		# Get all car entries for the driver in the specified month
		car_entries = frappe.get_all("Car Entry",
			filters={
				"driver": driver,
				"date": ["between", [start_date, end_date]],
				"docstatus": 1
			},
			fields=["name", "nolon_amount", "date"]
		)

		# Calculate total commission (15% of nolon for each car entry)
		total_commission = 0
		commission_details = []
		
		for entry in car_entries:
			if entry.nolon_amount:
				commission = flt(entry.nolon_amount) * 0.15
				total_commission += commission
				commission_details.append({
					"car_entry": entry.name,
					"nolon_amount": entry.nolon_amount,
					"commission": commission,
					"date": entry.date
				})

		# Get total advances and expenses for the month
		total_advances = frappe.get_all("Payables",
			filters={
				"driver": driver,
				"type": "عهدة سائق",
				"date": ["between", [start_date, end_date]],
				"docstatus": 1
			},
			fields=["amount"]
		)
		total_advance_amount = sum([flt(adv.amount) for adv in total_advances])

		total_expenses = frappe.get_all("Payables",
			filters={
				"driver": driver,
				"type": "مصروفات",
				"date": ["between", [start_date, end_date]],
				"docstatus": 1
			},
			fields=["amount"]
		)
		total_expense_amount = sum([flt(exp.amount) for exp in total_expenses])

		# Get total commission settlements for the month (to avoid double counting)
		total_commission_settlements = frappe.get_all("Payables",
			filters={
				"driver": driver,
				"type": "قومسيون",
				"date": ["between", [start_date, end_date]],
				"docstatus": 1
			},
			fields=["amount"]
		)
		total_settlement_amount = sum([flt(settlement.amount) for settlement in total_commission_settlements])

		# Calculate settlement amount
		settlement_amount = total_commission - total_advance_amount - total_expense_amount - total_settlement_amount

		return {
			"total_commission": total_commission,
			"total_advances": total_advance_amount,
			"total_expenses": total_expense_amount,
			"total_settlements": total_settlement_amount,
			"settlement_amount": settlement_amount,
			"commission_details": commission_details,
			"car_entries_count": len(car_entries),
			"start_date": start_date,
			"end_date": end_date,
			"month": month,
			"year": year
		}

	except Exception as e:
		frappe.log_error(f"Error calculating monthly driver commission settlement: {str(e)}")
		return {"error": str(e)}


@frappe.whitelist()
def calculate_driver_commission_settlement_by_date_range(driver, from_date, to_date):
	"""Calculate driver commission settlement for a specific date range"""
	try:
		if not driver or not from_date or not to_date:
			return {"error": "Driver, from_date, and to_date are required"}

		# Get all car entries for the driver in the specified date range
		car_entries = frappe.get_all("Car Entry",
			filters={
				"driver": driver,
				"date": ["between", [from_date, to_date]]
			},
			fields=["name", "nolon_amount", "date"]
		)

		# Calculate total commission (15% of nolon for each car entry)
		total_commission = 0
		commission_details = []
		
		for entry in car_entries:
			if entry.nolon_amount:
				commission = flt(entry.nolon_amount) * 0.15
				total_commission += commission
				commission_details.append({
					"car_entry": entry.name,
					"nolon_amount": entry.nolon_amount,
					"commission": commission,
					"date": entry.date
				})

		# Get total advances and expenses for the date range
		total_advances = frappe.get_all("Payables",
			filters={
				"driver": driver,
				"type": "عهدة سائق",
				"date": ["between", [from_date, to_date]]
			},
			fields=["amount"]
		)
		total_advance_amount = sum([flt(adv.amount) for adv in total_advances])

		total_expenses = frappe.get_all("Payables",
			filters={
				"driver": driver,
				"type": "مصروفات",
				"date": ["between", [from_date, to_date]]
			},
			fields=["amount"]
		)
		total_expense_amount = sum([flt(exp.amount) for exp in total_expenses])

		# Get total commission settlements for the date range (to avoid double counting)
		total_commission_settlements = frappe.get_all("Payables",
			filters={
				"driver": driver,
				"type": "قومسيون",
				"date": ["between", [from_date, to_date]]
			},
			fields=["amount"]
		)
		total_settlement_amount = sum([flt(settlement.amount) for settlement in total_commission_settlements])

		# Calculate settlement amount
		settlement_amount = total_commission - total_advance_amount - total_expense_amount - total_settlement_amount

		return {
			"total_commission": total_commission,
			"total_advances": total_advance_amount,
			"total_expenses": total_expense_amount,
			"total_settlements": total_settlement_amount,
			"settlement_amount": settlement_amount,
			"commission_details": commission_details,
			"car_entries_count": len(car_entries),
			"from_date": from_date,
			"to_date": to_date
		}

	except Exception as e:
		frappe.log_error(f"Error calculating driver commission settlement by date range: {str(e)}")
		return {"error": str(e)}


@frappe.whitelist()
def get_company_name_from_car_entry(car_entry_name):
	"""Get company name from external car entry"""
	try:
		if not car_entry_name:
			return {"company_name": None}
		
		car_entry = frappe.get_doc("External Car Entry", car_entry_name)
		return {"company_name": car_entry.company_name}
		
	except Exception as e:
		frappe.log_error(f"Error getting company name from car entry {car_entry_name}: {str(e)}")
		return {"company_name": None}


@frappe.whitelist()
def check_duplicate_payable(driver, amount, type, reference_doctype=None, reference_name=None, exclude_name=None):
	"""Check for duplicate payables with same criteria"""
	try:
		# Build filters for duplicate check
		filters = {
			"driver": driver,
			"amount": amount,
			"type": type,
			"docstatus": ["!=", 2]  # Exclude cancelled documents
		}
		
		# Add reference-specific filters
		if reference_doctype and reference_name:
			filters["reference_doctype"] = reference_doctype
			filters["reference_name"] = reference_name
		
		# Exclude specific document if provided
		if exclude_name:
			filters["name"] = ["!=", exclude_name]
		
		# Check for existing duplicates
		existing_payables = frappe.get_all("Payables", 
			filters=filters,
			fields=["name", "date", "type", "reference_doctype", "reference_name"]
		)
		
		return {
			"has_duplicates": len(existing_payables) > 0,
			"duplicates": existing_payables
		}
		
	except Exception as e:
		frappe.log_error(f"Error checking duplicate payables: {str(e)}")
		return {"has_duplicates": False, "duplicates": []}

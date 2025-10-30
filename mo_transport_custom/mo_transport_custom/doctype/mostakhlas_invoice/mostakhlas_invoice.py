# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class MostakhlasInvoice(Document):
	def on_update(self):
		"""Create or update receivable entry when the invoice is saved"""
		self.create_or_update_receivable_entry()

	@frappe.whitelist()
	def create_or_update_receivable_entry(self):
		"""Create or update receivable entry when recieved_amount changes"""
		if not self.customer or not self.recieved_amount:
			return

		# If we have a receivable name stored, update the existing record
		if self.recievable:
			self.update_receivable_entry()
		else:
			# Create new receivable
			self.create_receivable_entry()

	def create_receivable_entry(self):
		"""Create a new receivable entry with customer name, amount and type 'مقبوضات مستخلص'"""
		try:
			# Create new receivable entry
			receivable = frappe.new_doc("Receivables")
			receivable.date = frappe.utils.today()
			receivable.type = "مقبوضات مستخلص"
			receivable.amount = self.recieved_amount
			receivable.company_name = self.customer
			receivable.reference_doctype = "Mostakhlas Invoice"
			receivable.reference_name = self.name
			
			# The cashbank field has a default value of "العقدة اليومية" in the doctype
			# so it will be automatically set
			
			receivable.insert()
			receivable.submit()
			
			# Store the receivable name in self.recievable and mark as created
			self.recievable = receivable.name
			self.receivable_created = 1
			
			frappe.msgprint(
				f"Receivable entry {receivable.name} created successfully for amount {self.recieved_amount}",
				indicator="green",
				alert=True
			)
			
		except Exception as e:
			frappe.log_error(f"Error creating receivable entry for Mostakhlas Invoice {self.name}: {str(e)}")
			frappe.throw(f"Failed to create receivable entry: {str(e)}")

	def update_receivable_entry(self):
		"""Update existing receivable entry when recieved_amount changes"""
		if not self.recievable or not self.recieved_amount:
			return

		try:
			# Get the existing receivable record from self.recievable
			receivable = frappe.get_doc("Receivables", self.recievable)
			
			# Check if amount has actually changed
			if receivable.amount == self.recieved_amount:
				return
			
			# Update the amount value
			old_amount = receivable.amount
			receivable.amount = self.recieved_amount
			receivable.save(ignore_permissions=True)
			
			frappe.msgprint(
				f"Receivable entry {receivable.name} updated from {old_amount} to {self.recieved_amount}",
				indicator="blue",
				alert=True
			)
			
		except Exception as e:
			frappe.log_error(f"Error updating receivable entry {self.recievable} for Mostakhlas Invoice {self.name}: {str(e)}")
			frappe.throw(f"Failed to update receivable entry: {str(e)}")

	def _clear_child_tables(self) -> None:
		self.set("mi_nolon_table", [])
		self.set("car_entry_expenses_table", [])

	def _populate_nolon_from_car_entries(self) -> float:
		"""Fill MI Nolon Table from Car Entry rows that match policy number.

		Returns total nolon amount.
		"""
		if not self.policy_number:
			return 0.0

		car_entries = frappe.get_all(
			"Car Entry",
			filters={"policy_no": self.policy_number,"customer":self.customer},
			fields=["nolon", "territory", "nolon_amount"],
		)

		total_nolon_amount = 0.0
		for ce in car_entries:
			row = self.append("mi_nolon_table", {})
			row.item = ce.get("nolon")
			row.territory = ce.get("territory")
			row.nolon_amount = float(ce.get("nolon_amount") or 0)
			total_nolon_amount += float(ce.get("nolon_amount") or 0)

		return total_nolon_amount

	def _populate_expenses_from_payables(self) -> float:
		"""Fill Car Entry Expenses Table from Payables with same policy number.

		Considers type == "مصروفات مكاتب" and uses the expense field present.
		Returns total expenses amount.
		"""
		if not self.policy_number:
			return 0.0

		payables = frappe.get_all(
			"Payables",
			filters={
				"type": "مصروفات مكاتب",
				"policy_number": self.policy_number,
			},
			fields=["amount", "expenses_1", "expense_2"],
		)

		total_expenses_amount = 0.0
		for p in payables:
			row = self.append("car_entry_expenses_table", {})
			# Prefer explicit expense_2 for this type, fallback to expenses_1
			expense_link = p.get("expense_2") or p.get("expenses_1")
			row.expense = expense_link
			row.expense_amount = float(p.get("amount") or 0)
			total_expenses_amount += float(p.get("amount") or 0)

		return total_expenses_amount

	def _populate_expenses_from_car_entries(self) -> float:
		"""Fill Car Entry Expenses Table from Car Entry records with same policy number.

		Only includes expenses that don't exist in Payables for the same policy number.
		Returns total expenses amount.
		"""
		if not self.policy_number:
			return 0.0

		# Get existing expenses from Payables for this policy number
		existing_payable_expenses = frappe.get_all(
			"Payables",
			filters={
				"type": "مصروفات مكاتب",
				"policy_number": self.policy_number,
			},
			fields=["expenses_1", "expense_2"],
		)

		# Create a set of existing expense names for quick lookup
		existing_expenses = set()
		for p in existing_payable_expenses:
			if p.get("expense_2"):
				existing_expenses.add(p.get("expense_2"))
			if p.get("expenses_1"):
				existing_expenses.add(p.get("expenses_1"))

		# Get Car Entry records with same policy number
		car_entries = frappe.get_all(
			"Car Entry",
			filters={"policy_no": self.policy_number},
			fields=["name"],
		)

		# Get all expense entries from Car Entry Expenses Table for these car entries
		car_entry_names = [ce.get("name") for ce in car_entries]
		if not car_entry_names:
			return 0.0

		expense_entries = frappe.get_all(
			"Car Entry Expenses Table",
			filters={
				"parent": ["in", car_entry_names],
				"parenttype": "Car Entry"
			},
			fields=["expense", "expense_amount"],
		)

		total_expenses_amount = 0.0
		for expense_entry in expense_entries:
			if not expense_entry.expense or not expense_entry.expense_amount:
				continue

			# Only add if this expense doesn't exist in Payables
			if expense_entry.expense not in existing_expenses:
				row = self.append("car_entry_expenses_table", {})
				row.expense = expense_entry.expense
				row.expense_amount = float(expense_entry.expense_amount or 0)
				total_expenses_amount += float(expense_entry.expense_amount or 0)

		return total_expenses_amount

	def _calculate_customer_advances_from_receivables(self) -> float:
		"""Calculate total customer advance amount from Receivables with type 'عهدة مستخلص' and policy_number.

		Returns total advance amount.
		"""
		if not self.policy_number or not self.customer:
			return 0.0

		# Get all Car Entry records with the same policy number and customer
		car_entries = frappe.get_all(
			"Car Entry",
			filters={
				"policy_no": self.policy_number,
				"customer": self.customer
			},
			fields=["name"]
		)

		if not car_entries:
			return 0.0

		# Get all Receivables with type 'عهدة مستخلص' that are linked to these Car Entries
		car_entry_names = [ce.get("name") for ce in car_entries]
		
		receivables = frappe.get_all(
			"Receivables",
			filters={
				"type": "عهدة مستخلص",
				"car_entry_customer": ["in", car_entry_names]
			},
			fields=["amount"]
		)

		total_advance_amount = 0.0
		for receivable in receivables:
			total_advance_amount += float(receivable.get("amount") or 0)

		return total_advance_amount

	@frappe.whitelist()
	def get_invoices(self):
		"""Server method invoked by the form button.

		- Loads Car Entries and Payables with the same policy number
		- Populates child tables including customer advances
		- Computes `amount`, `total_advance`, `total_expenses`, and `total_amount`
		"""
		self._clear_child_tables()

		total_nolon = self._populate_nolon_from_car_entries()
		self.nolon_amount = total_nolon
		self.amount = total_nolon

		# Calculate customer advances from Receivables
		total_advance = self._calculate_customer_advances_from_receivables()
		self.total_advance = total_advance

		# First populate expenses from Payables
		total_expenses_from_payables = self._populate_expenses_from_payables()
		
		# Then populate expenses from Car Entry records (that don't exist in Payables)
		total_expenses_from_car_entries = self._populate_expenses_from_car_entries()
		
		# Total expenses is sum of both sources
		total_expenses = total_expenses_from_payables + total_expenses_from_car_entries
		self.total_expenses = total_expenses

		self.total_amount = (self.amount or 0) + (self.total_expenses or 0)
		self.net_amount = (self.total_amount or 0) - (self.total_advance or 0)

		# ensure values are reflected on client without manual save
		self.run_method("set_child_idx")
		return {
			"nolon_amount": self.nolon_amount,
			"amount": self.amount,
			"total_advance": self.total_advance,
			"total_expenses": self.total_expenses,
			"total_amount": self.total_amount,
			"net_amount": self.net_amount,
		}

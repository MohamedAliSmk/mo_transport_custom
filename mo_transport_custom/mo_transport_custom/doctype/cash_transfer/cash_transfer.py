# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class CashTransfer(Document):
	def validate(self):
		if self.get("from") and self.get("to") and self.get("from") == self.get("to"):
			frappe.throw("From and To fields cannot be the same. Please select different cash/bank accounts.")

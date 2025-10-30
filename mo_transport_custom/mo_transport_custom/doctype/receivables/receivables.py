# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt
from frappe.model.document import Document


class Receivables(Document):
	def validate(self):
		self.validate_amount()
		self.validate_duplicate_records()

	def validate_amount(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("المبلغ يجب أن يكون أكبر من صفر"))

	def validate_duplicate_records(self):
		"""Validate and prevent duplicate receivable records"""
		if not self.amount or not self.type:
			return
		
		# Build filters for duplicate check
		filters = {
			"amount": self.amount,
			"type": self.type,
			"docstatus": ["!=", 2]  # Exclude cancelled documents
		}
		
		# Add reference-specific filters for better duplicate detection
		if self.reference_doctype and self.reference_name:
			filters["reference_doctype"] = self.reference_doctype
			filters["reference_name"] = self.reference_name
		
		# Add party-specific filters
		if self.company_name:
			filters["company_name"] = self.company_name
		elif self.subcontractor:
			filters["subcontractor"] = self.subcontractor
		elif self.ref_link_user_name:
			filters["ref_link_user_name"] = self.ref_link_user_name
		
		# Exclude current document if updating
		if not self.is_new():
			filters["name"] = ["!=", self.name]
		
		# Check for existing duplicates
		existing_receivables = frappe.get_all("Receivables", 
			filters=filters,
			fields=["name", "date", "type", "reference_doctype", "reference_name"]
		)
		
		if existing_receivables:
			duplicate_info = []
			for dup in existing_receivables:
				duplicate_info.append(f"• {dup.name} - {dup.date} - {dup.type}")
				if dup.reference_doctype and dup.reference_name:
					duplicate_info[-1] += f" - المرجع: {dup.reference_doctype} - {dup.reference_name}"
			
			message = f"""المبلغ: {self.amount}
النوع: {self.type}
السجلات المكررة:
{chr(10).join(duplicate_info)}"""
			
			frappe.throw(_(message), title=_("سجل مكرر"))
	def on_trash(self):
		"""Clear car entry fields when receivable is deleted"""
		try:
			# Check if this receivable is linked to any car entry
			car_entries = frappe.get_all(
				"Car Entry",
				filters={"advance_entry": self.name},
				fields=["name"]
			)
			
			# Clear the fields in all linked car entries
			for car_entry in car_entries:
				frappe.db.set_value(
					"Car Entry",
					car_entry.name,
					{
						"advance_entry": "",
						"advance_amount": 0
					}
				)
				
			# Commit the changes
			frappe.db.commit()
			
		except Exception as e:
			frappe.log_error(f"Error clearing car entry fields when deleting receivable {self.name}: {str(e)}")
			# Don't throw error to prevent deletion failure


@frappe.whitelist()
def check_duplicate_receivable(amount, type, reference_doctype=None, reference_name=None, company_name=None, subcontractor=None, ref_link_user_name=None, exclude_name=None):
	"""Check for duplicate receivables with same criteria"""
	try:
		# Build filters for duplicate check
		filters = {
			"amount": amount,
			"type": type,
			"docstatus": ["!=", 2]  # Exclude cancelled documents
		}
		
		# Add reference-specific filters
		if reference_doctype and reference_name:
			filters["reference_doctype"] = reference_doctype
			filters["reference_name"] = reference_name
		
		# Add party-specific filters
		if company_name:
			filters["company_name"] = company_name
		elif subcontractor:
			filters["subcontractor"] = subcontractor
		elif ref_link_user_name:
			filters["ref_link_user_name"] = ref_link_user_name
		
		# Exclude specific document if provided
		if exclude_name:
			filters["name"] = ["!=", exclude_name]
		
		# Check for existing duplicates
		existing_receivables = frappe.get_all("Receivables", 
			filters=filters,
			fields=["name", "date", "type", "reference_doctype", "reference_name"]
		)
		
		return {
			"has_duplicates": len(existing_receivables) > 0,
			"duplicates": existing_receivables
		}
		
	except Exception as e:
		frappe.log_error(f"Error checking duplicate receivables: {str(e)}")
		return {"has_duplicates": False, "duplicates": []}

# -*- coding: utf-8 -*-
import frappe
from frappe import _, _dict
from frappe.utils import getdate
from collections import OrderedDict
import copy

def execute(filters=None):
	"""
	Script Report to show Contractor (مقاول) car movements.
	Shows car entry records with contractor information, container details,
	toll prices, driver advances, and driver expenses.
	"""
	
	if not filters:
		return [], []

	validate_filters(filters)
	
	columns = get_columns(filters)
	data = get_data(filters)
	
	return columns, data

def validate_filters(filters):
	"""Validate report filters"""
	if not filters.get("from_date") and not filters.get("to_date"):
		frappe.throw(_("{0} و {1} إلزاميان").format(
			frappe.bold(_("من تاريخ")), frappe.bold(_("إلى تاريخ"))
		))
	
	if filters.from_date > filters.to_date:
		frappe.throw(_("تاريخ البداية يجب أن يكون قبل تاريخ النهاية"))

def get_columns(filters):
	"""Define report columns"""
	columns = [
		{
			"label": _("التاريخ"),
			"fieldname": "date",
			"fieldtype": "Date",
			"width": 120
		},
		# {
		# 	"label": _("الحركة"),
		# 	"fieldname": "transaction",
		# 	"fieldtype": "Link",
		# 	"options": "Car Entry",
		# 	"width": 120
		# },
		{
			"label": _("اسم العميل"),
			"fieldname": "contractor_name",
			"fieldtype": "Data",
			"width": 150
		},
		{
			"label": _("حاوية"),
			"fieldname": "container",
			"fieldtype": "Data",
			"width": 100
		},
		{
			"label": _("الجهة"),
			"fieldname": "destination",
			"fieldtype": "Data",
			"width": 120
		},
		{
			"label": _("سيارة"),
			"fieldname": "car_number",
			"fieldtype": "Data",
			"width": 150
		},
		{
			"label": _("نولون"),
			"fieldname": "toll_price",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("عهدة"),
			"fieldname": "contractor_advance",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("الباقي"),
			"fieldname": "remaining",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("شريحه جيش"),
			"fieldname": "military_card",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("محافظة السويس"),
			"fieldname": "suez_governorate",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("إيصال تعتيق فوارغ"),
			"fieldname": "clearance_receipt",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("يباتة"),
			"fieldname": "release",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("افراج"),
			"fieldname": "efraj",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("اجمالي"),
			"fieldname": "expenses_amount",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("مدفوعات المقاول"),
			"fieldname": "contractor_payments",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("الرصيد النهائي"),
			"fieldname": "total",
			"fieldtype": "Currency",
			"width": 150
		},
	]
	
	return columns

def get_data(filters):
	"""Get data for the report from Car Entry records"""
	
	# Get car entry records
	data = get_car_entry_data(filters)
	
	# Add total row at the end
	data = add_total_row(data)
	
	return data

def get_car_entry_data(filters):
	"""Get car entry data for contractor balance report"""
	conditions = get_car_entry_conditions(filters)
	
	car_entries = frappe.db.sql("""
		SELECT 
			ce.name as car_entry_no,
			ce.name as transaction,
			ce.date,
			ce.subcontractor as contractor_name,
			ce.nolon as container_item,
			ce.territory as destination,
			ce.car as car_number,
			ce.nolon_amount as toll_price,
			ce.contractor_advance_amount as contractor_advance,
			(ce.nolon_amount - ce.contractor_advance_amount) as remaining,
			ce.expenses_amount,
			0 as container_expenses,
			0 as loading_expenses,
			0 as regional_expenses,
			(ce.nolon_amount - ce.contractor_advance_amount) as total
		FROM `tabCar Entry` ce
		WHERE ce.type = 'مقاول' {conditions}
		ORDER BY ce.date, ce.creation
	""".format(conditions=conditions), filters, as_dict=1)
	
	# Get driver expenses for each car entry
	for entry in car_entries:
		entry['container'] = format_container_info(entry.get('container_item'))
		
		# Get driver expenses from driver_expenes_table
		driver_expenses = get_driver_expenses(entry['car_entry_no'])
		
		# Map driver expenses to specific categories for display
		entry['military_card'] = driver_expenses.get('military_card', 0)
		entry['suez_governorate'] = driver_expenses.get('suez_governorate', 0)
		entry['clearance_receipt'] = driver_expenses.get('clearance_receipt', 0)
		entry['release'] = driver_expenses.get('release', 0)
		entry['efraj'] = driver_expenses.get('efraj', 0)
		
		# Get contractor payments (receipts) for this car entry
		contractor_payments = get_contractor_payments(entry['car_entry_no'])
		entry['contractor_payments'] = contractor_payments
		
		# Update total to include all driver expenses and subtract payments
		total_driver_expenses = sum(driver_expenses.values())
		entry['total'] = (entry['toll_price'] + total_driver_expenses - 
						  entry['contractor_advance'] - contractor_payments)
		
		# Update expenses_amount to include remaining amount
		entry['expenses_amount'] = entry['expenses_amount'] + entry['remaining']
	
	return car_entries

def get_car_entry_conditions(filters):
	"""Get conditions for Car Entry query"""
	conditions = []
	
	if filters.get("contractor"):
		conditions.append("AND ce.subcontractor = %(contractor)s")
	
	if filters.get("from_date"):
		conditions.append("AND ce.date >= %(from_date)s")
	
	if filters.get("to_date"):
		conditions.append("AND ce.date <= %(to_date)s")
	
	return " ".join(conditions)

def get_driver_expenses(car_entry_no):
	"""Get driver expenses for a specific car entry from the car_entry_expenses_table"""
	driver_expenses = frappe.db.sql("""
		SELECT 
			expense,
			expense_amount
		FROM `tabCar Entry Expenses Table`
		WHERE parent = %s 
		AND parenttype = 'Car Entry'
		AND parentfield = 'car_entry_expenses_table'
		ORDER BY idx
	""", (car_entry_no,), as_dict=1)
	
	# Initialize expense totals
	expense_totals = {
		'military_card': 0,
		'suez_governorate': 0,
		'clearance_receipt': 0,
		'release': 0,
		'efraj': 0
	}
	
	# Map driver expenses to specific categories
	for expense in driver_expenses:
		expense_name = expense.get('expense', '')
		amount = expense.get('expense_amount', 0) or 0
		
		# Map expense names to specific categories
		if 'شريحه جيش' in expense_name:
			expense_totals['military_card'] += amount
		elif 'محافظة السويس' in expense_name:
			expense_totals['suez_governorate'] += amount
		elif 'إيصال تعتيق فوارغ' in expense_name:
			expense_totals['clearance_receipt'] += amount
		elif 'يباتة' in expense_name:
			expense_totals['release'] += amount
		elif 'افراج' in expense_name:
			expense_totals['efraj'] += amount
	return expense_totals

def get_contractor_payments(car_entry_no):
	"""Get contractor payments (receipts) for a specific car entry"""
	payments = frappe.db.sql("""
		SELECT 
			SUM(amount) as total_payments
		FROM `tabReceivables`
		WHERE reference_doctype = 'Car Entry'
		AND reference_name = %s 
		AND type = 'مقبوضات مقاول'
		AND docstatus != 2
	""", (car_entry_no,), as_dict=1)
	
	return payments[0].get('total_payments', 0) or 0 if payments else 0

def format_container_info(container_item):
	"""Format container information to show 1*20, 2*20, 1*40 format"""
	if not container_item:
		return ""
	
	# Get item details to determine container type
	item = frappe.get_doc("Item", container_item)
	item_name = item.item_name or ""
	
	# Try to extract container size from item name
	if "20" in item_name and "40" in item_name:
		# If both 20 and 40 are mentioned, it might be 2*20
		return "2*20"
	elif "40" in item_name:
		return "1*40"
	elif "20" in item_name:
		return "1*20"
	else:
		# Default to item name if no standard format found
		return item_name


def add_total_row(data):
	"""Add a total row at the end of the report"""
	# Calculate totals from actual car entry rows
	total_toll = 0.0
	total_advance = 0.0
	total_remaining = 0.0
	total_expenses_amount = 0.0
	total_military_card = 0.0
	total_suez_governorate = 0.0
	total_clearance_receipt = 0.0
	total_release = 0.0
	total_efraj = 0.0
	total_contractor_payments = 0.0
	total_amount = 0.0
	
	for row in data:
		if not row.get("is_total"):
			total_toll += row.get("toll_price", 0) or 0
			total_advance += row.get("contractor_advance", 0) or 0
			total_remaining += row.get("remaining", 0) or 0
			total_expenses_amount += row.get("expenses_amount", 0) or 0
			total_military_card += row.get("military_card", 0) or 0
			total_suez_governorate += row.get("suez_governorate", 0) or 0
			total_clearance_receipt += row.get("clearance_receipt", 0) or 0
			total_release += row.get("release", 0) or 0
			total_efraj += row.get("efraj", 0) or 0
			total_contractor_payments += row.get("contractor_payments", 0) or 0
			total_amount += row.get("total", 0) or 0
	
	# Add total row
	total_row = {
		"date": None,
		"transaction": "",
		"contractor_name": "",
		"container": "",
		"destination": "",
		"car_number": "",
		"toll_price": total_toll,
		"contractor_advance": total_advance,
		"remaining": total_remaining,
		"military_card": total_military_card,
		"suez_governorate": total_suez_governorate,
		"clearance_receipt": total_clearance_receipt,
		"release": total_release,
		"efraj": total_efraj,
		"expenses_amount": total_expenses_amount,
		"contractor_payments": total_contractor_payments,
		"total": total_amount,
		"is_total": True,
		"indent": 0
	}
	
	data.append(total_row)
	return data
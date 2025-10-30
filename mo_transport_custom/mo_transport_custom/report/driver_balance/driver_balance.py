# -*- coding: utf-8 -*-
import frappe
from frappe import _, _dict
from frappe.utils import getdate
from collections import OrderedDict
import copy

def execute(filters=None):
	"""
	Script Report to show Driver Commission Report matching Excel format.
	Shows commission data by category for different trip types.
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
	"""Define report columns matching Excel format"""
	columns = [
		{
			"label": _("م"),
			"fieldname": "row_number",
			"fieldtype": "Int",
			"width": 50
		},
		{
			"label": _("التاريخ"),
			"fieldname": "posting_date",
			"fieldtype": "Date",
			"width": 180
		},
		{
			"label": _("عميل"),
			"fieldname": "customer",
			"fieldtype": "Data",
			"width": 300
		},
		{
			"label": _("الاتجاه"),
			"fieldname": "direction",
			"fieldtype": "Data",
			"width": 150
		},
		{
			"label": _("حاوية"),
			"fieldname": "container_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("تحميل"),
			"fieldname": "loading_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("ك جيش"),
			"fieldname": "military_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("حجول"),
			"fieldname": "hajj_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("تعتيق"),
			"fieldname": "regional_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("إقليمي"),
			"fieldname": "territorial_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("الاوسطي"),
			"fieldname": "central_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("سويس"),
			"fieldname": "swiss_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("صحراوي"),
			"fieldname": "desert_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("اكرامية"),
			"fieldname": "tips_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("صيانة"),
			"fieldname": "maintenance_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("مرور"),
			"fieldname": "traffic_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("جراج"),
			"fieldname": "garage_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		# {
		# 	"label": _("إجمالي المصروفات"),
		# 	"fieldname": "expenses_amount",
		# 	"fieldtype": "Currency",
		# 	"width": 150
		# },
		{
			"label": _("إجمالي المنصرف"),
			"fieldname": "driver_expenses_amount",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("عهدة"),
			"fieldname": "advance_amount",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("صافي العهدة"),
			"fieldname": "net_advance",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("نولون"),
			"fieldname": "nolon_amount",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("الكمسيون"),
			"fieldname": "total_commission",
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"label": _("صافي الكمسيون"),
			"fieldname": "net_commission",
			"fieldtype": "Currency",
			"width": 200
		},
		{
			"label": _("اكرامية 15 %"),
			"fieldname": "tips_commission_15",
			"fieldtype": "Currency",
			"width": 200
		}
	]
	
	return columns

def get_data(filters):
	"""Get commission data grouped by driver"""
	data = []
	
	# Get all drivers
	drivers = get_drivers(filters)
	
	# Track overall totals
	overall_totals = {
		"container_commission": 0,
		"loading_commission": 0,
		"military_commission": 0,
		"hajj_commission": 0,
		"regional_commission": 0,
		"territorial_commission": 0,
		"central_commission": 0,
		"swiss_commission": 0,
		"desert_commission": 0,
		"tips_commission": 0,
		"maintenance_commission": 0,
		"traffic_commission": 0,
		"garage_commission": 0,
		"tips_commission_15": 0,
		"total_commission": 0,
		"net_commission": 0,
		"nolon_amount": 0,
		"remaining_advance": 0,
		"advance_amount": 0,
		"expenses_amount": 0,
		"driver_expenses_amount": 0,
		"net_advance": 0
	}
	
	for driver in drivers:
		# Add driver header information
		data.extend(get_driver_header(driver, filters))
		
		# Get commission data for this driver
		driver_data = get_driver_commission_data(driver, filters)
		
		# Calculate driver totals
		driver_totals = calculate_driver_totals(driver_data)
		
		# Add driver data
		data.extend(driver_data)
		
		# Add driver total row
		if driver_data:  # Only add total row if there's data
			data.append(get_driver_total_row(driver_totals, driver.name))
		
		# Add to overall totals
		for key in overall_totals:
			overall_totals[key] += driver_totals.get(key, 0)
		
		# Add separator
		data.append({
			"row_number": None,
			"posting_date": None,
			"customer": None,
			"direction": None,
			"container_commission": None,
			"loading_commission": None,
			"military_commission": None,
			"hajj_commission": None,
			"regional_commission": None,
			"territorial_commission": None,
			"central_commission": None,
			"swiss_commission": None,
			"desert_commission": None,
			"tips_commission": None,
			"maintenance_commission": None,
			"traffic_commission": None,
			"garage_commission": None,
			"tips_commission_15": None,
			"total_commission": None,
			"net_commission": None,
			"nolon_amount": None,
			"remaining_advance": None,
			"advance_amount": None,
			"expenses_amount": None,
			"driver_expenses_amount": None,
			"net_advance": None,
			"is_separator": True
		})
	
	# Add overall total row at the end
	if overall_totals["total_commission"] > 0:  # Only add if there's data
		data.append(get_overall_total_row(overall_totals))
	
	return data

def get_drivers(filters):
	"""Get list of drivers based on filters"""
	conditions = []
	
	if filters.get("driver"):
		conditions.append("AND driver = %(driver)s")
	
	if filters.get("from_date"):
		conditions.append("AND date >= %(from_date)s")
	
	if filters.get("to_date"):
		conditions.append("AND date <= %(to_date)s")
	
	condition_str = " ".join(conditions)
	
	# Get drivers with their car information from Car Entry
	drivers = frappe.db.sql("""
		SELECT DISTINCT
			ce.driver as name,
			d.name,
			ce.car as car_number
		FROM `tabCar Entry` ce
		LEFT JOIN `tabDrivers` d ON ce.driver = d.name
		WHERE ce.driver IS NOT NULL {conditions}
		ORDER BY d.name
	""".format(conditions=condition_str), filters, as_dict=1)
	
	# Also get drivers from External Car Entry
	external_drivers = frappe.db.sql("""
		SELECT DISTINCT
			ece.driver as name,
			d.name,
			ece.car_no as car_number
		FROM `tabExternal Car Entry` ece
		LEFT JOIN `tabDrivers` d ON ece.driver = d.name
		WHERE ece.driver IS NOT NULL {conditions}
		ORDER BY d.name
	""".format(conditions=condition_str), filters, as_dict=1)
	
	# Combine and remove duplicates
	all_drivers = drivers + external_drivers
	unique_drivers = {}
	
	for driver in all_drivers:
		if driver.name not in unique_drivers:
			unique_drivers[driver.name] = driver
		elif driver.car_number and not unique_drivers[driver.name].car_number:
			unique_drivers[driver.name].car_number = driver.car_number
	
	return list(unique_drivers.values())

def get_driver_header(driver, filters):
	"""Get driver header information"""
	header_data = []
	
	def create_header_row(customer_value=None, **kwargs):
		"""Helper function to create header rows with all required fields"""
		return {
			"row_number": None,
			"posting_date": None,
			"customer": customer_value,
			"direction": None,
			"container_commission": None,
			"loading_commission": None,
			"military_commission": None,
			"hajj_commission": None,
			"regional_commission": None,
			"territorial_commission": None,
			"central_commission": None,
			"swiss_commission": None,
			"desert_commission": None,
			"tips_commission": None,
			"maintenance_commission": None,
			"traffic_commission": None,
			"garage_commission": None,
			"tips_commission_15": None,
			"total_commission": None,
			"net_commission": None,
			"nolon_amount": None,
			"remaining_advance": None,
			"advance_amount": None,
			"expenses_amount": None,
			"driver_expenses_amount": None,
			"net_advance": None,
			"is_header": True,
			**kwargs
		}
	
	# Driver name row
	header_data.append(create_header_row(_("اسم السواق"), driver_name=driver.name))
	
	# Car number row
	header_data.append(create_header_row(_("رقم السيارة"), car_number=driver.car_number))
	
	# Date range rows
	header_data.append(create_header_row(_("بداية من يوم"), from_date=filters.get("from_date")))
	header_data.append(create_header_row(_("الي يوم"), to_date=filters.get("to_date")))
	
	# Empty row
	header_data.append(create_header_row())
	
	return header_data

def get_driver_commission_data(driver, filters):
	"""Get commission data for a specific driver"""
	conditions = get_commission_conditions(filters, driver.name)
	
	# Get commission data from Car Entry
	car_entry_data = frappe.db.sql("""
		SELECT 
			ce.name as voucher_no,
			ce.date as posting_date,
			ce.driver as driver,
			CASE 
				WHEN ce.type = 'مقاول' THEN ce.subcontractor
				WHEN ce.type = 'مستخلص' THEN ce.customer
				ELSE NULL
			END as customer,
			ce.territory as direction,
			ce.nolon_amount,
			ce.driver_advance_amount,
			ce.expenses_amount,
			CASE 
				WHEN COALESCE(ce.nolon_amount, 0) > 0 THEN ROUND(ce.nolon_amount * 0.15, 2)
				ELSE ROUND(ce.driver_advance_amount * 0.15, 2)
			END as commission_amount,
			ce.creation
		FROM `tabCar Entry` ce
		WHERE ce.driver = %(driver)s {conditions}
		ORDER BY ce.date, ce.creation
	""".format(conditions=conditions), {"driver": driver.name, **filters}, as_dict=1)
	
	# Get driver expenses data for each car entry
	for entry in car_entry_data:
		driver_expenses = frappe.db.sql("""
			SELECT 
				expense,
				expense_amount,
				notes
			FROM `tabCar Entry Expenses Table`
			WHERE parent = %(parent)s 
			AND parenttype = 'Car Entry'
			AND parentfield = 'driver_expenes_table'
			ORDER BY idx
		""", {"parent": entry.voucher_no}, as_dict=1)
		
		
		# Calculate total driver expenses amount
		driver_expenses_amount = sum(float(exp.expense_amount or 0) for exp in driver_expenses)
		
		
		# Map driver expenses to specific columns
		expense_mapping = {
			"حاوية": "container_commission",
			"تحميل": "loading_commission", 
			"ك جيش": "military_commission",
			"جيش": "military_commission",
			"حجول": "hajj_commission",
			"تعتيق": "regional_commission",
			"اقليمي": "territorial_commission",
			"إقليمي": "territorial_commission",
			"اوسطي": "central_commission",
			"وسطي": "central_commission",
			"سويس": "swiss_commission",
			"صحراوي": "desert_commission",
			"صيانة": "maintenance_commission",
			"مرور": "traffic_commission",
			"جراج": "garage_commission",
			"اكرامية": "tips_commission"
		}
		
		# Initialize all expense columns to 0 for this specific entry
		for fieldname in expense_mapping.values():
			entry[fieldname] = 0
		
		# Assign values to specific expense columns
		for exp in driver_expenses:
			if exp.expense and exp.expense_amount:
				fieldname = expense_mapping.get(exp.expense)
				if fieldname:
					entry[fieldname] = float(exp.expense_amount or 0)
					frappe.log_error(f"Set {entry.voucher_no}: {fieldname} = {exp.expense_amount}")
		
		entry['driver_expenses_amount'] = driver_expenses_amount
		frappe.log_error(f"Final entry {entry.voucher_no}: container={entry.get('container_commission', 0)}, loading={entry.get('loading_commission', 0)}, total={entry.get('driver_expenses_amount', 0)}")
	
	# Debug: Log the final car_entry_data before processing external data
	frappe.log_error(f"Car Entry data after expense mapping:")
	for entry in car_entry_data:
		frappe.log_error(f"  {entry.voucher_no}: container={entry.get('container_commission', 0)}, loading={entry.get('loading_commission', 0)}, military={entry.get('military_commission', 0)}, total={entry.get('driver_expenses_amount', 0)}")
	
	# Get commission data from External Car Entry
	external_data = frappe.db.sql("""
		SELECT 
			ece.name as voucher_no,
			ece.date as posting_date,
			ece.company_name as customer,
			ece.territory as direction,
			ece.nolon_amount,
			ece.driver_advance_amount,
			ece.expenses_amount,
			CASE 
				WHEN COALESCE(ece.nolon_amount, 0) > 0 THEN ROUND(ece.nolon_amount * 0.15, 2)
				ELSE ROUND(ece.driver_advance_amount * 0.15, 2)
			END as commission_amount,
			ece.creation
		FROM `tabExternal Car Entry` ece
		WHERE ece.driver = %(driver)s {conditions}
		ORDER BY ece.date, ece.creation
	""".format(conditions=conditions), {"driver": driver.name, **filters}, as_dict=1)
	
	# Combine and sort data
	all_data = car_entry_data + external_data
	all_data.sort(key=lambda x: (x.get("posting_date"), x.get("creation")))
	
	# Convert to report format
	report_data = []
	for i, entry in enumerate(all_data, 1):
		# Determine commission category based on territory/direction
		# commission_category = get_commission_category(entry.get("direction"))
		tips_commission_15 = round(entry.get("tips_commission", 0) * 0.15, 2)
		# Calculate net advance: العهدة - المصاريف
		advance_amount = entry.get("driver_advance_amount", 0) or 0
		expenses_amount = entry.get("driver_expenses_amount", 0) or 0
		net_advance = advance_amount - expenses_amount
		
		# Calculate commission amount
		commission_amount = entry.get("commission_amount", 0) or 0
		
		# Calculate net commission: صافي العهدة - الكومسيون
		#+V5-T5-X5
		#=total_commission-remaining_advance-tips_commission_15
		net_commission = commission_amount - net_advance - tips_commission_15
		
		# Get nolon_amount
		nolon_amount = entry.get("nolon_amount", 0) or 0
		
		row = {
			"row_number": i,
			"posting_date": entry.get("posting_date"),
			"customer": entry.get("customer"),
			"direction": entry.get("direction"),
			"container_commission": entry.get("container_commission", 0),
			"loading_commission": entry.get("loading_commission", 0),
			"military_commission": entry.get("military_commission", 0),
			"hajj_commission": entry.get("hajj_commission", 0),
			"regional_commission": entry.get("regional_commission", 0),
			"territorial_commission": entry.get("territorial_commission", 0),
			"central_commission": entry.get("central_commission", 0),
			"swiss_commission": entry.get("swiss_commission", 0),
			"desert_commission": entry.get("desert_commission", 0),
			"tips_commission": entry.get("tips_commission", 0),
			"maintenance_commission": entry.get("maintenance_commission", 0),
			"traffic_commission": entry.get("traffic_commission", 0),
			"garage_commission": entry.get("garage_commission", 0),
			"tips_commission_15": tips_commission_15,
			"total_commission": commission_amount,
			"net_commission": net_commission,
			"nolon_amount": nolon_amount,
			"remaining_advance": 0,  # Will be calculated based on business logic
			"advance_amount": advance_amount,
			"expenses_amount": expenses_amount,
			"driver_expenses_amount": entry.get("driver_expenses_amount", 0),
			"driver_expenses_details": entry.get("driver_expenses_details", ""),
			"net_advance": net_advance
		}
		
		
		report_data.append(row)
	
	return report_data

def get_commission_conditions(filters, driver_name):
	"""Get conditions for commission queries"""
	conditions = []
	
	if filters.get("from_date"):
		conditions.append("AND date >= %(from_date)s")
	
	if filters.get("to_date"):
		conditions.append("AND date <= %(to_date)s")
	
	if filters.get("car"):
		conditions.append("AND car = %(car)s")
	
	return " ".join(conditions)

def get_commission_category(direction):
	"""Return default commission category without applying direction logic"""
	# Always return regional_commission as default, ignoring direction
	return "regional_commission"

def calculate_driver_totals(driver_data):
	"""Calculate totals for a driver's data"""
	totals = {
		"container_commission": 0,
		"loading_commission": 0,
		"military_commission": 0,
		"hajj_commission": 0,
		"regional_commission": 0,
		"territorial_commission": 0,
		"central_commission": 0,
		"swiss_commission": 0,
		"desert_commission": 0,
		"tips_commission": 0,
		"maintenance_commission": 0,
		"traffic_commission": 0,
		"garage_commission": 0,
		"tips_commission_15": 0,
		"total_commission": 0,
		"net_commission": 0,
		"nolon_amount": 0,
		"remaining_advance": 0,
		"advance_amount": 0,
		"expenses_amount": 0,
		"driver_expenses_amount": 0,
		"net_advance": 0
	}
	
	for row in driver_data:
		for key in totals:
			totals[key] += row.get(key, 0) or 0
	
	return totals

def get_driver_total_row(driver_totals, driver_name):
	"""Create a total row for a specific driver"""
	return {
		"row_number": None,
		"posting_date": None,
		"customer": f"مجموع {driver_name}",
		"direction": None,
		"container_commission": driver_totals["container_commission"],
		"loading_commission": driver_totals["loading_commission"],
		"military_commission": driver_totals["military_commission"],
		"hajj_commission": driver_totals["hajj_commission"],
		"regional_commission": driver_totals["regional_commission"],
		"territorial_commission": driver_totals["territorial_commission"],
		"central_commission": driver_totals["central_commission"],
		"swiss_commission": driver_totals["swiss_commission"],
		"desert_commission": driver_totals["desert_commission"],
		"tips_commission": driver_totals["tips_commission"],
		"maintenance_commission": driver_totals["maintenance_commission"],
		"traffic_commission": driver_totals["traffic_commission"],
		"garage_commission": driver_totals["garage_commission"],
		"tips_commission_15": driver_totals["tips_commission_15"],
		"total_commission": driver_totals["total_commission"],
		"net_commission": driver_totals["net_commission"],
		"nolon_amount": driver_totals["nolon_amount"],
		"remaining_advance": driver_totals["remaining_advance"],
		"advance_amount": driver_totals["advance_amount"],
		"expenses_amount": driver_totals["expenses_amount"],
		"driver_expenses_amount": driver_totals["driver_expenses_amount"],
		"driver_expenses_details": None,
		"net_advance": driver_totals["net_advance"],
		"is_total": True,
		"is_driver_total": True
	}

def get_overall_total_row(overall_totals):
	"""Create the overall total row"""
	return {
		"row_number": None,
		"posting_date": None,
		"customer": _("المجموع الكلي"),
		"direction": None,
		"container_commission": overall_totals["container_commission"],
		"loading_commission": overall_totals["loading_commission"],
		"military_commission": overall_totals["military_commission"],
		"hajj_commission": overall_totals["hajj_commission"],
		"regional_commission": overall_totals["regional_commission"],
		"territorial_commission": overall_totals["territorial_commission"],
		"central_commission": overall_totals["central_commission"],
		"swiss_commission": overall_totals["swiss_commission"],
		"desert_commission": overall_totals["desert_commission"],
		"tips_commission": overall_totals["tips_commission"],
		"maintenance_commission": overall_totals["maintenance_commission"],
		"traffic_commission": overall_totals["traffic_commission"],
		"garage_commission": overall_totals["garage_commission"],
		"tips_commission_15": overall_totals["tips_commission_15"],
		"total_commission": overall_totals["total_commission"],
		"net_commission": overall_totals["net_commission"],
		"nolon_amount": overall_totals["nolon_amount"],
		"remaining_advance": overall_totals["remaining_advance"],
		"advance_amount": overall_totals["advance_amount"],
		"expenses_amount": overall_totals["expenses_amount"],
		"driver_expenses_amount": overall_totals["driver_expenses_amount"],
		"driver_expenses_details": None,
		"net_advance": overall_totals["net_advance"],
		"is_total": True,
		"is_overall_total": True
	}

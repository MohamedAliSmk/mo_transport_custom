# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from datetime import datetime
import calendar

def execute(filters=None):
	columns = get_columns()
	data = get_data(filters)
	return columns, data

def get_columns():
	columns = [
		# {
		# 	"fieldname": "serial_no",
		# 	"label": _("م"),
		# 	"fieldtype": "Int",
		# 	"width": 50
		# },
		{
			"fieldname": "month",
			"label": _("الشهر"),
			"fieldtype": "Data",
			"width": 100
		},
		{
			"fieldname": "car_number",
			"label": _("رقم السيارة"),
			"fieldtype": "Data",
			"width": 120
		},
		{
			"fieldname": "car_entry_count",
			"label": _("عدد النقلات"),
			"fieldtype": "Int",
			"width": 100
		},
		{
			"fieldname": "solar_total",
			"label": _("جاز"),
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"fieldname": "driver_expenses",
			"label": _("مصروفات"),
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"fieldname": "commission",
			"label": _("كمسيون"),
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"fieldname": "operation",
			"label": _("تشغيل"),
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"fieldname": "permit",
			"label": _("تصريح"),
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"fieldname": "maintenance",
			"label": _("صيانة"),
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"fieldname": "nolon_amount",
			"label": _("النولون"),
			"fieldtype": "Currency",
			"width": 150
		},
		{
			"fieldname": "net_amount",
			"label": _("الصافي"),
			"fieldtype": "Currency",
			"width": 150
		}
	]
	return columns

def get_data(filters):
	data = []
	
	# Get month filter and convert to int
	month = int(filters.get('month'))
	year = int(filters.get('year'))
	car = filters.get('car')
	
	# Get all cars if no specific car is selected
	if car:
		cars = [car]
	else:
		cars = frappe.get_all("cars", pluck="name")
	
	# serial_no = 1
	
	for car_name in cars:
		# Get car entry count for the month
		car_entry_count = get_car_entry_count(car_name, month, year)
		
		# Skip cars with no entries in this period
		if car_entry_count == 0:
			continue
		
		# Get solar total amount
		solar_total = get_solar_total(car_name, month, year)
		
		# Get driver expenses total
		driver_expenses = get_driver_expenses(car_name, month, year)
		
		# Get commission (assuming it's calculated as percentage of nolon)
		commission = get_commission(car_name, month, year)
		
		# Fixed values
		operation = 2000
		permit = 1200
		
		# Get maintenance total
		maintenance = get_maintenance_total(car_name, month, year)
		
		# Get nolon amount
		nolon_amount = get_nolon_amount(car_name, month, year)
		
		# Calculate net amount
		all_totals = (solar_total + driver_expenses + commission + 
					 operation + permit + maintenance)
		net_amount = nolon_amount - all_totals
		
		# Get month name in Arabic
		month_name = get_arabic_month_name(month)
		
		row = {
			# "serial_no": serial_no,
			"month": month_name,
			"car_number": car_name,
			"car_entry_count": car_entry_count,
			"solar_total": solar_total,
			"driver_expenses": driver_expenses,
			"commission": commission,
			"operation": operation,
			"permit": permit,
			"maintenance": maintenance,
			"nolon_amount": nolon_amount,
			"net_amount": net_amount
		}
		
		data.append(row)
		# serial_no += 1
	
	return data

def get_car_entry_count(car, month, year):
	"""Get count of car entries for a specific car in a month"""
	count = frappe.db.count("Car Entry", {
		"car": car,
		"date": ["between", [f"{year}-{month:02d}-01", f"{year}-{month:02d}-31"]]
	})
	return count

def get_solar_total(car, month, year):
	"""Get total solar amount for a specific car in a month"""
	total = frappe.db.get_value("Solar", 
		filters={
			"car": car,
			"date": ["between", [f"{year}-{month:02d}-01", f"{year}-{month:02d}-31"]]
		},
		fieldname="SUM(total)"
	) or 0
	return total

def get_driver_expenses(car, month, year):
	"""Get total driver expenses for a specific car in a month"""
	total = frappe.db.get_value("Car Expenses", 
		filters={
			"car": car,
			"date": ["between", [f"{year}-{month:02d}-01", f"{year}-{month:02d}-31"]]
		},
		fieldname="SUM(total_driver_expences)"
	) or 0
	return total

def get_commission(car, month, year):
	"""Get commission amount for a specific car in a month"""
	# Assuming commission is 10% of nolon amount
	nolon_amount = get_nolon_amount(car, month, year)
	commission = nolon_amount * 0.15
	return commission

def get_maintenance_total(car, month, year):
	"""Get total maintenance amount for a specific car in a month"""
	total = frappe.db.get_value("Car Maintenance", 
		filters={
			"car": car,
			"date": ["between", [f"{year}-{month:02d}-01", f"{year}-{month:02d}-31"]]
		},
		fieldname="SUM(amount)"
	) or 0
	return total

def get_nolon_amount(car, month, year):
	"""Get total nolon amount for a specific car in a month"""
	total = frappe.db.get_value("Car Entry", 
		filters={
			"car": car,
			"date": ["between", [f"{year}-{month:02d}-01", f"{year}-{month:02d}-31"]]
		},
		fieldname="SUM(nolon_amount)"
	) or 0
	return total

def get_arabic_month_name(month):
	"""Convert month number to Arabic month name"""
	arabic_months = {
		1: "يناير", 2: "فبراير", 3: "مارس", 4: "أبريل",
		5: "مايو", 6: "يونيو", 7: "يوليو", 8: "أغسطس",
		9: "سبتمبر", 10: "أكتوبر", 11: "نوفمبر", 12: "ديسمبر"
	}
	return arabic_months.get(month, "")

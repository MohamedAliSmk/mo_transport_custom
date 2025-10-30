# Copyright (c) 2025, Mo Transport Custom and contributors
# For license information, please see license.txt

import frappe


def execute(filters=None):
	columns = get_columns()
	data = get_data(filters)
	return columns, data


def get_columns():
	return [
		{
			"fieldname": "date",
			"fieldtype": "Date",
			"label": "التاريخ",
			"width": 150
		},
		{
			"fieldname": "company_name",
			"fieldtype": "Link",
			"label": "اسم الشركة",
			"options": "Customer",
			"width": 150
		},
		{
			"fieldname": "car_no",
			"fieldtype": "Data",
			"label": "رقم السيارة",
			"width": 120
		},
		{
			"fieldname": "nolon_amount",
			"fieldtype": "Currency",
			"label": "النولون",
			"width": 150
		},
		{
			"fieldname": "advance_amount",
			"fieldtype": "Currency",
			"label": "عهده (عهدة السيارة)",
			"width": 120
		},
		{
			"fieldname": "remaining_nolon",
			"fieldtype": "Currency",
			"label": "باقي نولون",
			"width": 150
		},
		{
			"fieldname": "shariha_amount",
			"fieldtype": "Currency",
			"label": "شريحه جيش",
			"width": 150
		},
		{
			"fieldname": "mohafaza_amount",
			"fieldtype": "Currency",
			"label": "محافظة",
			"width": 150
		},
		{
			"fieldname": "taateeq_amount",
			"fieldtype": "Currency",
			"label": "تعتيق",
			"width": 150
		},
		{
			"fieldname": "ifraj_amount",
			"fieldtype": "Currency",
			"label": "افراج",
			"width": 150
		},
		{
			"fieldname": "remaining_amount",
			"fieldtype": "Currency",
			"label": "الاجمالي",
			"width": 150
		}
	]


def get_data(filters):
	conditions = get_conditions(filters)
	
	# Prepare filter parameters
	filter_params = {}
	if filters.get("from_date"):
		filter_params["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		filter_params["to_date"] = filters["to_date"]
	if filters.get("company_name"):
		filter_params["company_name"] = filters["company_name"]
	if filters.get("car_no"):
		filter_params["car_no"] = f"%{filters['car_no']}%"
	
	query = f"""
		SELECT 
			date,
			company_name,
			car_no,
			nolon_amount,
			advance_amount,
			name
		FROM `tabExternal Car Entry`
		WHERE docstatus = 0 {conditions}
		ORDER BY date DESC
	"""
	
	data = frappe.db.sql(query, filter_params, as_dict=True)
	
	# Process each record to calculate expense breakdown
	for row in data:
		expenses = get_expense_breakdown(row.name)
		row.update(expenses)
		
		# Calculate remaining nolon (نولون - عهدة)
		row.remaining_nolon = (row.nolon_amount or 0) - (row.advance_amount or 0)
		
		# Calculate remaining amount
		row.remaining_amount = (row.remaining_nolon or 0) + (row.shariha_amount or 0) + (row.mohafaza_amount or 0) + (row.taateeq_amount or 0) + (row.ifraj_amount or 0)
	
	return data


def get_conditions(filters):
	conditions = ""
	
	if filters.get("from_date"):
		conditions += " AND date >= %(from_date)s"
	
	if filters.get("to_date"):
		conditions += " AND date <= %(to_date)s"
	
	if filters.get("company_name"):
		conditions += " AND company_name = %(company_name)s"
	
	if filters.get("car_no"):
		conditions += " AND car_no LIKE %(car_no)s"
	
	return conditions


def get_expense_breakdown(external_car_entry_name):
	"""Get expense breakdown for specific expense types"""
	
	# Get all expenses for this external car entry
	expenses_query = f"""
		SELECT 
			e.expences as expense_name,
			et.expense_amount,
			exp.expense_type
		FROM `tabCar Entry Expenses Table` et
		LEFT JOIN `tabExpenses` e ON et.expense = e.name
		LEFT JOIN `tabExpenses` exp ON et.expense = exp.name
		WHERE et.parent = '{external_car_entry_name}'
	"""
	
	expenses = frappe.db.sql(expenses_query, as_dict=True)
	
	# Initialize amounts
	shariha_amount = 0
	mohafaza_amount = 0
	taateeq_amount = 0
	ifraj_amount = 0
	
	# Categorize expenses based on expense names
	for expense in expenses:
		expense_name = (expense.expense_name or "").lower()
		amount = expense.expense_amount or 0
		
		if "شريحه جيش" in expense_name or "shariha" in expense_name:
			shariha_amount += amount
		elif "محافظة السويس" in expense_name or "mohafaza" in expense_name:
			mohafaza_amount += amount
		elif "إيصال تعتيق فوارغ" in expense_name or "taateeq" in expense_name:
			taateeq_amount += amount
		elif "افراج" in expense_name or "ifraj" in expense_name:
			ifraj_amount += amount
		
	return {
		"shariha_amount": shariha_amount,
		"mohafaza_amount": mohafaza_amount,
		"taateeq_amount": taateeq_amount,
		"ifraj_amount": ifraj_amount
	}

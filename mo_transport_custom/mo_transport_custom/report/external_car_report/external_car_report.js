// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.query_reports["External car report"] = {
	"filters": [
		{
			"fieldname": "from_date",
			"label": "من تاريخ",
			"fieldtype": "Date",
			"reqd": 1,
			"default": frappe.datetime.add_days(frappe.datetime.get_today(), -30)
		},
		{
			"fieldname": "to_date",
			"label": "إلى تاريخ",
			"fieldtype": "Date",
			"reqd": 1,
			"default": frappe.datetime.get_today()
		},
		{
			"fieldname": "company_name",
			"label": "اسم الشركة",
			"fieldtype": "Link",
			"options": "Customer"
		},
		{
			"fieldname": "car_no",
			"label": "رقم السيارة",
			"fieldtype": "Data"
		}
	]
};

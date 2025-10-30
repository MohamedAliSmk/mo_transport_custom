// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.query_reports["External cars Report"] = {
	"filters": [
		{
			"fieldname": "from_date",
			"label": "من تاريخ",
			"fieldtype": "Date",
			"reqd": 1,
			"default": frappe.datetime.add_days(frappe.datetime.get_today(), -30),
			"width": "80px"
		},
		{
			"fieldname": "to_date",
			"label": "إلى تاريخ",
			"fieldtype": "Date",
			"reqd": 1,
			"default": frappe.datetime.get_today(),
			"width": "80px"
		},
		{
			"fieldname": "company_name",
			"label": "اسم الشركة",
			"fieldtype": "Link",
			"options": "Customer",
			"width": "150px"
		},
		{
			"fieldname": "car_no",
			"label": "رقم السيارة",
			"fieldtype": "Data",
			"width": "120px",
			"placeholder": "أدخل رقم السيارة"
		}
	]
};

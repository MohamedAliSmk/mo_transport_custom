// Copyright (c) 2025, Mo Transport Custom and contributors
// For license information, please see license.txt

frappe.query_reports["Car settlement"] = {
	"filters": [
		{
			"fieldname": "year",
			"label": __("Year"),
			"fieldtype": "Int",
			"default": new Date().getFullYear(),
			"reqd": 1
		},
		{
			"fieldname": "month",
			"label": __("Month"),
			"fieldtype": "Select",
			"options": [
				{"value": 1, "label": "يناير"},
				{"value": 2, "label": "فبراير"},
				{"value": 3, "label": "مارس"},
				{"value": 4, "label": "أبريل"},
				{"value": 5, "label": "مايو"},
				{"value": 6, "label": "يونيو"},
				{"value": 7, "label": "يوليو"},
				{"value": 8, "label": "أغسطس"},
				{"value": 9, "label": "سبتمبر"},
				{"value": 10, "label": "أكتوبر"},
				{"value": 11, "label": "نوفمبر"},
				{"value": 12, "label": "ديسمبر"}
			],
			"default": new Date().getMonth() + 1,
			"reqd": 1
		},
		{
			"fieldname": "car",
			"label": __("Car"),
			"fieldtype": "Link",
			"options": "cars"
		}
	]
};

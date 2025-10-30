// -*- coding: utf-8 -*-

frappe.query_reports["Driver Balance"] = {
	"filters": [
		{
			"fieldname": "driver",
			"label": __("السائق"),
			"fieldtype": "Link",
			"options": "Drivers",
			"reqd": 1
		},
		{
			"fieldname": "car",
			"label": __("السيارة"),
			"fieldtype": "Link",
			"options": "cars"
		},
		{
			"fieldname": "from_date",
			"label": __("من تاريخ"),
			"fieldtype": "Date",
			"default": frappe.datetime.month_start(),
			"reqd": 1
		},
		{
			"fieldname": "to_date",
			"label": __("إلى تاريخ"),
			"fieldtype": "Date",
			"default": frappe.datetime.month_end(),
			"reqd": 1
		}
	],
	
	"formatter": function(value, row, column, data, default_formatter) {
		// Handle header rows
		if (data.is_header) {
			if (column.fieldname === "customer") {
				if (value === __("اسم السواق")) {
					return `<strong>${value}: ${data.driver_name || ''}</strong>`;
				} else if (value === __("رقم السيارة")) {
					return `<strong>${value}: ${data.car_number || ''}</strong>`;
				} else if (value === __("بداية من يوم")) {
					return `<strong>${value}: ${frappe.datetime.str_to_user(data.from_date) || ''}</strong>`;
				} else if (value === __("الي يوم")) {
					return `<strong>${value}: ${frappe.datetime.str_to_user(data.to_date) || ''}</strong>`;
				}
			}
			return `<strong>${value || ''}</strong>`;
		}
		
		// Handle separator rows
		if (data.is_separator) {
			return "";
		}
		
		// Handle total rows
		if (data.is_total) {
			if (column.fieldname === "customer") {
				return `<strong style="color: #2c3e50;">${value || ''}</strong>`;
			}
			
			// Format currency values for total rows
			if (column.fieldname && (column.fieldname.endsWith('_commission') || 
				column.fieldname === 'total_commission' || 
				column.fieldname === 'net_commission' ||
				column.fieldname === 'nolon_amount' ||
				column.fieldname === 'remaining_advance' ||
				column.fieldname === 'advance_amount' ||
				column.fieldname === 'expenses_amount' ||
				column.fieldname === 'driver_expenses_amount')) {
				if (value && value !== 0) {
					return `<strong style="color: #2c3e50;">${frappe.format(value, {fieldtype: 'Currency'})}</strong>`;
				}
				return `<strong style="color: #2c3e50;">-</strong>`;
			}
			
			return `<strong style="color: #2c3e50;">${value || ''}</strong>`;
		}
		
		// Format commission amounts
		if (column.fieldname && (column.fieldname.endsWith('_commission') || 
			column.fieldname === 'total_commission' || 
			column.fieldname === 'net_commission' ||
			column.fieldname === 'nolon_amount' ||
			column.fieldname === 'remaining_advance' ||
			column.fieldname === 'advance_amount' ||
			column.fieldname === 'expenses_amount' ||
			column.fieldname === 'driver_expenses_amount')) {
			if (value && value !== 0) {
				return frappe.format(value, {fieldtype: 'Currency'});
			}
			return "";
		}
		
		// Format driver expenses details
		if (column.fieldname === 'driver_expenses_details') {
			if (value) {
				return `<span title="${value}">${value.length > 50 ? value.substring(0, 50) + '...' : value}</span>`;
			}
			return "";
		}
		
		// Use default formatter for other fields
		return default_formatter(value, row, column, data);
	},
	
	"initial_depth": 0,
	"is_tree": false
};

// Copyright (c) 2025, Mo Transport Custom
// License: MIT

frappe.query_reports["Mustakhlas Balance"] = {
	filters: [
		{
			fieldname: "customer",
			label: __("المستخلص"),
			fieldtype: "Link",
			options: "customers",
			reqd: 0,
		},
		{
			fieldname: "from_date",
			label: __("من تاريخ"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
			width: "60px",
		},
		{
			fieldname: "to_date",
			label: __("إلى تاريخ"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
			width: "60px",
		}
	],
	
	formatter: function(value, row, column, data, default_formatter) {
		// Format summary and remaining rows
		if (row.is_summary || row.is_remaining) {
			if (column.fieldname === "certificate_number" || 
				column.fieldname === "bill_of_lading" || 
				column.fieldname === "transfer_date" ||
				column.fieldname === "container_count" ||
				column.fieldname === "unit_price" ||
				column.fieldname === "transfer_value" ||
				column.fieldname === "receipts_value") {
				return "";
			}
		}
		
		// Format empty values
		if (value === null || value === undefined || value === "") {
			return "";
		}
		
		// Use default formatter for other columns
		return default_formatter(value, row, column, data);
	},
	
	onload: function(report) {
		// Add custom styling for summary and remaining rows
		report.page.add_inner_button(__("تصدير إلى Excel"), function() {
			var filters = report.get_filter_values();
			window.open(`/api/method/mo_transport_custom.reports.mustakhlas_balance.mustakhlas_balance.export_to_excel?${frappe.utils.make_query_string(filters)}`);
		});
	}
};

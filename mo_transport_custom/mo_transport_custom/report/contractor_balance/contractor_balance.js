// Copyright (c) 2025, Mo Transport Custom
// License: MIT

frappe.query_reports["Contractor Balance"] = {
	filters: [
		{
			fieldname: "contractor",
			label: __("المقاول"),
			fieldtype: "Link",
			options: "Subcontractor",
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
	]
};

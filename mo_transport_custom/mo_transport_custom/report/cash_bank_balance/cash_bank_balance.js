// Copyright (c) 2025, Mo Transport Custom
// License: MIT

frappe.query_reports["Cash Bank Balance"] = {
	filters: [
		{
			fieldname: "cash_bank",
			label: __("الخزنة والبنوك"),
			fieldtype: "Link",
			options: "Cash and Banks",
			reqd: 0,
			default: "العهده اليومية",
		},
		{
			fieldname: "from_date",
			label: __("من تاريخ"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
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
		},
		{
			fieldname: "transaction_type",
			label: __("نوع المعاملة"),
			fieldtype: "Select",
			options: "\nدواخل\nخوارج\nتحويل نقدي",
			reqd: 0,
		}
		// {
		// 	fieldname: "group_by",
		// 	label: __("تجميع حسب"),
		// 	fieldtype: "Select",
		// 	options: "\nتجميع حسب الخزنة والبنوك\nتجميع حسب نوع المعاملة",
		// 	default: "تجميع حسب الخزنة والبنوك",
		// 	reqd: 0,
		// }
	]
};

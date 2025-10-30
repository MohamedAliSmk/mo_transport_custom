# -*- coding: utf-8 -*-
import frappe

def test_transaction_type_filter():
	"""Test that transaction_type filter works correctly"""
	from mo_transport_custom.report.cash_bank_balance.cash_bank_balance import get_all_transactions
	
	# Test with no transaction type filter (should get all)
	filters_no_type = {
		"from_date": "2025-01-01",
		"to_date": "2025-12-31"
	}
	all_transactions = get_all_transactions(filters_no_type)
	print(f"All transactions count: {len(all_transactions)}")
	
	# Test with specific transaction type filter
	filters_receivables = {
		"from_date": "2025-01-01",
		"to_date": "2025-12-31",
		"transaction_type": "مقبوضات"
	}
	receivables_only = get_all_transactions(filters_receivables)
	print(f"Receivables only count: {len(receivables_only)}")
	
	# Test with payables filter
	filters_payables = {
		"from_date": "2025-01-01",
		"to_date": "2025-12-31",
		"transaction_type": "مدفوعات"
	}
	payables_only = get_all_transactions(filters_payables)
	print(f"Payables only count: {len(payables_only)}")
	
	# Test with cash transfer filter
	filters_transfer = {
		"from_date": "2025-01-01",
		"to_date": "2025-12-31",
		"transaction_type": "تحويل نقدي"
	}
	transfers_only = get_all_transactions(filters_transfer)
	print(f"Transfers only count: {len(transfers_only)}")
	
	# Verify that filtering works
	transaction_types_receivables = set(trans.get("transaction_type") for trans in receivables_only)
	transaction_types_payables = set(trans.get("transaction_type") for trans in payables_only)
	transaction_types_transfers = set(trans.get("transaction_type") for trans in transfers_only)
	
	print(f"Receivables transaction types: {transaction_types_receivables}")
	print(f"Payables transaction types: {transaction_types_payables}")
	print(f"Transfers transaction types: {transaction_types_transfers}")
	
	# Verify filtering is working correctly
	assert transaction_types_receivables == {"مقبوضات"} or len(receivables_only) == 0, "Receivables filter not working"
	assert transaction_types_payables == {"مدفوعات"} or len(payables_only) == 0, "Payables filter not working"
	assert transaction_types_transfers == {"تحويل نقدي"} or len(transfers_only) == 0, "Transfers filter not working"
	
	print("✅ Transaction type filter test passed!")

if __name__ == "__main__":
	test_transaction_type_filter()

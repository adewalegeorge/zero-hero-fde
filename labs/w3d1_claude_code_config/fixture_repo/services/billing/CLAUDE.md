# Billing service

- Money is always `Decimal`, never `float`.
- Invoice numbers come from `billing.numbering.next_invoice_number()`. Don't
  generate them anywhere else.

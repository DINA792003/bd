# PaymentInstallment: Phase 2 Salesforce automation findings

- CRM `PaymentInstallment` is a metadata-backed installment schedule/payment record. Salesforce has no `Payment_Installment__c` object; the nearest source object is `Receipt_Line_Item__c`, which represents actual receipt line items rather than scheduled installments.
- `Receipt_Line_Item__c` extraction found 44 raw Apex assignments, 16 class-level live-filter assignments, and 0 Flow field writes. The active-trigger inventory contains no trigger for this object.
- The live-filter assignments are from the user-action `ReceiptController.insertValues` and `UnitFundTransferController.processPaymentReallocation` workflows, plus `BookingController.bookingAmountReceipt`, which has no call site in retrieved sources. The related `Receipt__c` PDF-trigger side effect is tracked in `summary_receipt.md`.
- No direct background automation mapping to CRM `PaymentInstallment` was identified. Reproducing receipt line items would require reconciling the user-action workflow and receipt relationship; no new object was added.

# Receipt (Salesforce `Receipt__c`): Phase 2 automation findings

## Extraction
- 107 raw Apex assignments; the class-level live filter reports 38 across `BookingController`, `ReceiptController`, `UnitFundTransferController`, and `UnitSwapController`.
- Method-level review: the 13 `ReceiptController.insertValues` assignments and the Unit Fund Transfer / Unit Swap assignments are user-action controller writes. `BookingController.bookingAmountReceipt` has no call site in the retrieved sources.
- 0 active Flow field writes.

## Active background automation
- `ReceiptTrigger` is active on after-update. When `Approval_Status__c` changes to `Approved`, it calls `ReceiptPDFGenerator.generateAndAttachPDF`, which renders the Visualforce receipt and attaches it as a Salesforce `ContentVersion`. The trigger itself writes no Receipt fields.
- CRM final Finance approval updates `approvalStatus` to `APPROVED`; the approved-only PDF endpoint generates a PDF on demand. CRM has no file/content attachment model to persist and attach that PDF automatically, so the Salesforce trigger's file side effect remains unsupported without adding a model.

## Other scope
- `ReceiptController` and transfer/swap controller field assignments are user actions, not background field automation. `Receipt_Line_Item__c` has no corresponding CRM object; adding one is outside the approved model scope.

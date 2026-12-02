# Unit (Salesforce `Plot__c`): Phase 2 automation findings

## Extraction
- 148 raw Apex field assignments; 39 live assignments across `BookingController`, `BookingDashboardController`, `BookingDashboardTabController`, `UnitPriceChangeController`, `UnitSwapController`, and `UnitReservationTrigger`.
- The live Apex inventory is mainly controller/UI writes. The active `UnitReservationTrigger` contributes four writes to the related Plot: status, customer, executive, and reservation comments.
- 7 Flow writes across 3 flows: 2 Booking cancellation updates, 4 `Swap_Lead` screen-flow updates, and 1 scheduled `unit_auto_Released` update.

## Implemented background mapping
- `Booking_Cancellation_Pending_Status`: Booking cancellation request sets the related Unit's `Unit_Cancellation_Status__c` to `Pending`; approval changes it to `Approved` only if the Unit is currently `Pending`. Rejection has no Unit-writing branch in the Salesforce Flow.
- The CRM stores the Salesforce field in Unit `customFields`; added its Text(50) field definition to the standard Unit field seed. Writes are tenant-scoped, transactional, and audited as `SF_TRIGGER_RULE`.
- Sources: `flows/Booking_Cancellation_Pending_Status.flow-meta.xml`, CRM cancellation request/review routes.

## Not implemented / excluded
- `UnitTrigger` closes related `Unit_Reservation__c` records and stamps `Successfully_Closed_Time__c` when a Plot changes to `Blocked`. CRM has no Unit Reservation object or equivalent data, and adding a model is outside the approved scope.
- `UnitReservationTrigger` clears Plot status/customer/executive/reservation comments when a reservation becomes `Unreserved`; it also depends on the missing Unit Reservation model and lifecycle.
- `unit_auto_Released` writes `Available` only to records already `Available`; it is a value no-op. Its `CreatedById`-empty filter is also not a valid match for normal Salesforce-created records.
- `Swap_Lead` is a screen flow. Controller and screen-flow assignments are user actions, not background automation; reconciliation against CRM UI workflows remains open.
- The Salesforce field-value inventory has no Plot__c registry rows yet, so the generated summary script is not applicable; this report records the extracted source findings directly.

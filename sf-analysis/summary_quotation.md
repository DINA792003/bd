# Quotation: Phase 2 Salesforce automation findings

- The CRM `Quotation` model is created by the native CRM Quotation Builder; the retrieved Salesforce metadata contains no `Quotation__c` object and no active automation on standard `Quote`.
- Apex extraction for Salesforce `Quote`: 0 assignments, 0 live assignments. Active Flow extraction: 0 field writes. No Quote workflow or approval process was found.
- `GetAQuote_MobileAPI` and `RequestQuote_MobileAPI` create Lead records and API logs, not Quote records; their Lead writes are tracked in the Lead inventory.
- No direct Salesforce-to-CRM Quotation field mapping was identified or added.

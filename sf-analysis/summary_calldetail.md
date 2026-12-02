# Call_Detail__c: Salesforce field-value rules vs CRM

| Scope | Rules | Fields | Match | Mismatch | Unresolved | Not implemented | Dependency missing | Field missing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Background automation (triggers, handlers, flows, batch, approval) | 9 | 5 | 9 | 0 | 0 | 0 | 0 | 0 |
| Inbound REST / web-service APIs | 59 | 20 | 0 | 0 | 0 | 49 | 0 | 10 |
| User actions (LWC / Aura / VF controllers, screen flows) | 7 | 4 | 0 | 0 | 0 | 4 | 0 | 3 |
| **All** | 75 | 24 | 9 | 0 | 0 | 53 | 0 | 13 |

## MISMATCH: CRM behaviour differs from Salesforce (0)


## DEPENDENCY_MISSING (0)


## FIELD_MISSING_IN_CRM (13)

- **Account__c**
  - `classes/mCubeController.cls:804` (telephony provider call -> mCubeController.inboundCall): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Account__c.
  - `classes/mCubeController.cls:874` (telephony provider call -> mCubeController.inboundCall): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Account__c.
- **Booking__c**
  - `classes/PulseApex.cls:31` (telephony provider call -> PulseApex.createOutboundTask): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Booking__c.
- **Call_Comments__c**
  - `classes/PulseApex.cls:503` (telephony provider call -> PulseApex.handleFollowUp): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Call_Comments__c.
  - `classes/mCubeController.cls:1021` (user action -> mCubeController.updateCallDisposition1 (invoked by: class MakeCallController, class callController, class PulseApex)): UI action, not background automation. No CRM CallDetail field for Call_Comments__c.
  - `classes/mCubeController.cls:831` (telephony provider call -> mCubeController.inboundCall): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Call_Comments__c.
  - `classes/mCubeController.cls:901` (telephony provider call -> mCubeController.inboundCall): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Call_Comments__c.
  - `classes/mCubeController.cls:905` (telephony provider call -> mCubeController.inboundCall): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Call_Comments__c.
  - `classes/mCubeController.cls:985` (user action -> mCubeController.updateCallDisposition (invoked by: class MakeCallController, class callController, class PulseApex)): UI action, not background automation. No CRM CallDetail field for Call_Comments__c.
- **Call_Rating__c**
  - `classes/PulseApex.cls:504` (telephony provider call -> PulseApex.handleFollowUp): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Call_Rating__c.
  - `classes/mCubeController.cls:1022` (user action -> mCubeController.updateCallDisposition1 (invoked by: class MakeCallController, class callController, class PulseApex)): UI action, not background automation. No CRM CallDetail field for Call_Rating__c.
- **Contact__c**
  - `classes/mCubeController.cls:807` (telephony provider call -> mCubeController.inboundCall): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Contact__c.
  - `classes/mCubeController.cls:877` (telephony provider call -> mCubeController.inboundCall): Telephony provider / dialler integration mapping (mCube / Pulse); the CRM has its own telephony ingestion (telephonyIntegration.ts, telephonyDialpad.ts). No CRM CallDetail field for Contact__c.

## UNRESOLVED in the CRM registry (rule now traced to source) (0)



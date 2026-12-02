# Remaining objects: Salesforce field-value automation vs CRM (Phase 2, 2026-12-02)

| CRM object | Salesforce object | Rules | Background automation | Result |
|---|---|---:|---:|---|
| Company | Account | 1 | 0 | Only community self-registration (MicrobatchSelfRegController) - UI. |
| Project | Project__c | 15 | 0 | Only mobile read APIs (AllProject_MobileAPI, MyWallet_MobileAPI) building response objects. |
| RRQueue | Round_Robin__c | 0 | 0 | No live writes. |
| RRQueueMember | Round_Robin_Member__c | 15 | 1 | UI availability toggles; the only background write is in the unreachable RoundRobinHandler.assignToQueaue. |
| User | User | 57 | 14 | See below. |

## User background automation (14 rules)
- **Availability off at shift end (5 scheduled Flows, DEPENDENCY_MISSING).** Daily, active users with Availability__c = true get Availability__c = false:
  - Pre Sales, Shift_Time__c '06:00 Am - 03:00 Pm' -> 15:00 (Pre_Sales_Availability_Off_at_3_PM)
  - Pre Sales, '09:00 Am - 06:00 Pm' -> 18:00 (Availability_off_at_12_PM, despite its name; CronTrigger 0 0 18)
  - Pre Sales, '09:30 Am - 06:30 Pm' -> 18:30 (Pre_Sales_Availability_Off_at_6_30_PM)
  - Pre Sales, '03:00 Pm - 12:00 Am' -> 23:45 (Pre_Sales_Availability_at_11_45_PM)
  - Profile 'CRM user' (any shift) -> 20:00 (CRM_User_Availability_OFF)
  - CRM: availability is RRQueueMember.isAvailable; the CRM has no user shift time, so the shift filter cannot be applied.
- **Files_Allotted_to_CRM__c (Booking Flow Active_Booking_Count_for_CRM_User, 3 rows, FIELD_MISSING_IN_CRM).** Active booking count per CRM-profile owner; no CRM User field.
- **Round-robin timestamps on User (6 rows, FIELD_MISSING_IN_CRM).** LastAssignmentTime1__c / LastSVAssignmentTime__c / Last_Unqualified_lead_Assigned_Time__c = now in ms. The CRM keeps rotation state on RRQueueMember (lastAssignedAt / lastAssignedTime) - equivalent design, not ported.

Builder: `tools/build_rest_inventory.py`.

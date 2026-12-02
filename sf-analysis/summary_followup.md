# Follow_up__c: Salesforce field-value rules vs CRM

| Scope | Rules | Fields | Match | Mismatch | Unresolved | Not implemented | Dependency missing | Field missing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Background automation (triggers, handlers, flows, batch, approval) | 24 | 8 | 1 | 10 | 0 | 11 | 0 | 2 |
| Inbound REST / web-service APIs | 2 | 2 | 0 | 0 | 0 | 2 | 0 | 0 |
| User actions (LWC / Aura / VF controllers, screen flows) | 12 | 7 | 0 | 0 | 0 | 12 | 0 | 0 |
| **All** | 38 | 11 | 1 | 10 | 0 | 25 | 0 | 2 |

## MISMATCH: CRM behaviour differs from Salesforce (10)

- **Comments__c**
  - `classes/CallDetailTriggerHandler.cls:202` (after update (Call_Detail__c) via CallDetail_Trigger -> handleAfterUpdate): Salesforce (Call_Detail__c after UPDATE, inbound call with Status__c ANSWER): ALL follow-ups of the Lead with Status__c = 'Scheduled' and Scheduled_Date__c = TODAY get Status__c = 'Completed', a fixed Comments__c and Is_System_Cancelled__c = false (CallDetailTriggerHandler.cls:180-230). CRM (routes/callDetails.ts:230-245, on call CREATE, any call type/status): only the single earliest open follow-up of the Lead, any due date, gets isCompleted = true; status, comments and isSystemCancelled are not set.
  - `classes/CallDetailTriggerHandler.cls:227` (after update (Call_Detail__c) via CallDetail_Trigger -> handleAfterUpdate): Salesforce (Call_Detail__c after UPDATE, outbound call with Status__c 'Call Complete'): ALL follow-ups of the Lead with Status__c = 'Scheduled' and Scheduled_Date__c = TODAY get Status__c = 'Completed', a fixed Comments__c and Is_System_Cancelled__c = false (CallDetailTriggerHandler.cls:180-230). CRM (routes/callDetails.ts:230-245, on call CREATE, any call type/status): only the single earliest open follow-up of the Lead, any due date, gets isCompleted = true; status, comments and isSystemCancelled are not set.
- **Is_System_Cancelled__c**
  - `classes/CallDetailTriggerHandler.cls:203` (after update (Call_Detail__c) via CallDetail_Trigger -> handleAfterUpdate): Salesforce (Call_Detail__c after UPDATE, inbound call with Status__c ANSWER): ALL follow-ups of the Lead with Status__c = 'Scheduled' and Scheduled_Date__c = TODAY get Status__c = 'Completed', a fixed Comments__c and Is_System_Cancelled__c = false (CallDetailTriggerHandler.cls:180-230). CRM (routes/callDetails.ts:230-245, on call CREATE, any call type/status): only the single earliest open follow-up of the Lead, any due date, gets isCompleted = true; status, comments and isSystemCancelled are not set.
  - `classes/CallDetailTriggerHandler.cls:228` (after update (Call_Detail__c) via CallDetail_Trigger -> handleAfterUpdate): Salesforce (Call_Detail__c after UPDATE, outbound call with Status__c 'Call Complete'): ALL follow-ups of the Lead with Status__c = 'Scheduled' and Scheduled_Date__c = TODAY get Status__c = 'Completed', a fixed Comments__c and Is_System_Cancelled__c = false (CallDetailTriggerHandler.cls:180-230). CRM (routes/callDetails.ts:230-245, on call CREATE, any call type/status): only the single earliest open follow-up of the Lead, any due date, gets isCompleted = true; status, comments and isSystemCancelled are not set.
  - `triggers/FollowUpTrigger.trigger:78` (before update (Follow_up__c)): Rule traced (registry entry was unresolved): before update, ANY change of Status__c sets Is_System_Cancelled__c = false. CRM resets FollowUp.isSystemCancelled only in the complete and reopen routes (routes/followUps.ts:583, 639); a status change through PUT /follow-ups/:id leaves it unchanged.
- **OwnerId**
  - `triggers/SLeadTrigger.trigger:624` (after update (Lead)): Lead after update: OwnerId changed and Lead_Status__c is not 'Recovery - Pre Sales'/'Recovery - Sales' -> Scheduled follow-ups get the Lead owner (SLeadTrigger:500-502, 617-627). CRM round robin does the same and skips LOST / Recovery leads (leadReopenLifecycle.ts:24-39). The manual owner change (leadOwnerChange.ts:82 -> reassignScheduledChildrenToOwner) moves them WITHOUT the Recovery check.
- **Status__c**
  - `applyReopenedLeadSideEffects (leadReopenLifecycle.ts:82-89)` (CRM-only rule): CRM cancels every Scheduled follow-up (isSystemCancelled = true) when a lost Lead is re-opened by a new enquiry. Salesforce does not: the re-open sets Lead_Status__c = 'New Enquiry', which is not one of the statuses that cancel follow-ups (SLeadTrigger:496).
  - `classes/CallDetailTriggerHandler.cls:201` (after update (Call_Detail__c) via CallDetail_Trigger -> handleAfterUpdate): Salesforce (Call_Detail__c after UPDATE, inbound call with Status__c ANSWER): ALL follow-ups of the Lead with Status__c = 'Scheduled' and Scheduled_Date__c = TODAY get Status__c = 'Completed', a fixed Comments__c and Is_System_Cancelled__c = false (CallDetailTriggerHandler.cls:180-230). CRM (routes/callDetails.ts:230-245, on call CREATE, any call type/status): only the single earliest open follow-up of the Lead, any due date, gets isCompleted = true; status, comments and isSystemCancelled are not set. Picklist value 'Completed' is in the Salesforce picklist.
  - `classes/CallDetailTriggerHandler.cls:226` (after update (Call_Detail__c) via CallDetail_Trigger -> handleAfterUpdate): Salesforce (Call_Detail__c after UPDATE, outbound call with Status__c 'Call Complete'): ALL follow-ups of the Lead with Status__c = 'Scheduled' and Scheduled_Date__c = TODAY get Status__c = 'Completed', a fixed Comments__c and Is_System_Cancelled__c = false (CallDetailTriggerHandler.cls:180-230). CRM (routes/callDetails.ts:230-245, on call CREATE, any call type/status): only the single earliest open follow-up of the Lead, any due date, gets isCompleted = true; status, comments and isSystemCancelled are not set. Picklist value 'Completed' is in the Salesforce picklist.
  - `normalizeOverdueFollowUps (leadWorkflowExtras.ts:78-95), run when follow-up / lead lists load and by the scheduler (leadWorkflowExtras.ts:114)` (CRM-only rule): CRM marks every open follow-up MISSED (isMissed = true, status 'MISSED') as soon as dueDate <= now. Salesforce's equivalent batch (Batch_MissedFollowUps) is not scheduled, and the active Flow only marks it Awaited 10 minutes after the due time, keeping it Scheduled.

## DEPENDENCY_MISSING (0)


## FIELD_MISSING_IN_CRM (2)

- **Owner_s_Manager__c**
  - `triggers/FollowUpTrigger.trigger:73` (before update (Follow_up__c)): Rule traced (registry entry was unresolved): when Status__c changes to 'Completed', RoleHierarchyHelper.getReportingUsersWithLevel(OwnerId, 2) walks up the owner's role hierarchy and returns the first 2 ACTIVE users in the parent roles; Owner_s_TL__c = the user at the lowest level, Owner_s_Manager__c = the user at the highest level (FollowUpTrigger:43-73, RoleHierarchyHelper.cls). The CRM has the data (Role.parentRoleId) but FollowUp has no Owner's TL / Owner's Manager field.
- **Owner_s_TL__c**
  - `triggers/FollowUpTrigger.trigger:72` (before update (Follow_up__c)): Rule traced (registry entry was unresolved): when Status__c changes to 'Completed', RoleHierarchyHelper.getReportingUsersWithLevel(OwnerId, 2) walks up the owner's role hierarchy and returns the first 2 ACTIVE users in the parent roles; Owner_s_TL__c = the user at the lowest level, Owner_s_Manager__c = the user at the highest level (FollowUpTrigger:43-73, RoleHierarchyHelper.cls). The CRM has the data (Role.parentRoleId) but FollowUp has no Owner's TL / Owner's Manager field.

## UNRESOLVED in the CRM registry (rule now traced to source) (0)



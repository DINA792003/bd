# Salesforce → CRM field-value tagging: progress

Org: `dctorg` (sandbox, read-only). CRM tenant: DCT-RE (`cmwxhltrl0000paq8ltisghwq`), local DB `dct_crm`.

## Status

| Object | Phase 1 | Phase 2 | Phase 3 | Phase 4 | Commit |
|---|---|---|---|---|---|
| Lead | done | done | done (defaults below) | done | NOT committed: edited files overlap uncommitted work already in the tree |
| Enquiry (SF Related_Source__c) | done | done - `summary_enquiry.md` | done (1 approved fix) | done | NOT committed (same overlap as Lead) |
| FollowUp (SF Follow_up__c) | done | done (awaiting approval) - `summary_followup.md` | — | — | — |
| SiteVisit | done | done | partial - supported mappings implemented; dependencies noted below | focused tests pass | — |
| Booking | done | done | partial - supported mappings implemented; dependencies noted below | 37 focused tests pass | — |
| Unit (Salesforce Plot__c) | done | done | partial - cancellation field mapping implemented; dependencies noted below | 42 focused tests pass; API typecheck passes | — |
| Quotation | done | done - no direct Salesforce object automation found | no field mappings identified | — | — |
| Receipt | done | done | partial - PDF attachment side effect blocked by missing CRM file model | no code changes | — |
| PaymentInstallment | done | done - no direct Salesforce object automation found | no field mappings identified; receipt-line UI workflows remain separate | — | — |
| Task (no automation), CallDetail | done | done | done | done | NOT committed |
| Company, Project, RRQueue, RRQueueMember, User | done | done - `summary_rest.md` | done (shift-end availability, files allotted) | done | see commit |

## Phase 1 artefacts (whole org, reused for every object)
- `force-app/main/default/`: ApexTrigger, ApexClass, Flow, FlowDefinition, CustomObject (custom + Lead), Workflow (Lead, Follow_up__c, Site_Visit__c, Related_Source__c), CustomMetadata, ApprovalProcess, LWC, Aura, ApexPage, ApexComponent, QuickAction, Layout.
- `queries/active_flows.json` (FlowDefinitionView, IsActive=true: 119 rows), `queries/active_triggers.json` (30), `queries/cron.json` (23), `queries/general_setup.json`, `queries/labels.json`, `queries/Site_Visit_active.json` (active v2 of the Site_Visit flow; the retrieve returned a Draft).
- `crm/lead_fields.tsv`, `crm/lead_picklists.tsv`: CRM FieldDefinitions / picklists for Lead.

Deviations from PROMPT.md commands (noted for re-runs):
- `-m CustomSetting` is not a Metadata API type; custom settings come with `CustomObject`.
- The `CustomObject` wildcard skips standard objects; `CustomObject:Lead` and `Workflow:<obj>` were retrieved explicitly.
- The Tooling `Flow` object has no `TriggerType` column; `FlowDefinitionView` was used instead.

## Re-running Phase 2 for an object
```
python3 -I tools/extract_apex.py <SObject> force-app/main/default work_<obj>_apex_raw.json
python3 -I tools/reachability.py force-app/main/default work_<obj>_apex_raw.json queries/active_flows.json work_reachability.json
python3 -I tools/filter_live.py work_<obj>_apex_raw.json work_reachability.json queries/active_triggers.json work_<obj>_apex_live.json
python3 -I tools/extract_flows.py <SObject> force-app/main/default/flows queries/active_flows.json work_<obj>_flows.json
python3 -I tools/build_lead_inventory.py     # Lead-specific judgement table; copy per object
python3 -I tools/summarize.py <SObject>
```

## Lead: Phase 2 results
- 545 rules for 153 fields: 242 background automation, 74 inbound API, 229 UI actions.
- Outputs: `field_value_rules.json`, `field_value_matrix.csv`, `summary_lead.md`.

### Open items for the user's decision
1. 52 MISMATCH rows (`summary_lead.md`), including 11 fields the CRM clears on re-open that Salesforce leaves alone.
2. 14 fields the CRM registry writes as `customFields.sf_*` keys that have no Lead FieldDefinition (removed in the Enquiry migration).
3. Missing dependencies: Campaign, Sub_Campaign__c, Channel_Partner__c objects; Lead record types; approval process engine; Country_Code_Mapping__mdt (227 rows); Gupshup package.
4. Whether UI-action and inbound-API input mappings (303 rows) are in scope for Phase 3, or only background automation (242 rows).
5. Picklist values written by Salesforce code that are not in the picklist: Lead_source__c 'Mobile App', 'Pulse', 'RCS'; Lead_Status__c 'Post Allocation Follow-Up', 'Allocate to SVC'.

## Lead: Phase 3 / 4 (2026-12-01)
Defaults used because the three Phase 2 questions were not answered: MISMATCH rules left unchanged; scope = background automation only; missing dependencies left as DEPENDENCY_MISSING.

- DB backup: `backups/dct_crm_before_lead_phase3_20261201_181508.dump` (pg_dump -Fc, local `dct_crm`).
- New: `apps/api/src/services/salesforceLeadRules.ts` (+ `.test.ts`, 24 tests). Rules, sourceRefs, writer `applySalesforceRuleWrites` (history = AuditLog action `SF_TRIGGER_RULE`, userId null / actor system).
- Hooks: `enquiryProcessing.processLeadEnquiry` (new lead), `routes/leads.updateLeadRecord` (lead edit; customFields write is now rebased so round-robin stamps survive), `rrQueue.assignLeadToProjectRoundRobinInTransaction`, `routes/bookings` (create, registration, cancellation of a registered booking), `routes/siteVisits` + `siteVisitMissedJob` (Is_SV_Completed__c), `leadEventTagging.tagLeadSiteVisitEvents` (Rating HOT).
- Registry (`leadEventTagging.ts`): 60 entries / 51 implemented / 9 unresolved -> 84 / 77 / 7. New optional `sourceRef`. First_Approach_On__c, Type_of_lead__c -> implemented; Campaign_std__c, Sub_Campaign__c, Channel_Partner__c, Secondary_Country__c keep `unresolved` with the traced rule + missing dependency.
- Field metadata: lookupObject='User' on sf_Lead_Pull_Requested_By__c, sf_Pre_sales_user__c, sf_Sales_User__c, sf_Closed_Lost_By__c, sf_Pushed_By__c (all were empty). Tagged fields 48 -> 53 (Lead 2 -> 7). Script: `tools/apply_lead_lookup_tags.py --dry-run|--apply`.
- Audit whitelist: `routes/fieldDefinitions.ts` FIELD_UPDATED now records lookupObject / lookupField.
- UI read-only: no change. The Salesforce 'Lead Layout' shows every field these rules write as Edit (none Readonly).
- Backfill: not done (optional; needs approval).
- Verify: vitest 986 passed / 7 failed (the same 7 failures as before the change: dataAdministration.lead-import, units.tenant); tsc clean; eslint 8 errors / 491 warnings (same as before). End-to-end `tools/e2e_lead_rules.ts`: 26/26 checks, test leads removed afterwards.

### Still open for Lead
- MISMATCH (automation 55 rows), incl. two found in Phase 3/4: (a) CRM re-open reset writes `sf_RNR_date__c`, `sf_status_change_date__c`, `sf_Last_comment__c` (wrong case) so the real fields are never cleared; (b) CRM stores canonical source codes ('WEBSITE') in sf_Lead_source__c / First / Last source, Salesforce stores picklist labels ('Website').
- DEPENDENCY_MISSING (automation 52 rows): Lead record types, approval process (pull request), Campaign / Sub_Campaign__c / Channel_Partner__c objects, Country_Code_Mapping__mdt, Gupshup package.
- Deferred NOT_IMPLEMENTED: 15 CallDetail rules (call type / status / owner-profile mapping needed - do with Task/CallDetail); OwnerId round-robin algorithm not compared.
- Not committed - see final message.

## Enquiry (Salesforce Related_Source__c): Phase 2 (2026-12-01)
- 62 rules / 22 fields: 56 automation (RelatedSourceHandler afterinsertLogic2 / addRelatedSource / addRelatedSource2 + Flow Site_visit_credit), 6 UI (call panel country-code back-fill).
- No trigger, workflow rule or approval process on Related_Source__c.
- Builder: `tools/build_enquiry_inventory.py`; summary `summary_enquiry.md`.
- Open: Site_visit_credit flow has no Lead filter (suspected Salesforce bug) - decide whether to reproduce it.

## Enquiry: Phase 3 / 4 (approved 2026-12-01, defaults)
- Automation rules: 25 MATCH, 24 MISMATCH (left unchanged by rule), 5 DEPENDENCY_MISSING (Campaign / Sub_Campaign__c objects), 2 NOT_IMPLEMENTED (Site_visit_credit flow - suspected Salesforce bug, not reproduced; no answer given).
- Registry: no change (implemented entries that match are not modified; nothing NOT_IMPLEMENTED/UNRESOLVED is implementable).
- Lookup tags: none - the lookups automation writes (Campaign_std__c, Sub_Campaign__c, Channel_Partner__c) point to objects the CRM does not have.
- Read-only UI: none - every automated field is 'Edit' on 'Enquiry Source Layout'.
- Tests / tsc / lint: no code changed, so the Lead results stand.
- Waiting on decisions: the 24 MISMATCH rows (see summary_enquiry.md) and the Site_visit_credit flow.
- Approved fix (2026-12-01): matched/duplicate enquiries now take attributes Allocated_Project__c and type_of_lead__c from the INCOMING enquiry (blank included) - `extractMatchedEnquiryAttributes` in apps/api/src/services/enquiryFieldMap.ts, used at enquiryProcessing.ts:497; 2 tests in enquiryFieldMap.test.ts. vitest 988 passed / same 7 pre-existing failures; tsc clean; eslint unchanged.
- Remaining Enquiry MISMATCH rows (phone/country code format, source code format, Channel Partner on original enquiry, Sub Campaign name vs ID) and the Site_visit_credit flow: SKIPPED by user decision.

## FollowUp (Salesforce Follow_up__c): Phase 2 (2026-12-01)
- 38 rules / 11 fields: 24 automation (FollowUpTrigger, SLeadTrigger after update, CallDetailTriggerHandler, Batch_MissedFollowUps, Flow Follow_Up_Notification1 scheduled path), 2 inbound API, 12 UI.
- Batch_MissedFollowUps is inactive: the org has no scheduled Apex job (queries/scheduled_apex.json). The same applies to Batch_PresalesLeadShuffle (Lead).
- No workflow rule or approval process on Follow_up__c.
- Lead-side follow-up rules (Followup_Count__c, Next_follow_up_Date__c, Lead_Status__c, Followup_Scheduled__c) are in the Lead inventory.
- Builder: `tools/build_followup_inventory.py`; summary `summary_followup.md`.

## Resumed scope: all existing CRM objects (2026-12-01)
- User approved implementing Salesforce automation mappings for existing CRM object models; do not add new CRM object models. Previously deferred mismatches are in scope for Salesforce parity; unavailable data/dependencies remain explicitly blocked.
- FollowUp: `salesforceFollowUpRules.ts` implements the awaited scheduled path, Recovery/Booked cancellation, status-change reset, and owner role-hierarchy tags. Cancellation is tenant/status scoped and recalculates Lead tags only after successful updates; CRM-only cancellation on Lead re-open was removed. Manual Lead owner changes now use the Recovery-aware child reassignment helper. Focused Follow-up/lifecycle/owner-change tests pass; API typecheck passes.
- SiteVisit: `salesforceSiteVisitRules.ts` implements the active one-hour scheduled path for CRM `SCHEDULED` visits (Awaited flag, fixed Feedback, Is_System_Cancelled), with system-field reset and cancellation timestamp on status changes. Lead `Site_Visit_Schedule_Date__c` is copied from every inserted visit and cleared on status changes away from Scheduled; completion writes Lead `Lead_Status__c = 'Site Visit Completed'` and status-driven `Is_SV_Completed__c`. Site Visit creation paths in the API, GRE, and enquiry processing are covered.
- SiteVisit limitations: CRM `SiteVisitStatus` has no `RESCHEDULED` value, so that Flow branch is unresolved; manager/role hierarchy and record-type-dependent creation remain blocked. The CRM-only midnight MISSED status workflow is retained separately from Salesforce's one-hour Awaited path. SiteVisit lifecycle no longer recalculates Lead `Next_Site_visit_Date__c`, `Site_visit_Project__c`, or `Site_Visit_Feedback__c`; cross-object Project writes remain unresolved.
- SiteVisit verification: API typecheck passed; 64 focused tests passed across the Salesforce rule, tagging, scheduler, and completion suites. The Lead scheduling route regression suite passes 36 tests.
- Still to reconcile: FollowUp CallDetail-driven completion/cancellation/comments, SiteVisit's blocked dependencies, Unit reservation dependencies and UI/controller paths, Receipt's automatic PDF attachment / Receipt_Line_Item UI workflows, Task/CallDetail, and the remaining models.

## Booking: Phase 2 / supported automation mappings (2026-12-02)
- Extraction: 493 raw Apex assignments, 115 live assignments, and 28 Flow writes. UI/controller writes were separated from active background automation.
- Implemented in `apps/api/src/services/salesforceBookingRules.ts`: Booking DateTime from CreatedDate; most-recent matching completed Site Visit date; Lead Pre-Sales user copy; owner TL/manager tags using CRM role hierarchy; rejection of a pre-booking cancellation sets the Booking stage to Blocked and clears the flag; the three active completion flags stamp their corresponding timestamps when changed to true.
- Existing Booking hooks already reproduce the Lead `Booked` status and registered-booking recalculation. Added `BLOCKED` to BookingStage and its picklist migration for the rejected-cancellation rule.
- History: changed Salesforce rule values are recorded as `SF_TRIGGER_RULE` Booking audit rows.
- Blocked/deferred: `Sales_Manager_Name__c` needs the Salesforce User.Manager relation, which the CRM User model lacks; Push Booking To CRM depends on Salesforce post-sales assignment eligibility (Files_Allotted_to_CRM, Availability, project CRM manager, and assignment stamps) not represented by CRM; Active Booking Count writes a User field the CRM User model cannot store. Booking flows writing Unit cancellation status and Site Visit rating are tracked for the respective Unit/SiteVisit object phases. Email, notification, sharing, and screen-flow actions are not field-value mappings; Booking delete/undelete has no CRM route.
- Verification: Prisma client generated; API typecheck passes; Booking rules and routes: 37 tests pass.

## Unit (Salesforce Plot__c): Phase 2 / supported automation mappings (2026-12-02)
- Extraction: 148 raw Apex assignments, 39 live assignments across five controllers and `UnitReservationTrigger`; 7 Flow writes across `Booking_Cancellation_Pending_Status`, `Swap_Lead`, and `unit_auto_Released`.
- Implemented: Booking cancellation request sets the associated Unit's `Unit_Cancellation_Status__c` to `Pending`; approval changes it to `Approved` only if the Unit is currently `Pending`. The Salesforce Text(50) field is added to the standard Unit field seed; writes are tenant-scoped and audited as `SF_TRIGGER_RULE`. The cancellation rejection path has no Unit-writing branch and leaves this tag unchanged.
- Blocked: `UnitTrigger` closes related `Unit_Reservation__c` records and stamps `Successfully_Closed_Time__c` when a Plot becomes Blocked; `UnitReservationTrigger` clears Plot status/customer/executive/reservation comments when a reservation becomes Unreserved. CRM has no Unit Reservation model or equivalent lifecycle; no new model was added.
- `unit_auto_Released` selects records already Available and writes Available again (value no-op); its CreatedById-is-empty filter also does not match normal Salesforce-created records. `Swap_Lead` is a screen flow; UI/controller action reconciliation remains open.
- Details: `summary_unit.md`; source extraction artifacts: `work_unit_apex_raw.json`, `work_unit_apex_live.json`, `work_unit_flows.json`, `work_reachability_unit.json`.
- Verification: Unit-rule service, Booking route, and standard metadata seed tests pass (42 total); API typecheck passes.

## Quotation: Phase 2 Salesforce automation findings (2026-12-02)
- CRM Quotation is a native CRM Builder object; no corresponding Salesforce `Quotation__c` object or active automation on standard `Quote` was found.
- Salesforce `Quote` extraction found 0 Apex assignments and 0 Flow field writes; no Quote workflow or approval process was found.
- `GetAQuote_MobileAPI` and `RequestQuote_MobileAPI` create Lead records and API logs, not Quote records; the Lead writes are tracked in the Lead inventory.
- Details: `summary_quotation.md`; extraction artifacts: `work_quotation_apex_raw.json`, `work_quotation_apex_live.json`, `work_quotation_flows.json`, `work_reachability_quotation.json`.

## Receipt (Salesforce Receipt__c): Phase 2 automation findings (2026-12-02)
- Extraction: 107 raw Apex assignments; 38 class-level live-filter assignments across four controllers; 0 active Flow writes. Method-level review found the assignments are user-action controller writes, except `BookingController.bookingAmountReceipt`, which has no call site in the retrieved sources.
- Active `ReceiptTrigger` writes no Receipt fields. On transition of `Approval_Status__c` to `Approved`, it calls a future method that attaches the generated PDF as Salesforce `ContentVersion`.
- CRM final Finance approval updates `approvalStatus` to `APPROVED` and has an approved-only PDF download endpoint, but no file/content attachment model to persist the automatic Salesforce attachment. `Receipt_Line_Item__c` is also not modeled; no new model was added.
- Details: `summary_receipt.md`; source extraction artifacts: `work_receipt_apex_raw.json`, `work_receipt_apex_live.json`, `work_receipt_flows.json`, `work_reachability_receipt.json`.

## PaymentInstallment: Phase 2 Salesforce automation findings (2026-12-02)
- CRM `PaymentInstallment` is metadata-backed; Salesforce has no `Payment_Installment__c`. `Receipt_Line_Item__c` is the nearest source but represents actual receipt line items, not scheduled installments.
- Receipt line extraction found 44 raw Apex assignments, 16 class-level live-filter assignments, and 0 Flow field writes. No active trigger exists on `Receipt_Line_Item__c`; the filtered assignments are user-action receipt/transfer controllers plus an unreferenced `bookingAmountReceipt` method.
- No direct background automation mapping to PaymentInstallment was identified. Receipt-line UI workflow reconciliation remains separate and no new object was added.
- Details: `summary_paymentinstallment.md`; source artifacts: `work_payment_installment_apex_raw.json`, `work_payment_installment_apex_live.json`, `work_payment_installment_flows.json`, `work_reachability_payment_installment.json`.

## FollowUp Phase 3 - completion notes from session dd-6c (2026-12-02)
- Approved items done: 1 cancel on Recovery/Booked, 2 Awaited after 10 min (no auto-MISSED), 4 reset Is_System_Cancelled on any status change, 5 Owner's TL / Manager. Item 3 (call-driven completion) skipped by user.
- Schema: migration `20261201210000_followup_owner_tl_manager` (FollowUp.ownersTlId / ownersManagerId); applied with psql + `prisma migrate resolve --applied` only (other local migrations are pending and were NOT applied). Backup: `backups/dct_crm_before_followup_phase3_20261201_203852.dump`.
- Field metadata (`tools/apply_followup_field_metadata.py`): FieldDefinitions ownersTlId / ownersManagerId (lookupObject User); awaitedFollowUp editable=false (Salesforce layout Readonly).
- Registry: FollowUp Owner_s_TL__c / Owner_s_Manager__c and Is_System_Cancelled__c -> implemented with sourceRef; new entries Awaited_FollowUp__c / Comments__c and Status__c / Description__c.
- Hooks: bookedBucket.moveLeadToBookedBucket, leads.updateLeadRecord, Move to Recovery route (also fixed: it now re-reads customFields so round-robin stamps are kept), booking create.
- Test fixes: bookedBucket.test.ts mocks salesforceFollowUpRules (+ cancellation assertion); removed unused `status` params from the SiteVisit rule mocks in siteVisits.complete.test.ts / siteVisitMissedJob.test.ts (lint).
- Verified: tsc clean; vitest 1010 passed / 7 failed (same pre-existing 7); eslint 8 errors / 491 warnings (same as baseline).
- Note: SiteVisit, Booking, Unit, Quotation, Receipt, PaymentInstallment and Task/CallDetail work above was done by another session working in parallel, under a broader approval ("previously deferred mismatches are in scope") than the one given in this session.

## CallDetail (Salesforce Call_Detail__c) + Task: Phase 2 (2026-12-02, session dd-6c)
- Task: 0 live Apex assignments and 0 Flow writes on Task (extraction by the parallel session) - nothing to tag.
- CallDetail: 75 rules / 24 fields (9 automation in CallDetailTriggerHandler, 59 telephony-provider API (mCube inboundCall, PulseApex), 7 UI). No Flow writes, no workflow.
- Plus the 15 Lead fields written from Call_Detail__c (call counts, first-call TAT, last attempt/contacted) - in the Lead inventory, NOT_IMPLEMENTED pending the status mapping.
- Blocking decision: Salesforce Status__c values (ANSWER, Call Complete, BUSY, CANCEL, NOANSWER, EXECUTIVE BUSY, ...) vs CRM CallDetail.status (COMPLETED, NO_ANSWER, BUSY, VOICEMAIL, CANCELLED; dialpad also Initiated/Calling/Ended/Completed).
- Builder: `tools/build_calldetail_inventory.py`; summary `summary_calldetail.md`.

## CallDetail Phase 3 (approved 2026-12-02, session dd-6c)
- Approved: call owner rule, Owner's TL / Manager, Inbound Call Type, Called Back, and the 15 Lead call fields; status mapping as proposed (ANSWER / Call Complete = COMPLETED / Completed / Ended; BUSY / CANCEL / NOANSWER = BUSY / CANCELLED / NO_ANSWER; EXECUTIVE BUSY has no CRM value; Pre Sales = Presales).
- Backup: `backups/dct_crm_before_calldetail_phase3_20261202_093814.dump`. Migration `20261202090000_calldetail_salesforce_fields` (CallDetail.ownersTlId, ownersManagerId, inboundCallType, isCalledBack) applied with psql + `prisma migrate resolve --applied`; other pending local migrations untouched.
- Code: `apps/api/src/services/salesforceCallDetailRules.ts` (+ 13 tests). Hooks: routes/callDetails.ts (create = before/after insert; edit = before/after update), routes/telephonyDialpad.ts (create = after insert; status events = before/after update), services/telephonyIntegration.ts inbound createCall (CRM writes inbound calls once, so insert AND update rules run there). History: AuditLog SF_TRIGGER_RULE (objectType CallDetail / Lead).
- Owner phone match is exact (Salesforce behaviour); differing phone formats fall back to the System Administrator.
- Field metadata (`tools/apply_calldetail_field_metadata.py`): FieldDefinitions for the 4 columns (lookups to User, picklist Call-back Call / Fresh Call, checkbox); editable as on the Salesforce layout.
- Registry: 'CallDetail' added to LeadTagMapping.object; 7 new entries (3 Lead call-field groups, 4 CallDetail fields).
- Inventory: CallDetail automation 9/9 IMPLEMENTED_MATCH; the 15 CallDetail-driven Lead rows IMPLEMENTED_MATCH (Lead automation now 104 match / 29 not implemented).
- Verified: tsc clean; vitest 1023 passed / same 7 pre-existing failures; eslint 8 errors / 491 warnings (baseline).
- Open: Lead inventory statuses for Site-Visit-driven Lead fields were judged before the parallel session's SiteVisit code changes and need re-checking in a SiteVisit review.

## Remaining objects: Phase 2 (2026-12-02, session dd-6c)
- Company/Account, Project__c, Round_Robin__c, Round_Robin_Member__c: no background automation writes (UI / mobile API only).
- User: 14 background rules - 5 scheduled availability-off Flows (need user shift time; CRM availability is on RRQueueMember), Files_Allotted_to_CRM__c (no CRM field), 6 round-robin User timestamps (CRM keeps rotation on RRQueueMember).
- Summary `summary_rest.md`; builder `tools/build_rest_inventory.py`.

## User / RRQueueMember Phase 3 + SiteVisit re-check (2026-12-02, session dd-6c)
- Backup: `backups/dct_crm_before_user_rr_phase3_20261202_095700.dump`. Migration `20261202110000_rr_member_shift_user_files_allotted` (RRQueueMember.shiftTime, User.filesAllottedToCrm) applied with psql + migrate resolve only.
- Shift-end availability (`salesforceUserRules.runShiftEndAvailability`, run every minute from normalizeOverdueScheduledItems): once per day per Flow in the tenant timezone (marker AuditLog SF_SCHEDULED_FLOW_RUN; 30-minute catch-up window) members with isAvailable = true, matching shiftTime and user profile Pre Sales / Presales (CRM user / CRM for the 20:00 Flow, any shift) are switched off. Times 15:00 / 18:00 / 18:30 / 23:45 / 20:00 from the Flows' CronTriggers. '09:30 Am - 07:00 Pm' has no Flow, as in Salesforce. shiftTime editable through the RR member create/update API (history entry 'Shift Time').
- Files allotted (`recalculateFilesAllottedToCrm`): CRM-profile owner's bookings with bookingStage in NEW_BOOKING / WELCOME_CALL / WELCOME_MAIL_RECEIPT_SENT / PARENT_DOCUMENT_SENT / QUERIES and status != CANCELLED (mapping of Salesforce Booked / Welcome Call / Agreement / NOC; no CRM NOC approval). Recalculated for new and previous owner on every booking stage / owner change (bookings.ts cancel approval, stage change, registration, welcome call; receipts.ts MIS approve/reject; leads.ts booked owner assignment; salesforceBookingRules BLOCKED). Existing users start at 0 until their bookings next change (backfill not run - needs approval).
- FieldDefinitions (`tools/apply_user_rr_field_metadata.py`): RRQueueMember.shiftTime picklist (5 Salesforce values), User.filesAllottedToCrm number (read-only).
- Tests: salesforceUserRules.test.ts (6); leads.schedule-project.test.ts mocks salesforceUserRules; effectivePermissions.field.test.ts User fixture gets filesAllottedToCrm.
- SiteVisit-driven Lead fields re-checked against the parallel session's code: Lead_Status__c (Scheduled / Completed), Site_Visit_Schedule_Date__c (insert copy / clear on status change) now IMPLEMENTED_MATCH; Next_Site_visit_Date__c / Site_visit_Project__c / Site_Visit_Feedback__c are no longer written on site-visit events (CRM-only mismatch rows removed). Re-open resets unchanged. Lead automation now 108 match / 48 mismatch / 29 not implemented.
- Verified: tsc clean; vitest 1029 passed / same 7 pre-existing failures; eslint 8 errors / 491 warnings.

## Lead round robin = Salesforce RoundRobinHandler.assignLead (2026-12-02, session dd-6c)
- Approved comparison rows: 1 (user-level last assignment), 2 (fallback to unavailable members), 3 (Availability one switch per user), 5 (6 queue levels), 6 (no project = no assignment, already same), 9/10 (Sales creators). Not adopted: 4 (CRM profile / capacity checks kept), 7 (Recovery General RoundRobin), 8 (Channel Partner), 11, 12.
- `rrQueue.ts`: `selectSalesforceLeadRRMemberInTransaction` (+ pure `salesforceRRMemberLists`, `orderMembersBySalesforceLastAssignment`, `pickSalesforceLeadQueue`) replaces the CRM scoring/pointer selection inside `assignLeadToProjectRoundRobinInTransaction` for all lead user types except CRM. Levels: matching-source queue available / any, project-only available / any, any source queue of the project available / any (RoundRobinHandler.cls:296-366). Status / priority / secondary / tertiary queue criteria are not used (Salesforce has none; none configured locally). CRM 'No Source' queues count as source matches. Order: RRQueueMember.lastAssignedTimeUser (existing column, = Last_Assigned_time_user__c formula of User.LastAssignmentTime1__c; stamped on every membership of the user on each lead assignment) nulls first, then createdAt. Per-tenant/user-type advisory lock. Site-visit and CRM (post-sales) round robin unchanged.
- Availability: `salesforceUserRules.setUserRRAvailabilityInTransaction` copies an isAvailable change to the user's other memberships (queue noOfUsers + RRQueueHistory per queue); used by RR member update/create (create inherits the user's current availability when none is given) and by the shift-end Flows (switch off every membership of the user).
- Re-open (`enquiryProcessing.ts`): correction of the comparison row 10 - in Salesforce the re-open update sets New Enquiry + Lead_Assigned__c=false, so SLeadTrigger:181 runs Pre Sales assignLead whoever created the enquiry. CRM now always uses Pre Sales for re-opens (was Sales / Channel Partner by creator profile); if round robin finds nobody and the creator is a Sales user the Sales user becomes owner (nld.OwnerId). Row 9 (Sales-created lead stays with creator, Allocation tags) already matched.
- Inventory: Lead OwnerId assignLead + addRelatedSource rows -> IMPLEMENTED_MATCH; GeneralLeadAssignment rows stay NOT_IMPLEMENTED with note. Lead automation 110 match / 48 mismatch / 27 not implemented.
- Existing data: lastAssignedTimeUser is empty for all members, so the first leads go in member creation order; no backfill.
- Verified: backup `backups/dct_crm_before_rr_e2e_20261202_111720.dump`; rrQueue.test.ts (+6), rrQueues.test.ts (availability sync); `tools/e2e_round_robin.ts` on the local DB 8/8 (rolled back / cleaned up, counters restored); tsc clean; vitest 1035 passed / same 7 pre-existing failures; no new lint errors.

## Lead rules that never run in Salesforce (2026-12-02, session dd-6c)
- Re-checked read-only: Batch_PresalesLeadShuffle (only started by SchedulePresalesLeadShuffleBatch; no CronTrigger, never run per AsyncApexJob, no other references); RoundRobinHandler.assignUnqualifiedLeads (referenced only by RoundRobinHandlerTest); RoundRobinHandler.assignToQueaue (called only by RoundRobinHandlerTest:104 - earlier note that PreSalesRoundRobinInvoker reaches it was wrong: the invoker calls assignLead, and nothing calls the invoker).
- The 11 Lead rows (Lead_Assigned__c, OwnerId, Pre_sales_user__c, Re_assigned_date__c, Reassigned_By__c, Sales_User__c) moved from category 'automation' to 'inactive-code' with this evidence; crmStatus unchanged (NOT_IMPLEMENTED). No CRM code: there is no Salesforce event to copy (PROMPT: active automation only, no invented conditions).
- Lead automation now 110 match / 48 mismatch / 52 dependency missing / 16 not implemented (10 not applicable to the CRM, 4 phone formatting, 2 GeneralLeadAssignment not adopted) / 2 field missing / 1 unresolved.

## Registry tags for every built field (2026-12-02, session dd-6c)
- Coverage check (inventory automation rules with IMPLEMENTED_MATCH / MISMATCH vs FIELD_TAGGING_REGISTRY, combined entries split): 15 Lead fields and the User fields had no tag (earlier count of 39 was wrong: call fields, Enquiry, FollowUp and CallDetail TL/Manager are covered by combined entries).
- Added 11 registry entries (leadEventTagging.ts) with sourceRef: Lead OwnerId, Followup_Scheduled__c, re-open clears (Closed_Lost_Reason__c / Remark_for_Closed_Lost__c / Subject__c / Lead_Transfered__c), and User Availability__c, Files_Allotted_to_CRM__c, LastAssignmentTime1__c (implemented); new status 'mismatch' (logic unchanged, difference stated) for RNR_Date__c / Status_Change_Date__c / Last_Comment__c (wrong-case keys), Assigment_count__c (number vs text), Recovery_User__c + Unqualified_* re-open clears, Unqualified_Date__c / Unqualified_Lost_By__c on move to Recovery, Re_engaged_Count__c (CRM-only). Object union gains 'User'.
- Inventory: User Availability__c (5 Flows), Files_Allotted_to_CRM__c (3), LastAssignmentTime1__c (assignLead) -> IMPLEMENTED_MATCH; GeneralLeadAssignment and SiteVisitAssignment timestamps -> NOT_IMPLEMENTED with notes; Last_Unqualified_lead_Assigned_Time__c and Round_Robin_Member__c.Last_Assigned_Time__c -> inactive-code.
- Result: 105 registry entries (93 implemented, 5 mismatch, 7 unresolved); all 107 built fields are tagged. tsc clean; leadEventTagging tests pass.

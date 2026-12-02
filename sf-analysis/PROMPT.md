# Prompt: Tag field VALUES in my CRM from ALL Salesforce Triggers, Apex Classes and Flows

You are working in my CRM repository (Next.js + Node API monorepo, PostgreSQL, Prisma, tenant **DCT-RE**). My source **Salesforce org** is authenticated in the `sf` CLI (run `sf org list` to get the alias).

**Goal:** Every field in my CRM that Salesforce automation sets a value on must be tagged with the **same value logic** in my CRM: the same event, the same condition and the same value. That covers Apex triggers, trigger handler classes, Apex classes (batch, schedulable, queueable, future, invocable, REST/web services) and Flows/Process Builder/Workflow field updates. Then implement that logic so the CRM sets those values automatically, exactly as Salesforce does.

**Skip** any field whose value rule is already tagged/implemented in the CRM.

No guessing: every value rule must quote its Salesforce source (file + line, or Flow element name).

---

## Context you must know

- CRM objects: Activity, Booking, CallDetail, Company, Enquiry, FollowUp, Lead, PaymentInstallment, Project, Quotation, RRQueue, RRQueueMember, Receipt, SiteVisit, Task, Unit, User.
- Salesforce-imported fields use the `sf_` prefix (`sf_Lead_Status__c` = Salesforce `Lead_Status__c`).
- The CRM already has a **code tag-trigger registry** (Salesforce field → CRM event, condition, update behaviour). It has 60 entries: 51 `implemented`, 9 `unresolved`. Find it in the repo (search `First_Source_Of_Enquiry__c`, `Followup_Count__c`, `Lead_Type__c`, `unresolved`) together with the services that execute it (lead/enquiry workflow, `leadWorkflowExtras`, follow-up and site-visit services).
- **Already implemented, so SKIP** unless the Salesforce code proves the CRM rule is different. If it is different, report it as a MISMATCH and don't silently change it:
  - Lead: Lead_Type__c, Lead_source__c, Sub_Source__c, Country_Code__c, Country__c, Secondary_Phone__c, Secondary_Country_Code__c, Tertiary_Phone__c, Email, Secondary_Email__c, Campaign__c, Sub_Campaign_ID__c, Allocated_Project__c, Followup_Count__c, Next_follow_up_Date__c, Lead_Status__c, Site_Visit_Schedule_Date__c, Next_Site_visit_Date__c, Site_visit_Project__c, Site_Visit_Feedback__c, First_Source_Of_Enquiry__c, Last_Source_Of_Enquiry__c, First_Sub_Source__c, Last_Sub_Source__c, First_Campaign__c, Last_Campagin__c, Last_Re_Engaged_Date__c, Last_Re_Opened_Date__c
  - Enquiry: Lead__c, Source__c, Sub_Source__c, Phone__c, Country_Code__c, Secondary_Phone__c, Tertiary_Phone__c, Secondary_Contry_Code__c, Email__c, Secondary_Email__c, Description__c, Allocated_Project__c, Campaign__c/Campaign_std__c, Sub_Campaign fields, type_of_lead__c/Lead_Type__c, Channel_Partner__c
  - FollowUp: SLead__c, Assigned_To__c/OwnerId, Scheduled_Date__c, Status__c
  - SiteVisit: Lead__c, Project__c, OwnerId, Date__c, Status__c, Feedback__c, Comments__c, Canceled_Reason__c, Reschedule_Date__c, Cancelled_Date__c, missed-visit status
- **Unresolved, so MUST resolve from the Apex/Flow source:** Lead Campaign_std__c, Sub_Campaign__c, Channel_Partner__c, Secondary_Country__c, First_Approach_On__c, Type_of_lead__c; FollowUp Owner_s_TL__c, Owner_s_Manager__c, Is_System_Cancelled__c; SiteVisit FLS_TL__c, FLS_Manager__c, Transfer_By_PreSales__c.
- Re-check the registry in code. Don't rely only on this list.

---

## How to work (important)

- **Work one object at a time**, in this order: Lead → Enquiry → FollowUp → SiteVisit → Booking → Unit → Quotation → Receipt → PaymentInstallment → Task/CallDetail → the rest. Do Phases 2–4 fully for one object, commit, then move to the next. Don't load every Apex class into context at once.
- Before coding, read the existing implemented registry entries and their services, and follow the same patterns, file structure and naming.
- Commit after each object on a separate git branch (`feature/sf-trigger-tagging`), with a clear message listing the rules added.
- Keep a running progress file `./sf-analysis/PROGRESS.md` (objects done, rules added, open items) so the work can resume if the session stops.

## Phase 1: Retrieve ALL automation from Salesforce (read-only)

Retrieve into a separate folder `./sf-analysis/` (never into the CRM source tree):

```
sf project generate --name sf-analysis
cd sf-analysis
sf project retrieve start -o <alias> -m ApexTrigger -m ApexClass -m Flow -m FlowDefinition -m WorkflowRule -m ValidationRule -m CustomObject -m CustomMetadata -m CustomSetting
```

Also:
- `sf data query -o <alias> -t -q "SELECT Id, ApiVersion, Definition.DeveloperName, ProcessType, TriggerType, Status FROM Flow WHERE Status='Active'"` to list only **active** flows and Process Builders, plus their trigger object and type.
- `sf data query -o <alias> -q "SELECT Name, TableEnumOrId, Status, UsageBeforeInsert, UsageAfterInsert, UsageBeforeUpdate, UsageAfterUpdate, UsageBeforeDelete, UsageAfterDelete, UsageAfterUndelete FROM ApexTrigger WHERE Status='Active'"`
- `sf data query -o <alias> -q "SELECT CronJobDetail.Name, CronExpression, State FROM CronTrigger"` to list scheduled Apex jobs.
- Read the Custom Metadata and Custom Setting **records** that the code reads (picklist maps, round-robin configs, status lists such as LOST_STATUSES).
- `sf sobject describe` for every mapped object: field types, picklist values, defaults, formulas.

For Flows, analyse **only the active version**: check `activeVersionNumber` in the retrieved FlowDefinition, or the `Status='Active'` query. Ignore inactive and draft versions.

Ignore managed-package code (namespaced classes like `et4ae5__`) unless it writes to a field my CRM has.

## Phase 2: Build the complete automation inventory

For **every** active trigger, Apex class and Flow, trace the call chain (trigger → handler → helper/service classes → future/queueable/batch) and record every place a field value is **assigned** (`record.Field__c = …`, `put('Field__c', …)`, Flow *Assignment* / *Update Records* / *Create Records* elements, Workflow field updates, Process Builder actions).

Output `./sf-analysis/field_value_rules.json` with one entry per (object, field, rule):

```json
{
  "sfObject": "Lead",
  "sfField": "Lead_Status__c",
  "crmObject": "Lead",
  "crmField": "sf_Lead_Status__c",
  "automationType": "ApexTrigger | ApexClass | Batch | Schedulable | Queueable | Invocable | Flow(Record-Triggered) | Flow(Scheduled) | Flow(Autolaunched) | ProcessBuilder | WorkflowFieldUpdate",
  "automationName": "LeadTriggerHandler.updateStatus",
  "sourceRef": "classes/LeadTriggerHandler.cls:142",
  "event": "before insert | after update | scheduled 12:00 AM | invoked from Flow X | ...",
  "entryCondition": "exact condition from code, e.g. Status changed AND old status in ('Fresh','Follow-up')",
  "valueSet": "exact value/expression, e.g. 'Site Visit Scheduled' | TODAY() | related SiteVisit.Date__c (min where Status='Scheduled') | COUNT(Follow_up__c) | Owner.Manager.Id",
  "valueType": "constant | copy-from-field | related-record | aggregate | formula | user/owner/hierarchy | date/time | counter",
  "overwriteBehaviour": "always | only-if-blank (first-touch) | replace (last-touch) | recalculate | clear-when-none",
  "crossObject": "which other object's records are created/updated",
  "orderNotes": "before/after, runs after Flow Y, recursion guard, bypass flag",
  "crmEquivalentEvent": "lead created | enquiry created | follow-up created/updated/completed/deleted | site visit scheduled/rescheduled/completed/cancelled/missed | booking created | receipt created | scheduled job ...",
  "crmStatus": "IMPLEMENTED_MATCH | IMPLEMENTED_MISMATCH | UNRESOLVED | NOT_IMPLEMENTED | FIELD_MISSING_IN_CRM | DEPENDENCY_MISSING",
  "notes": ""
}
```

Rules for the inventory:
- One field can have **several** rules (different triggers/flows/events). List all of them and note which wins (execution order: before-trigger → validation → after-trigger → assignment/auto-response → workflow → Process Builder/after-save Flow → rollups).
- Capture **picklist values exactly** as Salesforce writes them, and check that they exist in the CRM picklist.
- When a value comes from a related record, an aggregate or the owner hierarchy, say exactly which object, filter and field.
- Mark `DEPENDENCY_MISSING` when the CRM lacks the needed object or data, such as Campaign, Channel Partner, Sub Campaign or the User → Manager/TL hierarchy. Name what is missing.
- Mark `FIELD_MISSING_IN_CRM` if Salesforce writes a field that I haven't created in the CRM.

Also produce `./sf-analysis/field_value_matrix.csv` (one row per rule, same columns) and a short summary per object: total rules, implemented match, mismatch, unresolved, not implemented, missing.

**STOP here and show me the summary, the MISMATCH list, the DEPENDENCY_MISSING list and the FIELD_MISSING_IN_CRM list. Wait for my approval.**

## Phase 3: Tag and implement in the CRM (after my approval)

1. Back up the database with `pg_dump` (timestamped). Work against my **local** database only.
2. **Registry:** for every `NOT_IMPLEMENTED` and resolvable `UNRESOLVED` rule, add or complete an entry in the existing tag registry. Use the same format as the 51 implemented entries: Salesforce field/API name, trigger events, trigger condition, update behaviour, status, plus a new `sourceRef` pointing to the Salesforce file/line or Flow element. Do not modify entries that are already `implemented` and match.
3. **Logic:** implement each rule in the matching CRM service or hook, at the CRM event that corresponds to the Salesforce event:
   - before-insert/update logic → in the create/update service before the DB write,
   - after-insert/update or cross-object logic → after the write, inside the same transaction,
   - scheduled Apex / scheduled Flows → a scheduled job (use the tenant timezone, like the existing missed-site-visit job),
   - keep the first-touch / last-touch / recalculate / clear behaviour exactly as Salesforce does,
   - keep Salesforce execution order where two rules touch the same field.
4. **Field metadata:** where a Salesforce field is a lookup and the target exists in the CRM, set `lookupObject`/`lookupField` on the FieldDefinition, but **only if both are currently empty**. Copy the convention used by the 48 already-tagged fields.
5. **History:** for every value a rule sets, write a trigger-run log entry: tenant, object, record id, field, old → new value, rule/registry id, event, timestamp, actor `system`. Add `lookupObject`/`lookupField` to the FieldDefinition audit whitelist.
6. **UI:** fields whose value is set only by automation should be shown read-only on the CRM record pages and edit forms, as they are on the Salesforce page layouts. Check the layouts with `-m Layout` if needed. Keep fields that users can also edit manually editable.
7. **Tests:** at least one unit test per rule, covering the condition true and false, overwrite behaviour, and clearing. Use the Salesforce Apex test classes as reference cases where they exist.
8. **Backfill (optional, ask me first):** a script with `--dry-run` / `--apply` that recalculates derived values on existing records (counts, next dates, first/last touch) using the new rules.

Do NOT change MISMATCH rules automatically. List them with a side-by-side Salesforce vs CRM comparison and let me decide.

## Phase 4: Verify

1. Run tests, `tsc --noEmit` and lint.
2. Re-run the DCT-RE field tagging audit and show before/after for registry implemented/unresolved counts, tagged field counts per object, and trigger-run log entries.
3. Run the local scenarios end to end (create lead → enquiry → follow-up → site visit schedule/complete/cancel → booking → receipt) and show that each tagged field gets the same value Salesforce would set.
4. Final lists of anything still open: MISMATCH, DEPENDENCY_MISSING, FIELD_MISSING_IN_CRM, and anything you couldn't trace.

## Rules

- Never overwrite an already implemented and matching rule or an existing lookup tag.
- Never deploy or write anything to Salesforce. It is read-only.
- Never deploy to my live server. I'll do that after review.
- Don't invent values or conditions. If the source is unclear, mark it UNRESOLVED and quote the code.
- Pause for my approval after Phase 2.

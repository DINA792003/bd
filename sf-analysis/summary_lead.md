# Lead: Salesforce field-value rules vs CRM

| Scope | Rules | Fields | Match | Mismatch | Unresolved | Not implemented | Dependency missing | Field missing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Background automation (triggers, handlers, flows, batch, approval) | 240 | 90 | 108 | 48 | 1 | 29 | 52 | 2 |
| Inbound REST / web-service APIs | 74 | 16 | 0 | 0 | 0 | 64 | 10 | 0 |
| User actions (LWC / Aura / VF controllers, screen flows) | 229 | 93 | 1 | 0 | 0 | 195 | 18 | 15 |
| **All** | 543 | 153 | 109 | 48 | 1 | 288 | 80 | 17 |

## MISMATCH: CRM behaviour differs from Salesforce (48)

- **Abandoned_Date__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Not reset by Salesforce re-open.
- **Allocated_Project__c**
  - `classes/RelatedSourceHandler.cls:341` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Salesforce copies Allocated_Project__c ONLY on Re-Opened and copies null too (RelatedSourceHandler.cls:341). CRM writes it on every enquiry that has a project and never clears it (leadEventTagging.ts:843).  CRM writes customFields.sf_Allocated_Project__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
- **Assigment_count__c**
  - `classes/RelatedSourceHandler.cls:334` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Salesforce sets the picklist text '0' (RelatedSourceHandler.cls:334); CRM writes the number 0 (leadEventTagging.ts:865). Picklist value '0' is in the Salesforce picklist. CRM field is free text (no picklist values defined), so any value is accepted.
- **Campaign__c**
  - `classes/RelatedSourceHandler.cls:346` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Salesforce copies Campaign__c to the Main Lead ONLY on Re-Opened (RelatedSourceHandler.cls:346). CRM writes it on every processed enquiry with a campaign ID (leadEventTagging.ts:841).  CRM writes customFields.sf_Campaign__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
- **Closed_Lost_By__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Not reset by Salesforce re-open.
- **Closed_Lost_Date__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Not reset by Salesforce re-open.
- **Country__c**
  - `classes/RelatedSourceHandler.cls:32` (before insert (Lead) via SLeadTrigger:13): Salesforce sets Country__c = Country_Code_Mapping__mdt.Label for the derived code (227 records). CRM copies the supplied Lead.country. CRM has only a 15-entry COUNTRY_DIAL_CODES map (packages/shared/src/index.ts:476) - the code->country table is missing.
  - `classes/RelatedSourceHandler.cls:39` (before insert (Lead) via SLeadTrigger:13): Salesforce sets Country__c = Country_Code_Mapping__mdt.Label for the derived code (227 records). CRM copies the supplied Lead.country. CRM has only a 15-entry COUNTRY_DIAL_CODES map (packages/shared/src/index.ts:476) - the code->country table is missing.
  - `classes/RelatedSourceHandler.cls:68` (before insert (Lead) via SLeadTrigger:13): Salesforce sets Country__c = Country_Code_Mapping__mdt.Label for the derived code (227 records). CRM copies the supplied Lead.country. CRM has only a 15-entry COUNTRY_DIAL_CODES map (packages/shared/src/index.ts:476) - the code->country table is missing.
- **Country_Code__c**
  - `classes/RelatedSourceHandler.cls:31` (before insert (Lead) via SLeadTrigger:13): Salesforce DERIVES the code: strips a leading '+', matches '91' or any CountryCode__c in Country_Code_Mapping__mdt (227 records) against the phone prefix, removes it from Phone__c; defaults to '91' when Phone__c is set and Country__c is blank/India. CRM only copies the supplied Lead.countryCode on creation (registry 'Lead.countryCode on original Lead creation').  CRM writes customFields.sf_Country_Code__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
  - `classes/RelatedSourceHandler.cls:38` (before insert (Lead) via SLeadTrigger:13): Salesforce DERIVES the code: strips a leading '+', matches '91' or any CountryCode__c in Country_Code_Mapping__mdt (227 records) against the phone prefix, removes it from Phone__c; defaults to '91' when Phone__c is set and Country__c is blank/India. CRM only copies the supplied Lead.countryCode on creation (registry 'Lead.countryCode on original Lead creation').  CRM writes customFields.sf_Country_Code__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
  - `classes/RelatedSourceHandler.cls:67` (before insert (Lead) via SLeadTrigger:13): Salesforce DERIVES the code: strips a leading '+', matches '91' or any CountryCode__c in Country_Code_Mapping__mdt (227 records) against the phone prefix, removes it from Phone__c; defaults to '91' when Phone__c is set and Country__c is blank/India. CRM only copies the supplied Lead.countryCode on creation (registry 'Lead.countryCode on original Lead creation').  CRM writes customFields.sf_Country_Code__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
- **First_Campaign__c**
  - `classes/RelatedSourceHandler.cls:175` (before insert (Lead) via SLeadTrigger:15): Salesforce stores the matched ACTIVE Campaign record Id (Campaign.Name or Campaign_ID__c = Lead.Campaign__c) - not the campaign text - and only when such a Campaign exists (RelatedSourceHandler.cls:157,175). CRM stores Enquiry.campaign text when blank. Needs the Campaign object.
- **First_Source_Of_Enquiry__c**
  - `classes/RelatedSourceHandler.cls:403` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Bulk-batch duplicate: Salesforce OVERWRITES First_Source_Of_Enquiry__c on the first Lead with that Lead's own Lead_source__c (RelatedSourceHandler.cls:403) - no blank check. CRM is only-if-blank. Values only differ if the field was edited between insert and this after-insert step.  CRM writes customFields.sf_First_Source_Of_Enquiry__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
- **First_Sub_Source__c**
  - `classes/RelatedSourceHandler.cls:404` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Overwrites with mainContact.Sub_Source__c (RelatedSourceHandler.cls:404), no blank check; CRM is only-if-blank and non-empty.
  - `triggers/SLeadTrigger.trigger:81` (before insert (Lead)): Salesforce copies Sub_Source__c even when null (SLeadTrigger:81). CRM only writes when the sub-source is non-empty, so a later enquiry with a sub-source fills the "first" value in CRM but never in Salesforce.
- **Is_Closed_Lost__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Not reset by Salesforce re-open.
- **Is_Unqualified__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Commented out in Salesforce (RelatedSourceHandler.cls:364).
- **IsPushed__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Not reset by Salesforce re-open.
- **Last_Campagin__c**
  - `classes/RelatedSourceHandler.cls:176` (before insert (Lead) via SLeadTrigger:15): New lead: Salesforce stores the matched active Campaign record Id (RelatedSourceHandler.cls:176). CRM stores campaign text.
  - `classes/RelatedSourceHandler.cls:316` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Duplicate enquiry: Salesforce stores the raw incoming Campaign__c text, including null (RelatedSourceHandler.cls:316/407) - so Last_Campagin__c holds a Campaign Id after creation but a campaign code after a duplicate. CRM always stores Enquiry.campaign text and skips empty.
  - `classes/RelatedSourceHandler.cls:407` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Duplicate enquiry: Salesforce stores the raw incoming Campaign__c text, including null (RelatedSourceHandler.cls:316/407) - so Last_Campagin__c holds a Campaign Id after creation but a campaign code after a duplicate. CRM always stores Enquiry.campaign text and skips empty.
- **Last_Comment__c**
  - `classes/RelatedSourceHandler.cls:351` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Rule matches Salesforce, but CRM writes the key 'sf_Last_comment__c' (leadEventTagging.ts:872-882) while the FieldDefinition is 'sf_Last_Comment__c'. customFields keys are case-sensitive, so the re-open reset never clears sf_Last_Comment__c; it adds a stray key instead.
- **Last_Sub_Source__c**
  - `classes/RelatedSourceHandler.cls:315` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Salesforce replaces Last_Sub_Source__c with the incoming value EVEN WHEN NULL (RelatedSourceHandler.cls:315/406), clearing it. CRM keeps the previous value when the new sub-source is empty.
  - `classes/RelatedSourceHandler.cls:406` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Salesforce replaces Last_Sub_Source__c with the incoming value EVEN WHEN NULL (RelatedSourceHandler.cls:315/406), clearing it. CRM keeps the previous value when the new sub-source is empty.
- **Lead_Pull_Requested_By__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Not reset by Salesforce re-open.
- **Lead_source__c**
  - `apps/api/src/services/leadEventTagging.ts (no Salesforce automation writes this value)` (CRM-only rule): Value format: the CRM stores the canonicalised source code (canonicalizeLeadSource: upper case, spaces/hyphens -> '_', e.g. 'WEBSITE', 'FACEBOOK') in sf_Lead_source__c, sf_First_Source_Of_Enquiry__c and sf_Last_Source_Of_Enquiry__c; Salesforce stores the picklist label as received (e.g. 'Website', 'Facebook'). Found during the Phase 4 end-to-end run.
  - `classes/RelatedSourceHandler.cls:343` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Salesforce copies the incoming source to the Main Lead ONLY on the Re-Opened branch (RelatedSourceHandler.cls:303/343). CRM buildLeadEnquiryAttributionUpdates (leadEventTagging.ts:826-827) overwrites Lead_source__c on EVERY processed enquiry, including Re-Engaged ones. Salesforce also copies null/blank; CRM skips blank.
- **Next_follow_up_Date__c**
  - `triggers/FollowUpTrigger.trigger:164` (after insert / update / delete / undelete (Follow_up__c)): Salesforce sets it only when a follow-up is INSERTED with Status__c='Scheduled' AND the Lead status is 'New Enquiry' or 'Recovery - Pre Sales'/'Recovery - Sales' (FollowUpTrigger:105-107,137-141,164,167). For other Lead statuses it is not updated; a date change without a status change does not update it. CRM recalculates the earliest scheduled dueDate on every follow-up change. (Only one Scheduled follow-up per Lead is allowed - FollowUpTrigger:33.)
  - `triggers/FollowUpTrigger.trigger:167` (after insert / update / delete / undelete (Follow_up__c)): Salesforce sets it only when a follow-up is INSERTED with Status__c='Scheduled' AND the Lead status is 'New Enquiry' or 'Recovery - Pre Sales'/'Recovery - Sales' (FollowUpTrigger:105-107,137-141,164,167). For other Lead statuses it is not updated; a date change without a status change does not update it. CRM recalculates the earliest scheduled dueDate on every follow-up change. (Only one Scheduled follow-up per Lead is allowed - FollowUpTrigger:33.)
  - `triggers/FollowUpTrigger.trigger:175` (after insert / update / delete / undelete (Follow_up__c)): Salesforce CLEARS Next_follow_up_Date__c whenever any follow-up's Status__c changes (FollowUpTrigger:119-122,174-175) and does not recalculate. CRM recalculates the earliest remaining scheduled dueDate.
- **Re_engaged_Count__c**
  - `apps/api/src/services/leadEventTagging.ts (no Salesforce automation writes this value)` (CRM-only rule): CRM increments it on each re-engagement (leadEventTagging.ts:853-858). Salesforce has no automation writing it (RelatedSourceHandler.cls:409 only debugs it).
- **Recovery_User__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Salesforce has this line commented out ("// ld.Recovery_User__c = null; comment by ragu", RelatedSourceHandler.cls:361).
- **RNR_Date__c**
  - `classes/RelatedSourceHandler.cls:349` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Rule matches Salesforce, but CRM writes the key 'sf_RNR_date__c' (leadEventTagging.ts:872-882) while the FieldDefinition is 'sf_RNR_Date__c'. customFields keys are case-sensitive, so the re-open reset never clears sf_RNR_Date__c; it adds a stray key instead.
- **Secondary_Country_Code__c**
  - `classes/RelatedSourceHandler.cls:50` (before insert (Lead) via SLeadTrigger:13): Salesforce derives it from a '+'-prefixed Secondary_Phone__c via Country_Code_Mapping__mdt, else defaults '91'. CRM copies Enquiry.secondaryCountryCode as supplied.
  - `classes/RelatedSourceHandler.cls:57` (before insert (Lead) via SLeadTrigger:13): Salesforce derives it from a '+'-prefixed Secondary_Phone__c via Country_Code_Mapping__mdt, else defaults '91'. CRM copies Enquiry.secondaryCountryCode as supplied.
  - `classes/RelatedSourceHandler.cls:71` (before insert (Lead) via SLeadTrigger:13): Salesforce derives it from a '+'-prefixed Secondary_Phone__c via Country_Code_Mapping__mdt, else defaults '91'. CRM copies Enquiry.secondaryCountryCode as supplied.
- **Secondary_Phone__c**
  - `classes/RelatedSourceHandler.cls:48` (before insert (Lead) via SLeadTrigger:13): Salesforce strips '+' and the country code from Secondary_Phone__c before save. CRM stores Enquiry.secondaryPhone as supplied.  CRM writes customFields.sf_Secondary_Phone__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
  - `classes/RelatedSourceHandler.cls:52` (before insert (Lead) via SLeadTrigger:13): Salesforce strips '+' and the country code from Secondary_Phone__c before save. CRM stores Enquiry.secondaryPhone as supplied.  CRM writes customFields.sf_Secondary_Phone__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
  - `classes/RelatedSourceHandler.cls:59` (before insert (Lead) via SLeadTrigger:13): Salesforce strips '+' and the country code from Secondary_Phone__c before save. CRM stores Enquiry.secondaryPhone as supplied.  CRM writes customFields.sf_Secondary_Phone__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
- **Status_Change_Date__c**
  - `classes/RelatedSourceHandler.cls:350` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Rule matches Salesforce, but CRM writes the key 'sf_status_change_date__c' (leadEventTagging.ts:872-882) while the FieldDefinition is 'sf_Status_Change_Date__c'. customFields keys are case-sensitive, so the re-open reset never clears sf_Status_Change_Date__c; it adds a stray key instead.
- **Sub_Campaign_ID__c**
  - `apps/api/src/services/leadEventTagging.ts (no Salesforce automation writes this value)` (CRM-only rule): CRM writes Enquiry.subCampaignId to the Main Lead on every enquiry (leadEventTagging.ts:842). Salesforce automation never updates the Main Lead Sub_Campaign_ID__c (it is only input on the incoming Lead).
- **Sub_Source__c**
  - `classes/RelatedSourceHandler.cls:344` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Salesforce copies Sub_Source__c to the Main Lead ONLY on Re-Opened (RelatedSourceHandler.cls:344). CRM overwrites on every processed enquiry with a non-empty sub-source (leadEventTagging.ts:831-832).  CRM writes customFields.sf_Sub_Source__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
- **Unqualified_Date__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Commented out in Salesforce (RelatedSourceHandler.cls:365).
  - `triggers/SLeadTrigger.trigger:427` (before update (Lead)): Salesforce: before update, Lead_Status__c changes to 'Recovery - Pre Sales' -> now() (SLeadTrigger:424,427). CRM 'Move to Recovery' (routes/leads.ts:2096-2100) sets now() for EVERY move to recovery; Salesforce sets Closed_Lost_Date__c instead when the status is 'Recovery - Sales' (SLeadTrigger:439-443).
- **Unqualified_Lost_By__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Commented out in Salesforce (RelatedSourceHandler.cls:366).
  - `triggers/SLeadTrigger.trigger:426` (before update (Lead)): Salesforce stores the acting user's Id (UserInfo.getUserId(), SLeadTrigger:426). CRM stores the acting user's full NAME (routes/leads.ts:2081,2099), and for every move to recovery, not only 'Recovery - Pre Sales'.
- **Unqualified_Reason__c**
  - `apps/api/src/services/leadEventTagging.ts:860-898 vs force-app/main/default/classes/RelatedSourceHandler.cls:320-372` (CRM: related enquiry re-opens a lost Lead): CRM clears this field on re-open; Salesforce does not. Commented out in Salesforce (RelatedSourceHandler.cls:367).

## DEPENDENCY_MISSING (52)

- **Campaign_std__c**
  - `classes/RelatedSourceHandler.cls:174` (before insert (Lead) via SLeadTrigger:15): Rule resolved: before insert, when Campaign__c != null and Campaign_std__c == null, set to the Id of the ACTIVE Campaign whose Name or Campaign_ID__c equals Campaign__c (RelatedSourceHandler.cls:150,157,174). Missing: Campaign object in CRM.  CRM writes customFields.sf_Campaign_std__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.
- **gupshup_crm__WhatsApp_Global_Opt_In__c**
  - `flows/Gupshup_Global_Opt_In_Enable_True.flow-meta.xml element 'Gupshup_Global_Opt_In' (Gupshup Global Opt In)` (before save insert (Lead)): Missing: Gupshup WhatsApp managed package (gupshup_crm__).
- **IsPushed__c**
  - `triggers/SLeadTrigger.trigger:370` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:380` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:396` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:407` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:550` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **Lead_Assigned__c**
  - `triggers/SLeadTrigger.trigger:367` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:377` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:393` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:404` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:546` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **Lead_Pull_Request_Status__c**
  - `approvalProcesses/Lead.Pull_Request_Lead_By_Sales.approvalProcess-meta.xml -> workflows/Lead.workflow-meta.xml fieldUpdate Level_2_Approval` (approval step 'Lead_Approval_2' approved): Missing: Approval process engine (Pull_Request_Lead_By_Sales: submit / approve / reject). Picklist value 'Level 2 Approved' is in the Salesforce picklist. CRM field is free text (no picklist values defined), so any value is accepted.
  - `approvalProcesses/Lead.Pull_Request_Lead_By_Sales.approvalProcess-meta.xml -> workflows/Lead.workflow-meta.xml fieldUpdate Rejected_Leve_2` (approval step 'Lead_Approval_2' rejected): Missing: Approval process engine (Pull_Request_Lead_By_Sales: submit / approve / reject). Picklist value 'Rejected' is in the Salesforce picklist. CRM field is free text (no picklist values defined), so any value is accepted.
  - `approvalProcesses/Lead.Pull_Request_Lead_By_Sales.approvalProcess-meta.xml -> workflows/Lead.workflow-meta.xml fieldUpdate Submit_Approval` (approval submitted): Missing: Approval process engine (Pull_Request_Lead_By_Sales: submit / approve / reject). Picklist value 'Submitted for approval' is in the Salesforce picklist. CRM field is free text (no picklist values defined), so any value is accepted.
- **Lead_Status__c**
  - `triggers/SLeadTrigger.trigger:553` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine. Registry implements Lead_Status__c for a different event; this Salesforce rule (after update (Lead)) has no CRM equivalent yet. Picklist value 'Site Visit Scheduled' is in the Salesforce picklist. CRM field is free text (no picklist values defined), so any value is accepted.
- **Lead_Transfer_Note__c**
  - `triggers/SLeadTrigger.trigger:549` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **OwnerId**
  - `triggers/SLeadTrigger.trigger:554` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **Pre_sales_user__c**
  - `triggers/SLeadTrigger.trigger:365` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:375` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:544` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **Pushed_By__c**
  - `triggers/SLeadTrigger.trigger:369` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:379` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:395` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:406` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:548` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **Pushed_On__c**
  - `triggers/SLeadTrigger.trigger:368` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:378` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:394` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:405` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:547` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **Re_assigned_date__c**
  - `triggers/SLeadTrigger.trigger:552` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **Reassigned_By__c**
  - `triggers/SLeadTrigger.trigger:551` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **RecordTypeId**
  - `classes/RelatedSourceHandler.cls:371` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:102` (before insert (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:118` (before insert (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:366` (before update (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:376` (before update (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:392` (before update (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:403` (before update (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:430` (before update (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:446` (before update (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:540` (after update (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:64` (before insert (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
  - `triggers/SLeadTrigger.trigger:70` (before insert (Lead)): Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text).
- **Recovery_User__c**
  - `triggers/SLeadTrigger.trigger:391` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:402` (before update (Lead)): Condition depends on the Lead record type (Pre Sales / Recovery) - CRM has no Lead record types.
  - `triggers/SLeadTrigger.trigger:542` (after update (Lead)): Fires when the approval process sets Lead_Pull_Request_Status__c to 'Level 2 Approved' (SLeadTrigger:504-555) - CRM has no approval process engine.
- **Secondary_Country__c**
  - `classes/RelatedSourceHandler.cls:51` (before insert (Lead) via SLeadTrigger:13): Rule resolved: before insert, Secondary_Country__c = Country_Code_Mapping__mdt.Label of the code parsed from a "+"-prefixed Secondary_Phone__c, or the Label for "91" when Secondary_Phone__c is set and no code was found (RelatedSourceHandler.cls:46-74). Missing: the 227-record code->country table in CRM.
  - `classes/RelatedSourceHandler.cls:58` (before insert (Lead) via SLeadTrigger:13): Rule resolved: before insert, Secondary_Country__c = Country_Code_Mapping__mdt.Label of the code parsed from a "+"-prefixed Secondary_Phone__c, or the Label for "91" when Secondary_Phone__c is set and no code was found (RelatedSourceHandler.cls:46-74). Missing: the 227-record code->country table in CRM.
  - `classes/RelatedSourceHandler.cls:72` (before insert (Lead) via SLeadTrigger:13): Rule resolved: before insert, Secondary_Country__c = Country_Code_Mapping__mdt.Label of the code parsed from a "+"-prefixed Secondary_Phone__c, or the Label for "91" when Secondary_Phone__c is set and no code was found (RelatedSourceHandler.cls:46-74). Missing: the 227-record code->country table in CRM.
- **Sub_Campaign__c**
  - `classes/RelatedSourceHandler.cls:181` (before insert (Lead) via SLeadTrigger:15): Rule resolved: before insert, when Sub_Campaign_ID__c != null and Sub_Campaign__c == null, set to the Id of the ACTIVE Sub_Campaign__c whose Name or Sub_Campaign_ID__c equals Sub_Campaign_ID__c (RelatedSourceHandler.cls:153,158,181). Missing: Sub_Campaign__c object in CRM.  CRM writes customFields.sf_Sub_Campaign__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.

UI / API rows with a missing dependency: Missing: Campaign object (5); Missing: Lead record types (Pre Sales / Sales / Recovery / Channel Partner): CRM has no record-type model (sf_RecordTypeId is plain text) (15); Missing: Sub_Campaign__c object (5); Missing: Channel_Partner__c object (3)

## FIELD_MISSING_IN_CRM (17)

- **Budget_Range__c**
  - `classes/CPPortalApex.cls:448` (user action -> CPPortalApex.addLead (invoked by: VF CPPortalVFP.page, VF Cppp.page, VF cppv2.page, VF cppv3.page)): No CRM field sf_Budget_Range__c on Lead (tenant DCT-RE).
  - `classes/NewSiteVisit.cls:67` (user action -> NewSiteVisit.updateLead (invoked by: Aura NewSiteVisit)): No CRM field sf_Budget_Range__c on Lead (tenant DCT-RE).
- **Cent_Range__c**
  - `classes/CPPortalApex.cls:451` (user action -> CPPortalApex.addLead (invoked by: VF CPPortalVFP.page, VF Cppp.page, VF cppv2.page, VF cppv3.page)): No CRM field sf_Cent_Range__c on Lead (tenant DCT-RE).
  - `classes/NewSiteVisit.cls:68` (user action -> NewSiteVisit.updateLead (invoked by: Aura NewSiteVisit)): No CRM field sf_Cent_Range__c on Lead (tenant DCT-RE).
- **Interested_Project__c**
  - `classes/LeadToSFController.cls:58` (user action -> LeadToSFController.captureLead (invoked by: VF LeadToSF.page)): No CRM field sf_Interested_Project__c on Lead (tenant DCT-RE).
  - `classes/ReferralPortalController.cls:67` (user action -> ReferralPortalController.saveReferral (invoked by: LWC referralPortal -> getProjects, LWC referralPortal -> saveReferral)): No CRM field sf_Interested_Project__c on Lead (tenant DCT-RE).
  - `classes/greController.cls:234` (user action -> greController.reopenAbandonedLead (invoked by: class LaunchSiteVisitController, class LaunchSiteVisitControllerv2, LWC greForm -> getLeadByMobileNumber, LWC greForm -> getLeadSourcePicklistValues)): No CRM field sf_Interested_Project__c on Lead (tenant DCT-RE).
  - `classes/greLaunchController.cls:215` (user action -> greLaunchController.reopenAbandonedLead (invoked by: VF GreFormVFPage.page)): No CRM field sf_Interested_Project__c on Lead (tenant DCT-RE).
- **LeadSource**
  - `classes/CPPortalApex.cls:421` (user action -> CPPortalApex.addLead (invoked by: VF CPPortalVFP.page, VF Cppp.page, VF cppv2.page, VF cppv3.page)): No CRM field sf_LeadSource on Lead (tenant DCT-RE).
- **Medium__c**
  - `classes/LeadToSFController.cls:61` (user action -> LeadToSFController.captureLead (invoked by: VF LeadToSF.page)): No CRM field sf_Medium__c on Lead (tenant DCT-RE).
- **MobilePhone**
  - `classes/CPPortalApex.cls:421` (user action -> CPPortalApex.addLead (invoked by: VF CPPortalVFP.page, VF Cppp.page, VF cppv2.page, VF cppv3.page)): No CRM field sf_MobilePhone on Lead (tenant DCT-RE).
- **Phone_with_Country_Code__c**
  - `triggers/SLeadTrigger.trigger:292` (before update (Lead)): No CRM field sf_Phone_with_Country_Code__c on Lead (tenant DCT-RE).  CRM has Lead.normalizedPhone, but that is a different format (not digits-only with country code).
  - `triggers/SLeadTrigger.trigger:43` (before insert (Lead)): No CRM field sf_Phone_with_Country_Code__c on Lead (tenant DCT-RE).  CRM has Lead.normalizedPhone, but that is a different format (not digits-only with country code).
- **Tertiary_Country_Code__c**
  - `classes/callController.cls:30` (user action -> callController.readContacts (invoked by: Aura CallInDetailPage, Aura CallInDetailPageV3)): No CRM field sf_Tertiary_Country_Code__c on Lead (tenant DCT-RE).
  - `classes/callControllerCMPApex.cls:30` (user action -> callControllerCMPApex.readContacts (invoked by: Aura CallCustomerCMP)): No CRM field sf_Tertiary_Country_Code__c on Lead (tenant DCT-RE).
- **Voice_of_customer__c**
  - `classes/greController.cls:169` (user action -> greController.mapCommonFields (invoked by: class LaunchSiteVisitController, class LaunchSiteVisitControllerv2, LWC greForm -> getLeadByMobileNumber, LWC greForm -> getLeadSourcePicklistValues)): No CRM field sf_Voice_of_customer__c on Lead (tenant DCT-RE).
  - `classes/greLaunchController.cls:158` (user action -> greLaunchController.mapCommonFields (invoked by: VF GreFormVFPage.page)): No CRM field sf_Voice_of_customer__c on Lead (tenant DCT-RE).

## UNRESOLVED in the CRM registry (rule now traced to source) (1)

- **Channel_Partner__c**
  - `classes/RelatedSourceHandler.cls:345` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead.Delete_Lead__c && Main_Lead__c != null)): Rule resolved from source: on Re-Opened only, Main Lead.Channel_Partner__c = incoming Lead.Channel_Partner__c, including null (RelatedSourceHandler.cls:345). Registry entry is still unresolved, but leadEventTagging.ts:844 already writes Enquiry.channelPartner on EVERY enquiry when present - that differs from Salesforce. Lookup to Channel_Partner__c: CRM has no Channel Partner object.  CRM writes customFields.sf_Channel_Partner__c but tenant DCT-RE has no Lead FieldDefinition for it (removed in the Enquiry migration - see enquiryFieldMap.ts LEAD_FIELDS_APPROVED_FOR_DELETION), so it is not visible on Lead pages.


# Related_Source__c: Salesforce field-value rules vs CRM

| Scope | Rules | Fields | Match | Mismatch | Unresolved | Not implemented | Dependency missing | Field missing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Background automation (triggers, handlers, flows, batch, approval) | 56 | 21 | 29 | 20 | 0 | 2 | 5 | 0 |
| Inbound REST / web-service APIs | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| User actions (LWC / Aura / VF controllers, screen flows) | 6 | 3 | 0 | 0 | 0 | 6 | 0 | 0 |
| **All** | 62 | 22 | 29 | 20 | 0 | 8 | 5 | 0 |

## MISMATCH: CRM behaviour differs from Salesforce (20)

- **Channel_Partner__c**
  - `classes/RelatedSourceHandler.cls:300` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Salesforce copies the incoming Channel_Partner__c only on DUPLICATE enquiries (RelatedSourceHandler.cls:300, 398); the original enquiry of a new Lead never gets it (afterinsertLogic2:222-240 has no Channel_Partner__c line). CRM writes Enquiry.channelPartner on every enquiry, including the original (enquiryProcessing.ts:494, 1020). Salesforce field is a lookup to Channel_Partner__c (CRM has no such object; stores the raw string).
  - `classes/RelatedSourceHandler.cls:398` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Salesforce copies the incoming Channel_Partner__c only on DUPLICATE enquiries (RelatedSourceHandler.cls:300, 398); the original enquiry of a new Lead never gets it (afterinsertLogic2:222-240 has no Channel_Partner__c line). CRM writes Enquiry.channelPartner on every enquiry, including the original (enquiryProcessing.ts:494, 1020). Salesforce field is a lookup to Channel_Partner__c (CRM has no such object; stores the raw string).
- **Country_Code__c**
  - `classes/RelatedSourceHandler.cls:227` (after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)): Salesforce copies the code DERIVED by checkMobileNumber (Country_Code_Mapping__mdt, default '91'); CRM stores the supplied code. Same root cause as the Lead Country_Code__c mismatch.
  - `classes/RelatedSourceHandler.cls:287` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Salesforce copies the code DERIVED by checkMobileNumber (Country_Code_Mapping__mdt, default '91'); CRM stores the supplied code. Same root cause as the Lead Country_Code__c mismatch.
  - `classes/RelatedSourceHandler.cls:386` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Salesforce copies the code DERIVED by checkMobileNumber (Country_Code_Mapping__mdt, default '91'); CRM stores the supplied code. Same root cause as the Lead Country_Code__c mismatch.
- **Phone__c**
  - `classes/RelatedSourceHandler.cls:226` (after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)): Salesforce copies the phone AFTER RelatedSourceHandler.checkMobileNumber stripped '+' and the country code (national number); CRM stores the number as supplied / normalised. Same root cause as the Lead Country_Code__c mismatch.
  - `classes/RelatedSourceHandler.cls:286` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Salesforce copies the phone AFTER RelatedSourceHandler.checkMobileNumber stripped '+' and the country code (national number); CRM stores the number as supplied / normalised. Same root cause as the Lead Country_Code__c mismatch.
  - `classes/RelatedSourceHandler.cls:385` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Salesforce copies the phone AFTER RelatedSourceHandler.checkMobileNumber stripped '+' and the country code (national number); CRM stores the number as supplied / normalised. Same root cause as the Lead Country_Code__c mismatch.
- **Secondary_Contry_Code__c**
  - `classes/RelatedSourceHandler.cls:230` (after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)): Salesforce copies the code DERIVED by checkMobileNumber (Country_Code_Mapping__mdt, default '91'); CRM stores the supplied code. Same root cause as the Lead Country_Code__c mismatch.
  - `classes/RelatedSourceHandler.cls:290` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Salesforce copies the code DERIVED by checkMobileNumber (Country_Code_Mapping__mdt, default '91'); CRM stores the supplied code. Same root cause as the Lead Country_Code__c mismatch.
  - `classes/RelatedSourceHandler.cls:389` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Salesforce copies the code DERIVED by checkMobileNumber (Country_Code_Mapping__mdt, default '91'); CRM stores the supplied code. Same root cause as the Lead Country_Code__c mismatch.
- **Secondary_Phone__c**
  - `classes/RelatedSourceHandler.cls:228` (after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)): Salesforce copies the phone AFTER RelatedSourceHandler.checkMobileNumber stripped '+' and the country code (national number); CRM stores the number as supplied / normalised. Same root cause as the Lead Country_Code__c mismatch.
  - `classes/RelatedSourceHandler.cls:288` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Salesforce copies the phone AFTER RelatedSourceHandler.checkMobileNumber stripped '+' and the country code (national number); CRM stores the number as supplied / normalised. Same root cause as the Lead Country_Code__c mismatch.
  - `classes/RelatedSourceHandler.cls:387` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Salesforce copies the phone AFTER RelatedSourceHandler.checkMobileNumber stripped '+' and the country code (national number); CRM stores the number as supplied / normalised. Same root cause as the Lead Country_Code__c mismatch.
- **Source__c**
  - `classes/RelatedSourceHandler.cls:224` (after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)): Value format: Salesforce stores the incoming Lead_source__c picklist label (after the 'fb'/'ig' alias, e.g. 'Website'); CRM stores the canonicalised code (canonicalizeLeadSource, e.g. 'WEBSITE') - same root cause as the Lead source mismatch.
  - `classes/RelatedSourceHandler.cls:284` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Value format: Salesforce stores the incoming Lead_source__c picklist label (after the 'fb'/'ig' alias, e.g. 'Website'); CRM stores the canonicalised code (canonicalizeLeadSource, e.g. 'WEBSITE') - same root cause as the Lead source mismatch.
  - `classes/RelatedSourceHandler.cls:383` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Value format: Salesforce stores the incoming Lead_source__c picklist label (after the 'fb'/'ig' alias, e.g. 'Website'); CRM stores the canonicalised code (canonicalizeLeadSource, e.g. 'WEBSITE') - same root cause as the Lead source mismatch.
- **Sub_Campaign_Name__c**
  - `classes/RelatedSourceHandler.cls:237` (after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)): Salesforce writes the incoming Sub_Campaign_ID__c (the ID) into Sub_Campaign_Name__c (RelatedSourceHandler.cls:237/297/395). CRM maps Sub_Campaign_Name__c to Enquiry.subCampaign and fills it with the sub-campaign display name; the ID goes to Enquiry.subCampaignId.
  - `classes/RelatedSourceHandler.cls:297` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Salesforce writes the incoming Sub_Campaign_ID__c (the ID) into Sub_Campaign_Name__c (RelatedSourceHandler.cls:237/297/395). CRM maps Sub_Campaign_Name__c to Enquiry.subCampaign and fills it with the sub-campaign display name; the ID goes to Enquiry.subCampaignId.
  - `classes/RelatedSourceHandler.cls:395` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Salesforce writes the incoming Sub_Campaign_ID__c (the ID) into Sub_Campaign_Name__c (RelatedSourceHandler.cls:237/297/395). CRM maps Sub_Campaign_Name__c to Enquiry.subCampaign and fills it with the sub-campaign display name; the ID goes to Enquiry.subCampaignId.

## DEPENDENCY_MISSING (5)

- **Campaign_std__c**
  - `classes/RelatedSourceHandler.cls:236` (after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)): Lookup to Campaign (the Id resolved by RelatedSourceHandler.campaignMethod). CRM has no Campaign object; it keeps the campaign text/ID in Enquiry.campaign / campaignId.
  - `classes/RelatedSourceHandler.cls:296` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Lookup to Campaign (the Id resolved by RelatedSourceHandler.campaignMethod). CRM has no Campaign object; it keeps the campaign text/ID in Enquiry.campaign / campaignId.
- **Sub_Campaign__c**
  - `classes/RelatedSourceHandler.cls:238` (after insert (Lead) via SLeadTrigger:470 -> RelatedSourceHandler.afterinsertLogic2:220-240 (incoming Lead is NOT a duplicate)): Lookup to Sub_Campaign__c. CRM has no Sub Campaign object.
  - `classes/RelatedSourceHandler.cls:298` (after insert (Lead) via SLeadTrigger:470 -> afterinsertLogic2:208 (incoming Lead matched an existing Lead by phone; Delete_Lead__c && Main_Lead__c)): Lookup to Sub_Campaign__c. CRM has no Sub Campaign object.
  - `classes/RelatedSourceHandler.cls:396` (after insert (Lead) via afterinsertLogic2:212-218 (two Leads in the SAME insert batch share a phone)): Lookup to Sub_Campaign__c. CRM has no Sub Campaign object.

## FIELD_MISSING_IN_CRM (0)


## UNRESOLVED in the CRM registry (rule now traced to source) (0)



const configurableObjects = new Set(['booking', 'calldetail', 'paymentinstallment', 'receipt', 'task', 'quotation']);
const protectedFields = new Set([
  'id', 'tenantid', 'createdat', 'updatedat', 'createdbyid', 'lastmodifiedbyid',
  'sf_createdbyid', 'sf_lastmodifiedbyid', 'bookingnumber', 'quotationnumber', 'receiptnumber', 'callid',
]);
export function canConfigureNativeField(
  objectName: string,
  field: { name: string; isSystemField: boolean; isStandardField: boolean; isNativeField?: boolean },
): boolean {
  return configurableObjects.has(objectName.toLowerCase())
    && (field.isStandardField || field.isNativeField === true)
    && !field.isSystemField
    && !protectedFields.has(field.name.toLowerCase());
}

export function canConfigureNativePicklist(
  _objectName: string,
  field: { name: string; fieldType: string; isSystemField: boolean; isStandardField: boolean; isNativeField?: boolean },
): boolean {
  return (field.isStandardField || field.isNativeField === true)
    && !field.isSystemField
    && !protectedFields.has(field.name.toLowerCase())
    && (field.fieldType === 'picklist' || field.fieldType === 'multiPicklist')
}

import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PageLayoutSections } from "./dynamic-detail";
import { AssignedLayoutDetail } from "./assigned-layout-detail";

const api = vi.hoisted(() => ({ getObject: vi.fn() }));
vi.mock("@/lib/api", () => ({ objectManagerApi: { getObject: api.getObject } }));

describe("PageLayoutSections", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders v2 sections, configured order, columns, visibility, and read-only behavior", () => {
    render(
      <PageLayoutSections
        fields={[
          { id: "a", name: "number", label: "Unit Number", fieldType: "text", visible: true },
          { id: "b", name: "status", label: "Status", fieldType: "text", visible: true, editable: true },
          { id: "c", name: "private", label: "Private", fieldType: "text", visible: false },
        ]}
        layout={{
          name: "Unit Sales",
          sections: {
            version: 2,
            apiName: "unit-sales",
            description: "",
            isActive: true,
            sections: [
              {
                id: "detail",
                title: "Sales Details",
                columns: 1,
                order: 0,
                showOnEdit: true,
                showOnDetail: true,
                collapsed: false,
                tabOrder: "top-down",
                items: [
                  { id: "number", type: "field", fieldApiName: "number", column: 1, row: 0, readOnly: true, required: false },
                  { id: "status", type: "field", fieldApiName: "status", column: 1, row: 1, readOnly: false, required: false },
                  { id: "private", type: "field", fieldApiName: "private", column: 1, row: 2, readOnly: false, required: false },
                ],
              },
              {
                id: "edit-only",
                title: "Edit only",
                columns: 2,
                order: 1,
                showOnEdit: true,
                showOnDetail: false,
                collapsed: false,
                tabOrder: "left-right",
                items: [],
              },
            ],
            buttons: { standard: [], custom: [] },
            quickActions: [],
            relatedLists: [],
          },
        }}
        record={{ data: { number: "U-0001", status: "AVAILABLE", private: "secret" } }}
        canUpdate
        onEdit={() => undefined}
      />,
    );

    expect(screen.getByText("Sales Details")).toBeInTheDocument();
    expect(screen.queryByText("Edit only")).not.toBeInTheDocument();
    expect(screen.getAllByRole("button").map((button) => button.getAttribute("aria-label"))).toEqual(["Edit Status"]);
    expect(screen.queryByText("secret")).not.toBeInTheDocument();
    expect(screen.getByText("Unit Number").compareDocumentPosition(screen.getByText("Status")))
      .toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  });

  it("edits visible custom fields from the configured edit layout", () => {
    const onFieldChange = vi.fn();

    render(
      <PageLayoutSections
        fields={[
          { id: "booking-advance", name: "Booking_Advance__c", label: "Booking Advance", fieldType: "currency", visible: true, editable: true, isCustomField: true },
          { id: "unit-number", name: "Unit_Number__c", label: "Unit Number", fieldType: "text", visible: true, editable: true, isCustomField: false },
        ]}
        layout={{
          name: "Unit",
          sections: [{
            name: "Pricing",
            fields: ["Booking_Advance__c", "Unit_Number__c"],
            showOnEdit: true,
            showOnDetail: true,
          }],
        }}
        record={{ Booking_Advance__c: 10000, Unit_Number__c: "U-0001" }}
        editing
        customFieldsOnly
        onFieldChange={onFieldChange}
      />,
    );

    fireEvent.change(screen.getByLabelText("Booking Advance"), { target: { value: "25000" } });

    expect(onFieldChange).toHaveBeenCalledWith("Booking_Advance__c", 25000);
    expect(screen.queryByLabelText("Unit Number")).not.toBeInTheDocument();
  });

  it.each([
    "Lead", "Enquiry", "SiteVisit", "Project", "Unit", "Booking", "FollowUp", "CallDetail", "Activity", "Task",
    "RRQueue", "RRQueueMember", "Company", "User", "CustomProperty",
  ])("renders only the supplied %s layout fields without leaking fields from another object", (objectName) => {
    render(
      <PageLayoutSections
        fields={[{ id: objectName, name: "name", label: `${objectName} field`, fieldType: "text", visible: true }]}
        layout={{ name: `${objectName} Layout`, sections: [{ name: "Selected", fields: ["name"] }] }}
        record={{ name: objectName }}
      />,
    );

    expect(screen.getByText(`${objectName} field`)).toBeInTheDocument();
    if (objectName !== "Lead") {
      expect(screen.queryByText("Lead field")).not.toBeInTheDocument();
    }
  });

  it("uses the server-resolved layout instead of the first layout returned for an object", async () => {
    api.getObject.mockResolvedValue({
      data: {
        data: {
          fields: [
            { id: "unit-number", name: "Unit_Number__c", label: "Unit Number", fieldType: "text", visible: true },
            { id: "wrong", name: "wrong", label: "Wrong layout field", fieldType: "text", visible: true },
          ],
          layouts: [
            { id: "alphabetical", name: "Admin Layout", sections: [{ name: "Wrong", fields: ["wrong"] }] },
            { id: "assigned", name: "Sales Layout", sections: [{ name: "Assigned", fields: ["Unit_Number__c"] }] },
          ],
          assignedLayout: {
            id: "assigned",
            name: "Sales Layout",
            sections: [{ name: "Assigned", fields: ["Unit_Number__c"] }],
          },
        },
      },
    });

    render(<AssignedLayoutDetail objectName="Unit" data={{ Unit_Number__c: "U-0007", wrong: "hidden" }} />);

    expect(await screen.findByText("Assigned")).toBeInTheDocument();
    expect(screen.getByText("Unit Number")).toBeInTheDocument();
    expect(screen.queryByText("Wrong layout field")).not.toBeInTheDocument();
  });
});

import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterAll, afterEach, beforeAll, expect, it, vi } from "vitest";
import ObjectSettingsPage from "./page";

const mocks = vi.hoisted(() => ({
  objectName: "CallDetail",
  getObject: vi.fn(),
  listFields: vi.fn(),
  getObjectPermissions: vi.fn(),
  updateField: vi.fn(),
  deleteField: vi.fn(),
  toggleField: vi.fn(),
  profiles: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useParams: () => ({ objectName: mocks.objectName }),
  useRouter: () => ({ push: vi.fn() }),
}));
vi.mock("@/components/admin/layout-manager", () => ({ default: () => null }));
vi.mock("@/lib/api", () => ({
  objectManagerApi: {
    getObject: mocks.getObject,
    listFields: mocks.listFields,
    getObjectPermissions: mocks.getObjectPermissions,
    updateField: mocks.updateField,
    deleteField: mocks.deleteField,
    toggleField: mocks.toggleField,
  },
  profileApi: { list: mocks.profiles },
}));

beforeAll(() => {
  vi.stubGlobal("ResizeObserver", class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
});
afterEach(() => {
  vi.resetAllMocks();
});
afterAll(() => {
  vi.unstubAllGlobals();
});

it.each(["CallDetail", "PaymentInstallment", "Receipt", "Task", "Quotation"])(
  "edits safe field metadata for %s without exposing system changes",
  async (objectName) => {
    mocks.objectName = objectName;
    mocks.getObject.mockResolvedValue({ data: { data: { name: objectName, label: objectName, objectType: "standard" } } });
    mocks.listFields.mockResolvedValue({ data: { data: [
      { id: "field-a", name: "amount", label: "Amount", fieldType: "currency", required: false, visible: true, editable: true, searchable: false, sortable: true, filterable: true, isActive: true, isStandardField: false, isCustomField: true, isNativeField: true, isSystemField: false },
      { id: "field-b", name: "createdAt", label: "Created At", fieldType: "dateTime", isActive: true, isStandardField: true, isSystemField: false },
    ] } });
    mocks.getObjectPermissions.mockResolvedValue({ data: { data: [] } });
    mocks.profiles.mockResolvedValue({ data: { data: [] } });
    mocks.updateField.mockResolvedValue({ data: { success: true } });
    render(<ObjectSettingsPage />);

    fireEvent.click(await screen.findByRole("button", { name: "Edit Amount" }));
    expect(screen.getByText("Custom")).toBeInTheDocument();
    expect(screen.getByText("Standard")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit Created At" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove Created At" })).not.toBeInTheDocument();
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText(/field type, storage and system-managed behavior remain protected/i)).toBeInTheDocument();
    expect(within(dialog).getByText("Field Behavior")).toBeInTheDocument();
    expect(within(dialog).getByRole("switch", { name: "Required" })).not.toBeDisabled();
    expect(within(dialog).getByRole("switch", { name: "Unique" })).toBeDisabled();
    fireEvent.click(within(dialog).getByRole("switch", { name: "Searchable" }));
    fireEvent.click(within(dialog).getByRole("switch", { name: "Required" }));
    fireEvent.click(within(dialog).getByRole("switch", { name: "Visible" }));
    fireEvent.click(within(dialog).getByRole("switch", { name: "Editable" }));
    fireEvent.change(within(dialog).getByDisplayValue("Amount"), { target: { value: "Payment Amount" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save Changes" }));
    await waitFor(() => expect(mocks.updateField).toHaveBeenCalledWith(objectName, "field-a", {
      label: "Payment Amount", description: null, helpText: null, required: true, defaultValue: null,
      searchable: true, sortable: true, filterable: true, visible: false, editable: false,
    }));
  },
);

it.each(["CallDetail", "PaymentInstallment", "Receipt", "Quotation"])(
  "removes native %s fields from forms without deleting stored data",
  async (objectName) => {
    mocks.objectName = objectName;
    mocks.getObject.mockResolvedValue({ data: { data: { name: objectName, label: objectName, objectType: "standard" } } });
    mocks.listFields.mockResolvedValue({ data: { data: [{
      id: "field-a", name: "optionalNote", label: "Optional Note", fieldType: "text", visible: true,
      isActive: true, isStandardField: false, isCustomField: true, isNativeField: true, isSystemField: false,
    }] } });
    mocks.getObjectPermissions.mockResolvedValue({ data: { data: [] } });
    mocks.profiles.mockResolvedValue({ data: { data: [] } });
    mocks.updateField.mockResolvedValue({ data: { success: true } });
    render(<ObjectSettingsPage />);

    fireEvent.click(await screen.findByRole("button", { name: "Remove Optional Note" }));
    const dialog = screen.getByRole("alertdialog");
    expect(within(dialog).getByText(/existing data and the underlying field will be preserved/i)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Remove" }));

    await waitFor(() => expect(mocks.updateField).toHaveBeenCalledWith(objectName, "field-a", { visible: false }));
    expect(mocks.deleteField).not.toHaveBeenCalled();
  },
);

it("allows a hidden native field to be shown again", async () => {
  mocks.objectName = "Receipt";
  mocks.getObject.mockResolvedValue({ data: { data: { name: "Receipt", label: "Receipt", objectType: "standard" } } });
  mocks.listFields.mockResolvedValue({ data: { data: [{
    id: "field-a", name: "optionalNote", label: "Optional Note", fieldType: "text", visible: false,
    isActive: true, isStandardField: false, isCustomField: true, isNativeField: true, isSystemField: false,
  }] } });
  mocks.getObjectPermissions.mockResolvedValue({ data: { data: [] } });
  mocks.profiles.mockResolvedValue({ data: { data: [] } });
  mocks.updateField.mockResolvedValue({ data: { success: true } });
  render(<ObjectSettingsPage />);

  fireEvent.click(await screen.findByRole("button", { name: "Show Optional Note" }));

  await waitFor(() => expect(mocks.updateField).toHaveBeenCalledWith("Receipt", "field-a", { visible: true }));
});

it.each(["CallDetail", "PaymentInstallment", "Receipt", "Quotation", "Lead", "Unit"])(
  "allows administrators to add and remove native picklist options on %s",
  async (objectName) => {
    const isNativeField = ["CallDetail", "PaymentInstallment", "Receipt", "Quotation", "Task"].includes(objectName);
    mocks.objectName = objectName;
    mocks.getObject.mockResolvedValue({ data: { data: { name: objectName, label: objectName, objectType: "standard" } } });
    mocks.listFields.mockResolvedValue({ data: { data: [{
      id: "field-picklist", name: "choice", label: "Choice", fieldType: "picklist",
      isActive: true, isStandardField: !isNativeField, isCustomField: isNativeField, isNativeField, isSystemField: false,
      picklistValues: [
        { label: "First", value: "FIRST", isActive: true, isDefault: true },
        { label: "Second", value: "SECOND", isActive: true, isDefault: false },
      ],
    }] } });
    mocks.getObjectPermissions.mockResolvedValue({ data: { data: [] } });
    mocks.profiles.mockResolvedValue({ data: { data: [] } });
    mocks.updateField.mockResolvedValue({ data: { success: true } });
    render(<ObjectSettingsPage />);

    fireEvent.click(await screen.findByRole("button", { name: "Edit Choice" }));
    const dialog = screen.getByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Remove Second" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Add Value" }));
    const labels = within(dialog).getAllByPlaceholderText("Label");
    const values = within(dialog).getAllByPlaceholderText("Value");
    fireEvent.change(labels[1], { target: { value: "Third" } });
    fireEvent.change(values[1], { target: { value: "THIRD" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Save Changes" }));

    await waitFor(() => expect(mocks.updateField).toHaveBeenCalledWith(objectName, "field-picklist", expect.objectContaining({
      picklistValues: [
        expect.objectContaining({ label: "First", value: "FIRST", isActive: true, isDefault: true }),
        expect.objectContaining({ label: "Third", value: "THIRD", isActive: true }),
      ],
    })));
  },
);

it("clears the default when the selected picklist option is removed", async () => {
  mocks.objectName = "CallDetail";
  mocks.getObject.mockResolvedValue({ data: { data: { name: "CallDetail", label: "Call Detail", objectType: "standard" } } });
  mocks.listFields.mockResolvedValue({ data: { data: [{
    id: "field-call-type", name: "callType", label: "Call Type", fieldType: "picklist", defaultValue: "FIRST",
    isActive: true, isStandardField: false, isCustomField: true, isNativeField: true, isSystemField: false,
    picklistValues: [
      { label: "First", value: "FIRST", isActive: true, isDefault: true },
      { label: "Second", value: "SECOND", isActive: true, isDefault: false },
    ],
  }] } });
  mocks.getObjectPermissions.mockResolvedValue({ data: { data: [] } });
  mocks.profiles.mockResolvedValue({ data: { data: [] } });
  mocks.updateField.mockResolvedValue({ data: { success: true } });
  render(<ObjectSettingsPage />);

  fireEvent.click(await screen.findByRole("button", { name: "Edit Call Type" }));
  const dialog = screen.getByRole("dialog");
  fireEvent.click(within(dialog).getByRole("button", { name: "Remove First" }));
  fireEvent.click(within(dialog).getByRole("button", { name: "Save Changes" }));

  await waitFor(() => expect(mocks.updateField).toHaveBeenCalledWith("CallDetail", "field-call-type", expect.objectContaining({
    defaultValue: null,
    picklistValues: [expect.objectContaining({ label: "Second", value: "SECOND", isActive: true, isDefault: false })],
  })));
});

it("allows editing the default value and cancelling without saving", async () => {
  mocks.objectName = "Booking";
  mocks.getObject.mockResolvedValue({ data: { data: { name: "Booking", label: "Booking", objectType: "standard" } } });
  mocks.listFields.mockResolvedValue({ data: { data: [{
    id: "field-date", name: "bookingDate", label: "Booking Date", fieldType: "date",
    isActive: true, isStandardField: false, isCustomField: true, isNativeField: false, isSystemField: false,
  }] } });
  mocks.getObjectPermissions.mockResolvedValue({ data: { data: [] } });
  mocks.profiles.mockResolvedValue({ data: { data: [] } });
  render(<ObjectSettingsPage />);

  fireEvent.click(await screen.findByRole("button", { name: "Edit Booking Date" }));
  const dialog = screen.getByRole("dialog");
  fireEvent.change(within(dialog).getByLabelText("Default Value"), { target: { value: "2026-11-29" } });
  expect(within(dialog).getByLabelText("Default Value")).toHaveValue("2026-11-29");
  fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
  expect(mocks.updateField).not.toHaveBeenCalled();
});

import ResourcePage from "../components/ResourcePage";
import { suppliersApi } from "../api/services";

const fields = [
  { name: "company_name", label: "Company name", required: true, maxLength: 150 },
  { name: "contact_person", label: "Contact person", optional: true, maxLength: 150 },
  { name: "email", label: "Email", type: "email", optional: true, maxLength: 255 },
  { name: "phone", label: "Phone", optional: true, maxLength: 30 },
  { name: "address", label: "Address", type: "textarea", optional: true },
  {
    name: "is_active",
    label: "Status",
    type: "select",
    booleanOptions: true,
    defaultValue: "true",
    options: [
      { value: "true", label: "Active" },
      { value: "false", label: "Inactive" },
    ],
  },
];

const columns = [
  { name: "company_name", label: "Supplier" },
  { name: "contact_person", label: "Contact" },
  { name: "email", label: "Email" },
  { name: "is_active", label: "Status" },
];

export default function SuppliersPage() {
  return (
    <ResourcePage
      title="Suppliers"
      description="Maintain supplier contacts for purchase orders."
      resourceName="Supplier"
      api={suppliersApi}
      fields={fields}
      columns={columns}
      createLabel="Add supplier"
      searchPlaceholder="Search company, contact, email, or phone"
      filters={[
        {
          name: "is_active",
          label: "Status",
          type: "boolean",
          options: [
            { value: "true", label: "Active" },
            { value: "false", label: "Inactive" },
          ],
        },
      ]}
    />
  );
}

import ResourcePage from "../components/ResourcePage";
import { customersApi } from "../api/services";

const fields = [
  { name: "full_name", label: "Full name", required: true, maxLength: 150 },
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
  { name: "full_name", label: "Customer" },
  { name: "email", label: "Email" },
  { name: "phone", label: "Phone" },
  { name: "is_active", label: "Status" },
];

export default function CustomersPage() {
  return (
    <ResourcePage
      title="Customers"
      description="Manage customer contacts and account status."
      resourceName="Customer"
      api={customersApi}
      fields={fields}
      columns={columns}
      createLabel="Add customer"
      searchPlaceholder="Search name, email, or phone"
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

import ResourcePage from "../components/ResourcePage";
import { productsApi } from "../api/services";

const fields = [
  { name: "name", label: "Product name", required: true, maxLength: 150 },
  { name: "sku", label: "SKU", required: true, maxLength: 50 },
  { name: "description", label: "Description", type: "textarea", optional: true },
  {
    name: "price",
    label: "Price",
    type: "number",
    required: true,
    min: 0,
    step: "0.01",
  },
  {
    name: "is_active",
    label: "Availability",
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
  { name: "name", label: "Product" },
  { name: "sku", label: "SKU" },
  { name: "price", label: "Price" },
  { name: "is_active", label: "Status" },
];

export default function ProductsPage() {
  return (
    <ResourcePage
      title="Products"
      description="Maintain the product catalog used by inventory and orders."
      resourceName="Product"
      api={productsApi}
      fields={fields}
      columns={columns}
      createLabel="Add product"
      searchPlaceholder="Search name, SKU, or description"
      filters={[
        {
          name: "is_active",
          label: "Availability",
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

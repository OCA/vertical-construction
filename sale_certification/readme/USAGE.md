1. **Create a Sales Order** as usual with your products or services.
2. Enable the **Certifiable?** checkbox on the Sales Order.
3. Confirm the Sales Order.
4. Once confirmed:
   - A **Certified Percentage** will be displayed at the Sales Order level.
   - A **Quantity Certified** field will appear at the line level.
5. Based on the invoice policy of your products, the same logic will apply to the certification process. A new **Certification** button will appear in the header.
6. Certifiable orders are not invoiced with the standard **Create Invoice**
   button of the Sales Order, neither as a regular invoice nor as a down
   payment (percentage or fixed amount). The error "Certifiable orders are
   invoiced from their certifications" lists the orders. When a regular
   invoice is requested for a selection of orders, the certifiable ones are
   skipped and the others are invoiced.
7. Creating a new Certification offers three options:
   - **Regular** – Automatically includes all available lines based on the invoice policy.
   - **Percentage** – Applies a percentage to the amounts from the regular option (not the total sale).
   - **Chapter** – Allows selection of specific sections (sale order lines within sections) to include in the certification.

   The **Create certifications** action of the Sales Orders list only accepts
   orders with **Certifiable?** enabled. If the selection includes others, an
   error lists them by name and no certification is created.

   ![Create certifications wizard](../static/description/usage_create_certifications.png)
8. After creating a certification, you can freely adjust quantities or remove lines. These changes will be reflected in the Sales Order, following the same logic as invoices.
9. When you confirm the certification, the confirmation date will be set.
10. Click **Create Invoice**. If you select **Apply Retention Monies**, you will have two retention options:
    - **Percentage** of the certified base amount.
    - **Fixed Value** over the certified base amount.

    ![Create Invoices wizard with retention](../static/description/usage_create_invoices_retention.png)

    This will:
    - Create a negative line in the invoice subtracting the retention amount.
    - Generate a separate invoice to hold the retention amount (if no draft retention invoice already exists), accessible from the Sales Order view.
11. You can set a payment method or reminders on the retention invoice to charge the client later or cancel the invoice if necessary.
12. When you cancel or delete an invoice created from a certification with
    retention, or reverse it with a credit note, its line is removed from the
    retention invoice, and the retention invoice is cancelled if it is left
    without lines.
    - If the retention invoice is posted, the cancellation, deletion or credit
      note is refused until you reset the retention invoice to draft.
    - The retention line of an invoice created from a certification cannot be
      removed on its own. To invoice a certification without retention, cancel
      the invoice and create it again without **Apply Retention Monies**.
    - **Reverse and Create Invoice** is refused on invoices with retention. Use
      **Reverse** and invoice the certification again.
13. A credit note of an invoice created from a certification keeps the link
    with the certification lines, so its quantities are subtracted from the
    **Invoiced Quantity**. After a full credit note the certification is back
    to **To Invoice** and you can click **Create Invoice** again.

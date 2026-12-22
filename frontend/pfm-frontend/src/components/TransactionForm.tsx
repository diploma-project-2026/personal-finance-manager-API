import { useState } from "react";

import type {
  Category,
  Transaction,
  Kind,
  ReceiptLineItem,
} from "../models";

import { today, money } from "../models";

import { Field, Form, Card } from "./ui";

export function TransactionForm({
                                  categories,
                                  initial,
                                  onSave,
                                  busy,
                                  receiptMode = false,
                                  allowLineItems = true,
                                  sourceCurrency,
                                }: {
  categories: Category[];

  initial?: Omit<Partial<Transaction>, "items"> & {
    items?: ReceiptLineItem[];
  };

  sourceCurrency?: string | null;

  onSave: (value: Omit<Transaction, "id">) => void;

  busy?: boolean;

  receiptMode?: boolean;

  allowLineItems?: boolean;
}) {
  const [kind, setKind] =
      useState<Kind>(
          initial?.type || "expense",
      );

  const [merchant, setMerchant] =
      useState(initial?.merchant || "");

  const [amount, setAmount] =
      useState(
          initial?.amount?.toString() || "",
      );

  const [date, setDate] =
      useState(
          initial?.date ||
          (receiptMode ? "" : today()),
      );

  const [category, setCategory] =
      useState(
          initial?.categoryId || "",
      );

  const [notes, setNotes] =
      useState(
          initial?.notes || "",
      );

  const [items, setItems] =
      useState<ReceiptLineItem[]>(
          initial?.items || [],
      );

  const [error, setError] = useState("");

  return (
      <div className="two-col">

        <Card title="Enter transaction details">

          <Form
              busy={busy}
              label="Save transaction"

              onSubmit={(e) => {
                e.preventDefault();

                // Validate transaction details
                // and user-confirmed line items.

                if (
                    !merchant.trim() ||

                    !date ||

                    !Number.isFinite(Number(amount)) ||

                    Number(amount) <= 0 ||

                    !categories.some(
                        (c) =>
                            c.id === category &&
                            c.type === kind &&
                            (
                                c.active !== false ||
                                c.id === initial?.categoryId
                            ),
                    ) ||

                    (
                        allowLineItems &&
                        items.some(
                            (i) =>
                                !i.name.trim() ||

                                i.quantity == null ||

                                !Number.isFinite(i.quantity) ||

                                i.quantity <= 0 ||

                                i.price == null ||

                                !Number.isFinite(i.price) ||

                                i.price < 0,
                        )
                    )
                ) {
                  setError(
                      "Please enter valid transaction details and line items.",
                  );

                  return;
                }

                setError("");

                onSave({
                  merchant: merchant.trim(),

                  amount: Number(amount),

                  date,

                  categoryId: category,

                  type: kind,

                  notes,

                  items: allowLineItems
                      ? items.map((item) => ({
                        name: item.name.trim(),

                        quantity: Number(item.quantity),

                        price: Number(item.price),
                      }))
                      : [],
                });
              }}
          >

            {/* Transaction type */}

            <Field label="Type">
              <select
                  disabled={receiptMode}

                  value={kind}

                  onChange={(e) => {
                    setKind(e.target.value as Kind);

                    setCategory("");
                  }}
              >
                <option value="expense">
                  Expense
                </option>

                <option value="income">
                  Income
                </option>
              </select>
            </Field>

            {/* Merchant */}

            <Field label="Merchant / description">
              <input
                  required

                  value={merchant}

                  onChange={(e) =>
                      setMerchant(e.target.value)
                  }
              />
            </Field>

            {/* Date and transaction amount */}

            <div className="form-grid">

              <Field label="Date">
                <input
                    required

                    type="date"

                    value={date}

                    onChange={(e) =>
                        setDate(e.target.value)
                    }
                />
              </Field>

              <Field label="Amount (EUR)">
                <input
                    required

                    type="number"

                    min="0.01"

                    step="0.01"

                    value={amount}

                    onChange={(e) =>
                        setAmount(e.target.value)
                    }
                />
              </Field>

            </div>

            {/* Category selection */}

            <Field label="Category">
              <select
                  required

                  value={category}

                  onChange={(e) =>
                      setCategory(e.target.value)
                  }
              >
                <option value="">
                  Select category
                </option>

                {categories
                    .filter(
                        (c) =>
                            c.type === kind &&
                            (
                                c.active !== false ||
                                c.id === initial?.categoryId
                            ),
                    )
                    .map((c) => (
                        <option
                            key={c.id}
                            value={c.id}
                        >
                          {c.name}
                        </option>
                    ))}
              </select>
            </Field>

            {/* Notes for manual transactions */}

            {!receiptMode && (
                <Field label="Notes (optional)">
              <textarea
                  value={notes}

                  onChange={(e) =>
                      setNotes(e.target.value)
                  }
              />
                </Field>
            )}

            {/* Line items */}

            {allowLineItems && (
                <>
                  <h3>
                    Line items (optional)
                  </h3>

                  {receiptMode &&
                      items.some(
                          (item) =>
                              item.quantity == null ||
                              item.price == null,
                      ) && (
                          <p className="notice">
                            Complete unknown quantities
                            and EUR prices, or remove
                            incomplete items before saving.
                          </p>
                      )}

                  {items.map((item, i) => (
                      <div
                          className="item-row"
                          key={i}
                      >

                        {/* Item name */}

                        <input
                            aria-label={`Item ${i + 1} name`}

                            required

                            value={item.name}

                            onChange={(e) =>
                                setItems(
                                    items.map((x, j) =>
                                        j === i
                                            ? {
                                              ...x,
                                              name: e.target.value,
                                            }
                                            : x,
                                    ),
                                )
                            }
                        />

                        {/* Item quantity */}

                        <input
                            aria-label={`Item ${i + 1} quantity`}

                            type="number"

                            required

                            min="0.01"

                            step="0.01"

                            placeholder="Quantity"

                            value={item.quantity ?? ""}

                            onChange={(e) =>
                                setItems(
                                    items.map((x, j) =>
                                        j === i
                                            ? {
                                              ...x,
                                              quantity:
                                                  e.target.value === ""
                                                      ? null
                                                      : Number(
                                                          e.target.value,
                                                      ),
                                            }
                                            : x,
                                    ),
                                )
                            }
                        />

                        {/* Item price */}

                        <input
                            aria-label={`Item ${i + 1} price`}

                            type="number"

                            required

                            min="0"

                            step="0.01"

                            placeholder="Price (EUR)"

                            value={item.price ?? ""}

                            onChange={(e) =>
                                setItems(
                                    items.map((x, j) =>
                                        j === i
                                            ? {
                                              ...x,

                                              price:
                                                  e.target.value === ""
                                                      ? null
                                                      : Number(
                                                          e.target.value,
                                                      ),
                                            }
                                            : x,
                                    ),
                                )
                            }
                        />

                        {/* Remove item */}

                        <button
                            type="button"

                            aria-label={`Remove item ${i + 1}`}

                            onClick={() =>
                                setItems(
                                    items.filter(
                                        (_, j) => j !== i,
                                    ),
                                )
                            }
                        >
                          ×
                        </button>

                      </div>
                  ))}

                  {/* Add new item */}

                  <button
                      type="button"

                      onClick={() =>
                          setItems([
                            ...items,
                            {
                              name: "",
                              quantity: 1,
                              price: null,
                            },
                          ])
                      }
                  >
                    + Add item
                  </button>

                </>
            )}

            {error && (
                <p
                    role="alert"
                    className="error"
                >
                  {error}
                </p>
            )}

          </Form>

        </Card>

        {/* Transaction preview */}

        <Card title="Transaction preview">

          <div className="preview">

            <p>
              {merchant || "Merchant name"}
            </p>

            <strong>
              {
                amount.trim() &&
                Number.isFinite(Number(amount))
                    ? money(Number(amount))
                    : "Amount not entered"
              }
            </strong>

            <p>
              {date || "Date not entered"}

              {" · "}

              {
                  categories.find(
                      (c) => c.id === category,
                  )?.name || "Category"
              }
            </p>

            {items.map((x, i) => (
                <p key={i}>

                  {x.name || "Item"}

                  {" · "}

                  {x.quantity ?? "Quantity unknown"}

                  {" × "}

                  {
                    x.price == null
                        ? "Price unknown"
                        : money(x.price)
                  }

                  {
                      (
                          x.quantity == null ||
                          x.price == null
                      ) &&
                      x.totalAmount != null && (
                          <>
                            {" · Detected line total: "}

                            {x.totalAmount.toFixed(2)}

                            {" "}

                            {
                                sourceCurrency ||
                                "(currency unknown)"
                            }
                          </>
                      )
                  }

                </p>
            ))}

          </div>

        </Card>

      </div>
  );
}
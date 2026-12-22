import type {
  Budget,
  Category,
  Data,
  Goal,
  Kind,
  Receipt,
  Transaction,
} from "../models";

export const mockMode =
    (
        import.meta as ImportMeta & {
          env: { MODE: string };
        }
    ).env.MODE === "mock";

export class ApiError extends Error {
  constructor(
      public status: number,
      message: string,
  ) {
    super(message);
  }
}

const messages: Record<number, string> = {
  400: "Invalid request.",
  401: "Please sign in again.",
  403: "You do not have permission.",
  404: "The requested record was not found.",
  409: "This record already exists.",
  500: "Server error. Please try again.",
};

interface BackendUser {
  id: number;
  email: string;
  currencyCode: string;
}

interface BackendTransaction {
  id: number;
  amount: number;
  currencyCode: string;
  transactionDate: string;
  description: string | null;
  type: "INCOME" | "EXPENSE";
  categoryId: number | null;
  notes: string | null;
}

interface BackendCategory {
  id: number;
  name: string;
  type: "INCOME" | "EXPENSE";
  active: boolean;
}

function categoryIdForApi(id: string): number | null {
  return id === "uncategorized" ||
  id === "uncategorized-income" ||
  !id
      ? null
      : Number(id);
}

function mapCategory(c: BackendCategory): Category {
  return {
    id: String(c.id),
    name: c.name,
    type: c.type === "INCOME" ? "income" : "expense",
    active: c.active,
  };
}

interface CsrfToken {
  headerName: string;
  token: string;
}

async function http<T>(
    path: string,
    method = "GET",
    body?: unknown,
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };

  if (
      !mockMode &&
      !["GET", "HEAD", "OPTIONS"].includes(method)
  ) {
    const csrf = await http<CsrfToken>("auth/csrf");
    headers[csrf.headerName] = csrf.token;
  }

  const response = await fetch(`/api/${path}`, {
    method,
    credentials: "same-origin",
    headers,
    body: body === undefined
        ? undefined
        : JSON.stringify(body),
  });

  const content = await response.text();

  let data;

  try {
    data = content ? JSON.parse(content) : undefined;
  } catch {
    data = undefined;
  }

  if (
      response.status === 401 &&
      !path.startsWith("auth/")
  ) {
    window.dispatchEvent(
        new Event("pfm:session-expired"),
    );
  }

  if (!response.ok) {
    throw new ApiError(
        response.status,
        (
            typeof data?.message === "string"
                ? data.message
                : messages[response.status]
        ) || "Request failed",
    );
  }

  return data as T;
}

function mapUser(user: BackendUser) {
  return {
    id: user.id,
    name: user.email,
    email: user.email,
    currencyCode: user.currencyCode,
  };
}

function mapTransaction(
    t: BackendTransaction,
): Transaction {
  const kind: Kind =
      t.type === "INCOME" ? "income" : "expense";

  return {
    id: String(t.id),
    merchant: t.description ?? "",
    amount: Number(t.amount),
    date: t.transactionDate,

    categoryId:
        t.categoryId == null
            ? kind === "income"
                ? "uncategorized-income"
                : "uncategorized"
            : String(t.categoryId),

    type: kind,
    notes: t.notes ?? "",
  };
}

async function loadData(): Promise<Data> {
  const user = await http<BackendUser>("auth/me");

  const [
    transactions,
    receipts,
    categories,
    budgets,
    goals,
  ] = await Promise.all([
    http<BackendTransaction[]>(
        `users/${user.id}/transactions`,
    ),

    http<Receipt[]>(
        `users/${user.id}/receipts`,
    ),

    http<BackendCategory[]>(
        `users/${user.id}/categories`,
    ),

    http<Budget[]>(
        `users/${user.id}/budgets`,
    ),

    http<Goal[]>(
        `users/${user.id}/goals`,
    ),
  ]);

  if (
      user.currencyCode !== "EUR" ||
      transactions.some((t) => t.currencyCode !== "EUR")
  ) {
    throw new ApiError(
        400,
        "The current MVP supports EUR only.",
    );
  }

  return {
    currency: "EUR",

    categories: [
      {
        id: "uncategorized",
        name: "Uncategorized",
        type: "expense",
      },
      {
        id: "uncategorized-income",
        name: "Uncategorized income",
        type: "income",
      },
      ...categories.map(mapCategory),
    ],

    transactions: transactions.map(mapTransaction),
    budgets,
    goals,
    receipts: receipts.map(normalizeReceipt),
  };
}

// Preserve unknown OCR values instead of
// automatically replacing them with zero.

function normalizeReceipt(receipt: Receipt): Receipt {
  return {
    ...receipt,

    merchant: receipt.merchant ?? "",

    date: receipt.date ?? "",

    amount: receipt.amount ?? null,

    items: (receipt.items ?? []).map((item) => ({
      ...item,

      quantity: item.quantity ?? null,

      price: item.price ?? null,

      totalAmount: item.totalAmount ?? null,
    })),
  };
}

interface ReceiptUploadInit {
  receiptId: number;
  uploadUrl: string;
  apiKey: string;
  timestamp: number;
  publicId: string;
  signature: string;
}

export async function uploadReceipt(
    file: File,
): Promise<Receipt> {
  const user = await http<BackendUser>("auth/me");

  const path = `users/${user.id}/receipts`;

  const init = await http<ReceiptUploadInit>(
      `${path}/upload-init`,
      "POST",
  );

  const form = new FormData();

  form.append("file", file);
  form.append("api_key", init.apiKey);
  form.append("timestamp", String(init.timestamp));
  form.append("public_id", init.publicId);
  form.append("signature", init.signature);
  form.append("overwrite", "false");

  const response = await fetch(init.uploadUrl, {
    method: "POST",
    credentials: "omit",
    body: form,
  });

  const result = await response.json().catch(
      () => undefined,
  );

  if (
      !response.ok ||
      result?.public_id !== init.publicId
  ) {
    throw new ApiError(
        response.status,
        "Cloudinary image upload failed.",
    );
  }

  return normalizeReceipt(
      await http<Receipt>(
          `${path}/${init.receiptId}/upload-complete`,
          "POST",
          {
            publicId: init.publicId,
          },
      ),
  );
}

export async function request<T>(
    path: string,
    method = "GET",
    body?: unknown,
): Promise<T> {
  try {
    if (mockMode) {
      return await http<T>(
          path,
          method,
          body,
      );
    }

    // Authentication

    if (
        [
          "auth/login",
          "auth/register",
          "auth/me",
        ].includes(path)
    ) {
      const user = await http<BackendUser>(
          path,
          method,
          body,
      );

      return mapUser(user) as T;
    }

    if (path === "auth/logout") {
      return await http<T>(path, method);
    }

    // Receipt retrieval

    if (
        /^receipts(?:\/\d+)?$/.test(path) &&
        method === "GET"
    ) {
      const user = await http<BackendUser>(
          "auth/me",
      );

      if (path === "receipts") {
        return (
            await http<Receipt[]>(
                `users/${user.id}/receipts`,
            )
        ).map(normalizeReceipt) as T;
      }

      return normalizeReceipt(
          await http<Receipt>(
              `users/${user.id}/${path}`,
          ),
      ) as T;
    }

    // Receipt confirmation

    if (
        /^receipts\/\d+\/confirm$/.test(path) &&
        method === "POST"
    ) {
      const user = await http<BackendUser>(
          "auth/me",
      );

      const transaction =
          body as Omit<Transaction, "id">;

      await http(
          `users/${user.id}/${path}`,
          method,
          {
            merchant: transaction.merchant,
            date: transaction.date,
            amount: transaction.amount,
            items: transaction.items ?? [],
            categoryId: categoryIdForApi(
                transaction.categoryId,
            ),
          },
      );

      return (await loadData()) as T;
    }

    // Categories

    if (
        /^categories(?:\/\d+)?$/.test(path) &&
        ["POST", "DELETE"].includes(method)
    ) {
      const user = await http<BackendUser>(
          "auth/me",
      );

      if (method === "POST") {
        const category =
            body as Pick<Category, "name" | "type">;

        await http(
            `users/${user.id}/categories`,
            "POST",
            {
              name: category.name,
              type: category.type.toUpperCase(),
            },
        );
      } else {
        await http(
            `users/${user.id}/${path}`,
            "DELETE",
        );
      }

      return (await loadData()) as T;
    }

    // Budgets and goals

    if (
        /^(budgets|goals)(?:\/\d+)?$/.test(path) &&
        ["POST", "PATCH", "DELETE"].includes(method)
    ) {
      const user = await http<BackendUser>(
          "auth/me",
      );

      const backendPath =
          `users/${user.id}/${path}`;

      if (method === "DELETE") {
        await http(
            backendPath,
            "DELETE",
        );
      } else if (path.startsWith("budgets")) {
        const budget =
            body as Omit<Budget, "id">;

        await http(
            backendPath,
            method === "PATCH" ? "PUT" : "POST",
            {
              categoryId: categoryIdForApi(
                  budget.categoryId,
              ),
              month: budget.month,
              limit: budget.limit,
            },
        );
      } else {
        const goal =
            body as Omit<Goal, "id">;

        await http(
            backendPath,
            method === "PATCH" ? "PUT" : "POST",
            {
              name: goal.name,
              target: goal.target,
              contribution: goal.saved,
            },
        );
      }

      return (await loadData()) as T;
    }

    // Load application data

    if (path === "data") {
      return (await loadData()) as T;
    }

    // Transactions

    if (
        /^transactions(?:\/\d+)?$/.test(path) &&
        ["POST", "PATCH", "DELETE"].includes(method)
    ) {
      const user = await http<BackendUser>(
          "auth/me",
      );

      const backendPath =
          `users/${user.id}/${path}`;

      if (method === "DELETE") {
        await http(
            backendPath,
            "DELETE",
        );
      } else {
        const transaction =
            body as Omit<Transaction, "id">;

        if (transaction.items?.length) {
          throw new ApiError(
              400,
              "Line items can be saved through receipt confirmation only.",
          );
        }

        await http(
            backendPath,
            method === "PATCH" ? "PUT" : "POST",
            {
              amount: transaction.amount,
              currencyCode: "EUR",
              transactionDate: transaction.date,
              description: transaction.merchant,
              type: transaction.type.toUpperCase(),
              categoryId: categoryIdForApi(
                  transaction.categoryId,
              ),
              notes: transaction.notes,
            },
        );
      }

      return (await loadData()) as T;
    }

    throw new ApiError(
        501,
        "This feature is not available in the current MVP.",
    );

  } catch (e) {
    console.error(
        "API request failed",
        path,
        e,
    );

    if (e instanceof ApiError) {
      throw e;
    }

    throw new ApiError(
        0,
        "Network error. Check your connection and retry.",
    );
  }
}
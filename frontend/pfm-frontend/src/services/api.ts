import type { Data, Transaction } from "../models";

export const mockMode =
    (import.meta as ImportMeta & {
      env: { MODE: string };
    }).env.MODE === "mock";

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

  if (!mockMode && !["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = await http<CsrfToken>("auth/csrf");
    headers[csrf.headerName] = csrf.token;
  }

  const response = await fetch(`/api/${path}`, {
    method,
    credentials: "same-origin",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  const content = await response.text();

  let data;

  try {
    data = content ? JSON.parse(content) : undefined;
  } catch {
    data = undefined;
  }

  if (response.status === 401 && !path.startsWith("auth/")) {
    window.dispatchEvent(new Event("pfm:session-expired"));
  }

  if (!response.ok) {
    throw new ApiError(
        response.status,
        messages[response.status] || "Request failed",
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

function mapTransaction(t: BackendTransaction): Transaction {
  return {
    id: String(t.id),
    merchant: t.description ?? "",
    amount: Number(t.amount),
    date: t.transactionDate,
    categoryId: "uncategorized",
    type: "expense",
    notes: "",
  };
}

async function loadData(): Promise<Data> {
  const user = await http<BackendUser>("auth/me");

  const transactions = await http<BackendTransaction[]>(
      `users/${user.id}/transactions`,
  );

  if (
      user.currencyCode !== "EUR" ||
      transactions.some((t) => t.currencyCode !== "EUR")
  ) {
    throw new ApiError(400, "The current MVP supports EUR only.");
  }

  return {
    currency: "EUR",
    categories: [
      {
        id: "uncategorized",
        name: "Uncategorized",
        type: "expense",
      },
    ],
    transactions: transactions.map(mapTransaction),
    budgets: [],
    goals: [],
    receipts: [],
  };
}

export async function request<T>(
    path: string,
    method = "GET",
    body?: unknown,
): Promise<T> {
  try {
    if (mockMode) {
      return await http<T>(path, method, body);
    }

    if (
        ["auth/login", "auth/register", "auth/me"].includes(path)
    ) {
      const user = await http<BackendUser>(path, method, body);
      return mapUser(user) as T;
    }

    if (path === "auth/logout") {
      return await http<T>(path, method);
    }

    if (path === "data") {
      return (await loadData()) as T;
    }

    if (
        /^transactions(?:\/\d+)?$/.test(path) &&
        ["POST", "PATCH", "DELETE"].includes(method)
    ) {
      const user = await http<BackendUser>("auth/me");
      const backendPath = `users/${user.id}/${path}`;

      if (method === "DELETE") {
        await http(backendPath, "DELETE");
      } else {
        const transaction = body as Omit<Transaction, "id">;

        if (
            transaction.type !== "expense" ||
            transaction.notes ||
            transaction.items?.length
        ) {
          throw new ApiError(
              400,
              "The current MVP supports manual expenses without notes or line items.",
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
    console.error("API request failed", path, e);

    if (e instanceof ApiError) throw e;

    throw new ApiError(
        0,
        "Network error. Check your connection and retry.",
    );
  }
}
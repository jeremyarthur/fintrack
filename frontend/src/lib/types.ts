export interface Category {
  id: number;
  name: string;
}

export interface Transaction {
  id: number;
  date: string;
  kind: "income" | "expense";
  amount: number;
  description: string;
  category_id: number | null;
  created_at: string;
}

export interface CategoryTotal {
  category: string;
  kind: "income" | "expense";
  total: number;
  count: number;
}

export interface Summary {
  year: number;
  month: number;
  income: number;
  expense: number;
  balance: number;
  by_category: CategoryTotal[];
}

export interface ImportResult {
  created: number;
  errors: string[];
  year?: number | null;
  month?: number | null;
}

export interface UserMe {
  id: number;
  username: string;
  is_premium: boolean;
  subscription_status: string;
}

export interface BillingStatus {
  is_premium: boolean;
  subscription_status: string;
  premium_until: string | null;
  plan: "free" | "premium";
}

export interface CheckoutOut {
  checkout_url: string;
}
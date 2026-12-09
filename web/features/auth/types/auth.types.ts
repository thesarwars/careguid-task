export interface LoginState {
  error?: string;
  fieldErrors?: Partial<Record<"username" | "password", string>>;
  username?: string;
}

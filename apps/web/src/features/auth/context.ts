import { createContext, useContext } from "react";
import type { UserSummary } from "../../services/api";

export const AuthContext = createContext<{ user: UserSummary | null }>({
  user: null,
});

export function useAuth() {
  return useContext(AuthContext);
}

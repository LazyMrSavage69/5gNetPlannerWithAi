import { useMutation } from "@tanstack/react-query";

import { getCurrentUser, login, register } from "../api/auth";
import { useAuthStore } from "../store/authStore";

export function useAuth() {
  const setTokens = useAuthStore((state) => state.setTokens);
  const setUser = useAuthStore((state) => state.setUser);
  const logout = useAuthStore((state) => state.logout);

  const loginMutation = useMutation({
    mutationFn: login,
    onSuccess: async (tokens) => {
      setTokens(tokens.access_token, tokens.refresh_token);
      const user = await getCurrentUser();
      setUser(user);
    },
  });

  const registerMutation = useMutation({
    mutationFn: register,
  });

  return { loginMutation, registerMutation, logout };
}

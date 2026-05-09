import { create } from "zustand";
import { persist } from "zustand/middleware";

import { User } from "../types";

type AuthState = {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  setUser: (user: User | null) => void;
  setTokens: (accessToken: string, refreshToken: string) => void;
  logout: () => void;
};

type PersistedAuthStore = {
  state?: {
    user?: User | null;
    accessToken?: string | null;
    refreshToken?: string | null;
  };
};

const AUTH_STORAGE_KEY = "netplanner-auth";

function readPersistedAuthState(): PersistedAuthStore["state"] | null {
  try {
    const raw = localStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as PersistedAuthStore;
    return parsed.state ?? null;
  } catch {
    return null;
  }
}

export function getStoredTokens() {
  const state = readPersistedAuthState();
  return {
    accessToken: state?.accessToken ?? null,
    refreshToken: state?.refreshToken ?? null,
  };
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      setUser: (user) => set({ user }),
      setTokens: (accessToken, refreshToken) =>
        set({ accessToken, refreshToken }),
      logout: () => set({ user: null, accessToken: null, refreshToken: null }),
    }),
    { name: AUTH_STORAGE_KEY }
  )
);

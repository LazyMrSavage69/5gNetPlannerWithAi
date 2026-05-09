import { apiClient } from "./client";
import { TokenPair, User } from "../types";

type Credentials = {
  email: string;
  password: string;
};

export async function register(data: Credentials): Promise<User> {
  const response = await apiClient.post<User>("/api/v1/auth/register", data);
  return response.data;
}

export async function login(data: Credentials): Promise<TokenPair> {
  const response = await apiClient.post<TokenPair>("/api/v1/auth/login", data);
  return response.data;
}

export async function refreshToken(refresh_token: string): Promise<TokenPair> {
  const response = await apiClient.post<TokenPair>("/api/v1/auth/refresh", {
    refresh_token,
  });
  return response.data;
}

export async function getCurrentUser(): Promise<User> {
  const response = await apiClient.get<User>("/api/v1/users/me");
  return response.data;
}

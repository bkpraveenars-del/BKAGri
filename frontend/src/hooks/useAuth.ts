"use client";
import { useAuthStore } from "@/store/authStore";

export function useAuth() {
  const { user, isAuthenticated, setUser, clearUser } = useAuthStore();
  return { user, isAuthenticated, setUser, clearUser };
}

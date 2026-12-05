import { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { login, register, getMe, setAuthToken } from "../api";
import type { CustomerProfile } from "../types";

interface AuthContextType {
  user: CustomerProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CustomerProfile | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const stored = localStorage.getItem("token");
    if (stored) {
      setAuthToken(stored);
      getMe()
        .then(setUser)
        .catch(() => {
          localStorage.removeItem("token");
          setAuthToken(null);
        })
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, []);

  const doLogin = async (email: string, password: string) => {
    const res = await login({ email, password });
    setAuthToken(res.access_token);
    localStorage.setItem("token", res.access_token);
    const me = await getMe();
    setUser(me);
  };

  const doRegister = async (email: string, password: string) => {
    await register({ email, password });
    await doLogin(email, password);
  };

  const doLogout = () => {
    localStorage.removeItem("token");
    setAuthToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login: doLogin,
        register: doRegister,
        logout: doLogout,
        isAuthenticated: !!user,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
};

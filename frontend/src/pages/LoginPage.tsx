import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { ShadButton } from "../components/UI/shad-button";
import { ShadInput } from "../components/UI/shad-input";
import { Card, CardContent, CardHeader, CardTitle } from "../components/UI/card";
import { useAuth } from "../hooks/useAuth";

export function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { loginMutation } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await loginMutation.mutateAsync({ email, password });
      navigate("/dashboard");
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Login failed. Check credentials.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-950 flex items-center justify-center p-4">
      {/* Background grid */}
      <div
        className="absolute inset-0 pointer-events-none"
        style={{
          backgroundImage:
            "linear-gradient(rgba(59,130,246,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(59,130,246,0.03) 1px, transparent 1px)",
          backgroundSize: "50px 50px",
        }}
      />

      <div className="w-full max-w-md relative z-10">
        {/* Logo/Title */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl mb-4"
            style={{ background: "rgba(37,99,235,0.2)", border: "1px solid rgba(59,130,246,0.3)" }}>
            <span className="text-3xl">📡</span>
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">5G Net Planner</h1>
          <p className="text-gray-400 text-sm mt-1">Sign in to your workspace</p>
        </div>

        <Card className="bg-gray-900/80 backdrop-blur border-gray-700/60 shadow-2xl">
          <CardHeader className="pb-4">
            <CardTitle className="text-white text-lg font-semibold">Welcome back</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-gray-300 text-sm font-medium">Email</label>
                <ShadInput
                  type="email"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  autoComplete="email"
                  className="bg-gray-800 border-gray-600 text-white placeholder-gray-500 focus:border-blue-500 h-10"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-gray-300 text-sm font-medium">Password</label>
                <ShadInput
                  type="password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete="current-password"
                  className="bg-gray-800 border-gray-600 text-white placeholder-gray-500 focus:border-blue-500 h-10"
                />
              </div>

              {error && (
                <div className="rounded-md px-3 py-2 text-sm"
                  style={{ background: "rgba(127,29,29,0.4)", border: "1px solid rgba(239,68,68,0.5)", color: "#fca5a5" }}>
                  {error}
                </div>
              )}

              <ShadButton
                type="submit"
                disabled={loading}
                className="w-full bg-blue-600 hover:bg-blue-500 text-white font-medium h-10 transition-colors"
              >
                {loading ? (
                  <span className="flex items-center gap-2">
                    <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                    </svg>
                    Signing in...
                  </span>
                ) : "Sign In"}
              </ShadButton>

              <p className="text-center text-sm text-gray-400">
                Don't have an account?{" "}
                <Link to="/register" className="text-blue-400 hover:text-blue-300 font-medium transition-colors">
                  Create account
                </Link>
              </p>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

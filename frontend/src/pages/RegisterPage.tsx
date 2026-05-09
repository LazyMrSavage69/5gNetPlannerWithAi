import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { ShadButton } from "../components/UI/shad-button";
import { ShadInput } from "../components/UI/shad-input";
import { Card, CardContent, CardHeader, CardTitle } from "../components/UI/card";
import { useAuth } from "../hooks/useAuth";

export function RegisterPage() {
  const [form, setForm] = useState({ email: "", password: "", confirmPassword: "", fullName: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { registerMutation } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match");
      return;
    }
    setLoading(true);
    setError("");
    try {
      await registerMutation.mutateAsync({ email: form.email, password: form.password });
      navigate("/login");
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  const update = (field: string) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((prev) => ({ ...prev, [field]: e.target.value }));

  return (
    <div className="min-h-screen bg-gray-950 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 pointer-events-none"
        style={{
          backgroundImage:
            "linear-gradient(rgba(59,130,246,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(59,130,246,0.03) 1px, transparent 1px)",
          backgroundSize: "50px 50px",
        }}
      />

      <div className="w-full max-w-md relative z-10">
        <div className="text-center mb-8">
          <div
            className="inline-flex items-center justify-center w-16 h-16 rounded-2xl mb-4"
            style={{ background: "rgba(37,99,235,0.2)", border: "1px solid rgba(59,130,246,0.3)" }}
          >
            <span className="text-3xl">📡</span>
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">5G Net Planner</h1>
          <p className="text-gray-400 text-sm mt-1">Create your planning workspace</p>
        </div>

        <Card className="bg-gray-900/80 backdrop-blur border-gray-700/60 shadow-2xl">
          <CardHeader className="pb-4">
            <CardTitle className="text-white text-lg font-semibold">Create account</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-gray-300 text-sm font-medium">Full Name</label>
                <ShadInput
                  type="text"
                  placeholder="John Doe"
                  value={form.fullName}
                  onChange={update("fullName")}
                  className="bg-gray-800 border-gray-600 text-white placeholder-gray-500 focus:border-blue-500 h-10"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-gray-300 text-sm font-medium">Email</label>
                <ShadInput
                  type="email"
                  placeholder="you@example.com"
                  value={form.email}
                  onChange={update("email")}
                  required
                  className="bg-gray-800 border-gray-600 text-white placeholder-gray-500 focus:border-blue-500 h-10"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-gray-300 text-sm font-medium">Password</label>
                <ShadInput
                  type="password"
                  placeholder="••••••••"
                  value={form.password}
                  onChange={update("password")}
                  required
                  className="bg-gray-800 border-gray-600 text-white placeholder-gray-500 focus:border-blue-500 h-10"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-gray-300 text-sm font-medium">Confirm Password</label>
                <ShadInput
                  type="password"
                  placeholder="••••••••"
                  value={form.confirmPassword}
                  onChange={update("confirmPassword")}
                  required
                  className="bg-gray-800 border-gray-600 text-white placeholder-gray-500 focus:border-blue-500 h-10"
                />
              </div>

              {error && (
                <div
                  className="rounded-md px-3 py-2 text-sm"
                  style={{ background: "rgba(127,29,29,0.4)", border: "1px solid rgba(239,68,68,0.5)", color: "#fca5a5" }}
                >
                  {error}
                </div>
              )}

              <ShadButton
                type="submit"
                disabled={loading}
                className="w-full bg-blue-600 hover:bg-blue-500 text-white font-medium h-10"
              >
                {loading ? "Creating account..." : "Create Account"}
              </ShadButton>

              <p className="text-center text-sm text-gray-400">
                Already have an account?{" "}
                <Link to="/login" className="text-blue-400 hover:text-blue-300 font-medium">
                  Sign in
                </Link>
              </p>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

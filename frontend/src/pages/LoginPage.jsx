import { useState } from "react";
import { ArrowRight, Orbit } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import ErrorAlert from "../components/ErrorAlert";
import { extractApiError } from "../api/client";
import { useAuth } from "../contexts/AuthContext";

export default function LoginPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [isRegistering, setIsRegistering] = useState(false);
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const setField = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");
    setSubmitting(true);
    try {
      if (isRegistering) {
        await register({
          full_name: form.full_name.trim(),
          email: form.email.trim(),
          password: form.password,
        });
        setIsRegistering(false);
        setNotice("Account created. Sign in with your new credentials.");
      } else {
        await login({ email: form.email.trim(), password: form.password });
        navigate(location.state?.from?.pathname || "/", { replace: true });
      }
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-100 px-4 py-10">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-7 shadow-sm sm:p-9">
        <div className="mb-7 flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white">
            <Orbit className="h-6 w-6" />
          </div>
          <div>
            <p className="text-xl font-bold tracking-tight text-slate-950">ORBIT AI</p>
            <p className="text-sm text-slate-500">Business operations</p>
          </div>
        </div>

        <h1 className="text-2xl font-bold text-slate-950">
          {isRegistering ? "Create your account" : "Welcome back"}
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          {isRegistering
            ? "Register an employee account to access the workspace."
            : "Sign in to manage your business operations."}
        </p>

        {notice && (
          <p
            role="status"
            className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
          >
            {notice}
          </p>
        )}
        <div className="mt-5">
          <ErrorAlert message={error} />
        </div>

        <form className="mt-5 space-y-4" onSubmit={handleSubmit}>
          {isRegistering && (
            <label className="block text-sm font-medium text-slate-700">
              Full name
              <input
                autoComplete="name"
                required
                maxLength={100}
                value={form.full_name}
                onChange={setField("full_name")}
                className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </label>
          )}
          <label className="block text-sm font-medium text-slate-700">
            Email
            <input
              type="email"
              autoComplete="email"
              required
              maxLength={255}
              value={form.email}
              onChange={setField("email")}
              className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
          </label>
          <label className="block text-sm font-medium text-slate-700">
            Password
            <input
              type="password"
              autoComplete={isRegistering ? "new-password" : "current-password"}
              required
              minLength={isRegistering ? 8 : 1}
              maxLength={128}
              value={form.password}
              onChange={setField("password")}
              className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
          </label>
          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting
              ? "Please wait..."
              : isRegistering
                ? "Create account"
                : "Sign in"}
            {!submitting && <ArrowRight className="h-4 w-4" />}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-500">
          {isRegistering ? "Already registered?" : "Need an account?"}{" "}
          <button
            type="button"
            onClick={() => {
              setIsRegistering((current) => !current);
              setError("");
              setNotice("");
            }}
            className="font-semibold text-indigo-700 hover:text-indigo-900"
          >
            {isRegistering ? "Sign in" : "Register"}
          </button>
        </p>
      </section>
    </main>
  );
}

import { useState } from "react";
import type { FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";

type Mode = "login" | "signup" | "forgot" | "reset";

const input = "w-full px-4 py-3 bg-white border border-pool-200 rounded-xl focus:ring-2 focus:ring-pool-400 focus:border-pool-400 focus:outline-none text-pool-900 placeholder:text-slate-400";

export default function AuthForm() {
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mode, setMode] = useState<Mode>("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const switchMode = (m: Mode) => { setMode(m); setError(""); setMessage(""); setPassword(""); setConfirm(""); };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(""); setMessage(""); setBusy(true);
    try {
      if (mode === "login" || mode === "signup") {
        const res = mode === "login" ? await api.login(email, password) : await api.signup(name, email, password);
        signIn(res.token, res.user);
        const from = (location.state as { from?: string } | null)?.from;
        navigate(from || "/dashboard", { replace: true });
      } else if (mode === "forgot") {
        await api.forgotPassword(email);
        setMode("reset");
        setMessage("Account found. Choose a new password.");
      } else {
        if (password !== confirm) throw new Error("Passwords do not match");
        const res = await api.resetPassword(email, password);
        switchMode("login");
        setMessage(res.message);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const titles: Record<Mode, string> = {
    login: "Welcome back", signup: "Create your account", forgot: "Forgot password", reset: "Set a new password",
  };

  return (
    <div className="grid lg:grid-cols-2 gap-10 items-center min-h-[70vh]">
      <div className="text-white hidden lg:block">
        <h1 className="text-5xl font-bold leading-tight drop-shadow-lg">Your AI-powered<br />personal swimming coach</h1>
        <p className="mt-5 text-lg text-pool-100 max-w-lg">
          Upload a short clip of your swim. SwimSensei tracks your body with computer vision, recognises your stroke with a
          five-model ensemble, compares your joint angles with expert swimmers and recommends drills.
        </p>
        <ul className="mt-6 space-y-2 text-pool-50">
          {["Stroke recognition: freestyle, breaststroke, butterfly", "Frame-by-frame posture feedback", "Progress tracking & personalised drills"].map((t) => (
            <li key={t} className="flex items-center gap-2"><span className="w-5 h-5 rounded-full bg-accent-yellow text-pool-900 text-xs font-bold flex items-center justify-center">✓</span>{t}</li>
          ))}
        </ul>
      </div>

      <div className="glass-panel w-full max-w-md mx-auto p-8 sm:p-10 rounded-2xl">
        <h2 className="text-3xl font-bold text-pool-900 mb-1">{titles[mode]}</h2>
        <p className="text-slate-600 mb-6 text-sm">
          {mode === "login" ? "Log in to analyse your swims." : mode === "signup" ? "Start tracking your technique in minutes." : "We'll help you get back in the water."}
        </p>

        {message && <div className="bg-green-50 border border-green-200 text-green-800 p-3 rounded-lg mb-4 text-sm">{message}</div>}
        {error && <div className="bg-red-50 border border-red-200 text-red-800 p-3 rounded-lg mb-4 text-sm" role="alert">{error}</div>}

        <form onSubmit={submit} className="space-y-4">
          {mode === "signup" && (
            <input className={input} placeholder="Full name" value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" />
          )}
          <input className={input} type="email" placeholder="Email address" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" readOnly={mode === "reset"} />
          {mode !== "forgot" && (
            <input className={input} type="password" placeholder={mode === "reset" ? "New password" : "Password"} value={password}
              onChange={(e) => setPassword(e.target.value)} required minLength={mode === "login" ? undefined : 6}
              autoComplete={mode === "login" ? "current-password" : "new-password"} />
          )}
          {mode === "reset" && (
            <input className={input} type="password" placeholder="Confirm new password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required autoComplete="new-password" />
          )}
          {mode === "login" && (
            <div className="text-right -mt-1">
              <button type="button" onClick={() => switchMode("forgot")} className="text-sm font-medium text-pool-600 hover:text-pool-800">Forgot password?</button>
            </div>
          )}
          <button type="submit" disabled={busy}
            className="w-full bg-pool-600 text-white py-3 rounded-xl hover:bg-pool-700 shadow-md font-bold text-lg disabled:opacity-60">
            {busy ? "Please wait…" : mode === "login" ? "Log in" : mode === "signup" ? "Sign up" : mode === "forgot" ? "Continue" : "Reset password"}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-pool-200/60 text-center text-sm text-slate-600">
          {mode === "login" ? (
            <>New to SwimSensei? <button onClick={() => switchMode("signup")} className="text-pool-700 font-bold hover:underline">Create an account</button></>
          ) : (
            <>Already have an account? <button onClick={() => switchMode("login")} className="text-pool-700 font-bold hover:underline">Log in</button></>
          )}
        </div>
      </div>
    </div>
  );
}

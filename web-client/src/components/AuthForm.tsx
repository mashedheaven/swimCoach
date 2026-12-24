import { useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Icon, LaneRope, btn } from "./ui";

type Mode = "login" | "signup" | "forgot" | "reset";

const input = "w-full h-12 px-3.5 bg-white border border-pool-200 rounded-[14px] focus:ring-2 focus:ring-pool-400 focus:border-pool-400 focus:outline-none text-ink text-base read-only:bg-pool-50";
const FEATURES = ["Stroke recognition: freestyle, breaststroke, butterfly", "Frame-by-frame posture feedback", "Progress tracking and personalised drills", "Pool swims from your Apple Watch or Wear OS watch"];

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="flex flex-col gap-1.5"><span className="text-sm font-bold text-deep">{label}</span>{children}</label>;
}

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
    <div className="grid lg:grid-cols-[1fr_460px] gap-12 items-center min-h-[70vh] lg:py-6">
      <div className="hidden lg:block">
        <span className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[13px] font-bold bg-lane/15 text-lane">
          <Icon name="sparkle" size={14} /> AI swim coach
        </span>
        <h1 className="mt-[18px] text-[64px] leading-[1.02] font-extrabold text-white">Every length,<br />read like a coach would.</h1>
        <p className="mt-5 text-[19px] leading-relaxed text-[#BFDCE8] max-w-[560px]">
          Upload a short side-on clip. SwimSensei tracks your body, recognises your stroke, compares your joint angles with
          expert swimmers and picks the drills that fix the biggest gap first.
        </p>
        <ul className="mt-7 flex flex-col gap-3.5">
          {FEATURES.map((t) => (
            <li key={t} className="flex items-center gap-3 text-[17px] text-[#E6F4F8]">
              <span className="w-[26px] h-[26px] rounded-full bg-lane text-ink flex items-center justify-center shrink-0"><Icon name="check" size={15} strokeWidth={2.6} /></span>{t}
            </li>
          ))}
        </ul>
        <LaneRope floats={28} height={7} className="mt-8 max-w-[420px]" />
      </div>

      <div className="glass-panel !bg-white/92 w-full max-w-[460px] mx-auto p-7 sm:p-9 rounded-[28px]">
        <h2 className="text-[32px] font-extrabold text-ink mb-1.5">{titles[mode]}</h2>
        <p className="text-muted mb-6 text-[15px]">
          {mode === "login" ? "Log in to analyse your swims." : mode === "signup" ? "Start tracking your technique in minutes." : "We'll help you get back in the water."}
        </p>

        {message && <div className="bg-[#E2F4EC] text-[#10774F] font-bold px-3.5 py-3 rounded-xl mb-4 text-sm">{message}</div>}
        {error && <div className="bg-[#FBE9E7] text-[#8E2219] font-bold px-3.5 py-3 rounded-xl mb-4 text-sm" role="alert">{error}</div>}

        <form onSubmit={submit} className="space-y-4">
          {mode === "signup" && (
            <Field label="Full name"><input className={input} value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" /></Field>
          )}
          <Field label="Email address"><input className={input} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" readOnly={mode === "reset"} /></Field>
          {mode !== "forgot" && (
            <Field label={mode === "reset" ? "New password" : "Password"}>
              <input className={input} type="password" value={password}
                onChange={(e) => setPassword(e.target.value)} required minLength={mode === "login" ? undefined : 6}
                autoComplete={mode === "login" ? "current-password" : "new-password"} />
            </Field>
          )}
          {mode === "reset" && (
            <Field label="Confirm new password"><input className={input} type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required autoComplete="new-password" /></Field>
          )}
          {mode === "login" && (
            <div className="text-right -mt-1">
              <button type="button" onClick={() => switchMode("forgot")} className="text-sm font-bold text-pool-600 hover:text-pool-800">Forgot password?</button>
            </div>
          )}
          <button type="submit" disabled={busy}
            className={`${btn.primary} w-full min-h-[54px] text-[17px] mt-1`}>
            {busy ? "Please wait…" : mode === "login" ? "Log in" : mode === "signup" ? "Sign up" : mode === "forgot" ? "Continue" : "Reset password"}
          </button>
        </form>

        <div className="mt-6 pt-[18px] border-t border-pool-200 text-center text-[15px] text-muted">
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

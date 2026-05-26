import React, { useState } from "react";

interface AuthFormProps {
  onAuthSuccess: (name: string, email: string) => void;
}

const API_BASE = "http://localhost:5001/api";

const AuthForm: React.FC<AuthFormProps> = ({ onAuthSuccess }) => {
  const [isLogin, setIsLogin] = useState(true);
  const [isReset, setIsReset] = useState(false); // reset form state
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const handleSubmit = async (mode: "login" | "signup" | "forgot" | "reset") => {
    setError("");
    setMessage("");

    try {
      let res: Response;
      let data: any;

      if (mode === "signup") {
        res = await fetch(`${API_BASE}/signup`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, email, password }),
        });
        data = await res.json();
        if (!res.ok) throw new Error(data.error || "Signup failed");
        setMessage(data.message);
        setIsLogin(true);
      } else if (mode === "login") {
        res = await fetch(`${API_BASE}/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password }),
        });
        data = await res.json();
        if (!res.ok) throw new Error(data.error || "Login failed");
        setMessage(data.message);
        onAuthSuccess(data.name, data.email);
      } else if (mode === "forgot") {
        if (!email) {
          setError("Enter your email");
          return;
        }
        res = await fetch(`${API_BASE}/forgot-password`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email }),
        });
        data = await res.json();
        if (!res.ok) throw new Error(data.error || "Forgot password failed");
        setIsReset(true);
        setMessage("Check your email for reset link or set new password below");
      } else if (mode === "reset") {
        if (!email) {
          setError("Enter your email");
          return;
        }
        if (password !== confirmPassword) {
          setError("Passwords do not match");
          return;
        }
        res = await fetch(`${API_BASE}/reset-password`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password }),
        });
        data = await res.json();
        if (!res.ok) throw new Error(data.error || "Reset failed");
        setMessage(data.message);
        setIsReset(false);
        setIsLogin(true);
        setPassword("");
        setConfirmPassword("");
      }
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="flex-grow flex items-center justify-center -mt-10">
      <div className="glass-panel w-full max-w-md p-10 rounded-2xl relative overflow-hidden">
        <div className="absolute top-0 right-0 -mr-16 -mt-16 w-32 h-32 bg-pool-400 rounded-full opacity-20 blur-2xl pointer-events-none"></div>
        <div className="absolute bottom-0 left-0 -ml-16 -mb-16 w-32 h-32 bg-accent-yellow rounded-full opacity-20 blur-2xl pointer-events-none"></div>
        
        <div className="relative z-10">
          <h1 className="text-3xl font-bold text-center mb-8 text-pool-800">
            {isReset ? "Reset Password" : isLogin ? "Login to SwimSensei" : "Join SwimSensei"}
          </h1>

          {message && <div className="bg-green-100/80 border border-green-200 text-green-700 p-3 rounded-lg mb-6 text-center text-sm font-medium">{message}</div>}
          {error && <div className="bg-red-100/80 border border-red-200 text-red-700 p-3 rounded-lg mb-6 text-center text-sm font-medium">{error}</div>}

          {!isReset ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSubmit(isLogin ? "login" : "signup");
              }}
              className="space-y-5"
            >
              {!isLogin && (
                <div>
                  <input
                    type="text"
                    placeholder="Full Name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="w-full px-4 py-3 bg-white/60 border border-pool-200 rounded-xl focus:ring-2 focus:ring-pool-400 focus:border-pool-400 focus:outline-none transition-all placeholder-pool-400/70 text-pool-900"
                    required
                  />
                </div>
              )}
              <div>
                <input
                  type="email"
                  placeholder="Email Address"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-4 py-3 bg-white/60 border border-pool-200 rounded-xl focus:ring-2 focus:ring-pool-400 focus:border-pool-400 focus:outline-none transition-all placeholder-pool-400/70 text-pool-900"
                  required
                />
              </div>
              <div>
                <input
                  type="password"
                  placeholder="Password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-4 py-3 bg-white/60 border border-pool-200 rounded-xl focus:ring-2 focus:ring-pool-400 focus:border-pool-400 focus:outline-none transition-all placeholder-pool-400/70 text-pool-900"
                  required
                />
              </div>

              {isLogin && (
                <div className="text-right">
                  <button
                    type="button"
                    onClick={() => handleSubmit("forgot")}
                    className="text-sm font-medium text-pool-600 hover:text-pool-800 transition-colors"
                  >
                    Forgot password?
                  </button>
                </div>
              )}

              <button
                type="submit"
                className="w-full bg-pool-600 text-white py-3 rounded-xl hover:bg-pool-700 shadow-md hover:shadow-lg transition-all duration-300 font-bold text-lg transform hover:-translate-y-0.5"
              >
                {isLogin ? "Login" : "Sign Up"}
              </button>
            </form>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSubmit("reset");
              }}
              className="space-y-5"
            >
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Email Address"
                className="w-full px-4 py-3 bg-white/60 border border-pool-200 rounded-xl focus:ring-2 focus:ring-pool-400 focus:outline-none transition-all placeholder-pool-400/70 text-pool-900"
                required
              />
              <input
                type="password"
                placeholder="New Password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-4 py-3 bg-white/60 border border-pool-200 rounded-xl focus:ring-2 focus:ring-pool-400 focus:outline-none transition-all placeholder-pool-400/70 text-pool-900"
                required
              />
              <input
                type="password"
                placeholder="Confirm Password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full px-4 py-3 bg-white/60 border border-pool-200 rounded-xl focus:ring-2 focus:ring-pool-400 focus:outline-none transition-all placeholder-pool-400/70 text-pool-900"
                required
              />
              <button
                type="submit"
                className="w-full bg-accent-yellow text-pool-900 py-3 rounded-xl hover:bg-accent-yellow-hover shadow-md hover:shadow-lg transition-all duration-300 font-bold text-lg transform hover:-translate-y-0.5"
              >
                Reset Password
              </button>
            </form>
          )}

          {!isReset && (
            <div className="mt-8 pt-6 border-t border-pool-200/50 text-center">
              <p className="text-pool-700 font-medium text-sm">
                {isLogin ? "Don't have an account?" : "Already have an account?"}{" "}
                <button
                  onClick={() => {
                    setIsLogin(!isLogin);
                    setError("");
                    setMessage("");
                  }}
                  className="text-pool-600 font-bold hover:text-pool-800 hover:underline transition-colors ml-1"
                >
                  {isLogin ? "Sign Up" : "Login"}
                </button>
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default AuthForm;

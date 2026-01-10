import React, { useState } from "react";

interface AuthFormProps {
  onAuthSuccess: (name: string, email: string) => void;
}

const API_BASE = "http://localhost:5000/api";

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
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-blue-100">
      <div className="bg-white shadow-xl rounded-2xl w-full max-w-md p-10">
        <h1 className="text-3xl font-bold text-center mb-6 text-blue-700">
          {isReset ? "Reset Password" : isLogin ? "Login to SwimSensei" : "Sign Up for SwimSensei"}
        </h1>

        {message && <div className="bg-green-100 text-green-700 p-2 rounded mb-4 text-center">{message}</div>}
        {error && <div className="bg-red-100 text-red-700 p-2 rounded mb-4 text-center">{error}</div>}

        {!isReset ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSubmit(isLogin ? "login" : "signup");
            }}
            className="space-y-4"
          >
            {!isLogin && (
              <input
                type="text"
                placeholder="Full Name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-300 focus:outline-none"
                required
              />
            )}
            <input
              type="email"
              placeholder="Email Address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-300 focus:outline-none"
              required
            />
            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-300 focus:outline-none"
              required
            />

            {isLogin && (
              <div className="text-right text-sm">
                <button
                  type="button"
                  onClick={() => handleSubmit("forgot")}
                  className="text-blue-600 hover:underline"
                >
                  Forgot password?
                </button>
              </div>
            )}

            <button
              type="submit"
              className="w-full bg-blue-600 text-white py-2 rounded-lg hover:bg-blue-700 transition duration-300 font-semibold"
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
            className="space-y-4"
          >
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Email Address"
              className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-300 focus:outline-none"
              required
            />
            <input
              type="password"
              placeholder="New Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-300 focus:outline-none"
              required
            />
            <input
              type="password"
              placeholder="Confirm Password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-blue-300 focus:outline-none"
              required
            />
            <button
              type="submit"
              className="w-full bg-green-600 text-white py-2 rounded-lg hover:bg-green-700 transition duration-300 font-semibold"
            >
              Reset Password
            </button>
          </form>
        )}

        {!isReset && (
          <p className="mt-6 text-center text-gray-500 text-sm">
            {isLogin ? "Don't have an account?" : "Already have an account?"}{" "}
            <button
              onClick={() => {
                setIsLogin(!isLogin);
                setError("");
                setMessage("");
              }}
              className="text-blue-600 font-semibold hover:underline"
            >
              {isLogin ? "Sign Up" : "Login"}
            </button>
          </p>
        )}
      </div>
    </div>
  );
};

export default AuthForm;

import React, { useState } from "react";
import type { ReactNode } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import logo from "../assets/logo-1.png"; // high-res PNG
import menuIcon from "../assets/menu-icon.svg";
import bgImage from "../assets/swimsensei-bg.png";
import alexPic from "../assets/alex_profile_pic_128.png";

interface AppLayoutProps {
  children: ReactNode;
  user?: {
    name: string;
    email: string;
    profilePic?: string;
  } | null;
  setUser?: (user: any) => void;
}

const AppLayout: React.FC<AppLayoutProps> = ({ children, setUser, user }) => {
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  const handleLogout = () => {
    if (setUser) setUser(null);
    localStorage.removeItem("token");
    sessionStorage.removeItem("token");
    navigate("/"); // redirect to login
  };

  return (
    <div
      className="min-h-screen flex flex-col relative"
      style={{
        backgroundImage: `url(${bgImage})`,
        backgroundRepeat: "no-repeat",
        backgroundPosition: "center",
        backgroundSize: "cover",
      }}
    >
      {/* Optional overlay */}
      <div className="absolute inset-0 bg-pool-900/40 mix-blend-multiply pointer-events-none"></div>

      {/* Content */}
      <div className="relative z-10 flex flex-col flex-grow">
        {/* Header */}
        <header className="glass-panel-dark text-white sticky top-0 z-50 transition-all duration-300">
          <div className="max-w-7xl mx-auto flex justify-between items-center px-4 py-3 sm:py-4">
            {/* Logo + Title */}
            <Link to="/dashboard" className="flex items-center space-x-3 group">
              <img
                src={logo}
                alt="SwimSensei Logo"
                className="h-12 w-auto sm:h-16 md:h-16 object-contain drop-shadow-md transition-transform duration-300 group-hover:scale-110"
              />
              <h1 className="text-2xl sm:text-3xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-white to-pool-200 drop-shadow">
                SwimSensei
              </h1>
            </Link>

            {/* Desktop Navigation */}
            {!["/", "/signup", "/passwordreset"].includes(location.pathname) && (
              <div className="hidden sm:flex items-center space-x-6">
                {user && (
                  <div className="flex items-center space-x-3">
                    <img
                      src={user.profilePic || alexPic}
                      alt={`${user.name} Profile`}
                      className="h-10 w-10 rounded-full object-cover border-2 border-pool-300 shadow-sm"
                    />
                    <span className="text-base font-medium text-pool-50"> {user.name}</span>
                  </div>
                )}

                {location.pathname !== "/dashboard" && (
                  <Link
                    to="/dashboard"
                    className="text-base font-medium text-pool-100 hover:text-white hover:underline transition-colors duration-200"
                  >
                    Dashboard
                  </Link>
                )}

                <button
                  onClick={handleLogout}
                  className="bg-accent-yellow hover:bg-accent-yellow-hover text-pool-900 font-semibold px-5 py-2 rounded-lg shadow-md hover:shadow-lg transition-all duration-200 transform hover:-translate-y-0.5"
                >
                  Logout
                </button>
              </div>
            )}


            {/* Mobile Menu Button */}
            <div className="sm:hidden flex items-center">
              <button
                onClick={() => setMenuOpen(!menuOpen)}
                className="p-2 text-white hover:bg-pool-800/50 rounded-lg transition-colors"
              >
                <img
                  src={menuIcon}
                  alt="Menu"
                  className="h-8 w-8 object-contain filter invert"
                />
              </button>
            </div>
          </div>

          {/* Mobile Menu */}
          {menuOpen && (
            <div className="sm:hidden bg-pool-800/95 backdrop-blur-lg border-t border-pool-700/50 px-4 py-4 flex flex-col space-y-4 shadow-2xl absolute w-full">
              {user && (
                <div className="flex items-center space-x-3 pb-3 border-b border-pool-700/50">
                  <img
                    src={user.profilePic || alexPic}
                    alt={`${user.name} Profile`}
                    className="h-10 w-10 rounded-full object-cover border-2 border-pool-400"
                  />
                  <span className="text-white font-medium">{user.name}</span>
                </div>
              )}

              {location.pathname !== "/dashboard" && (
                <Link
                  to="/dashboard"
                  onClick={() => setMenuOpen(false)}
                  className="text-pool-100 hover:text-white font-medium block py-2 transition-colors"
                >
                  Dashboard
                </Link>
              )}

              <button
                onClick={handleLogout}
                className="bg-accent-yellow hover:bg-accent-yellow-hover text-pool-900 font-bold px-4 py-2.5 rounded-lg w-full text-center shadow transition-colors duration-200"
              >
                Logout
              </button>
            </div>
          )}
        </header>

        {/* Main Content */}
        <main className="flex-grow flex items-center justify-center p-4 sm:p-6 md:p-8">
          {children}
        </main>

        {/* Footer */}
        <footer className="glass-panel text-pool-800 font-medium p-4 text-center text-sm shadow-inner mt-auto border-t border-white/50">
          &copy; {new Date().getFullYear()} SwimSensei. All rights reserved.
        </footer>
      </div>
    </div>
  );
};

export default AppLayout;

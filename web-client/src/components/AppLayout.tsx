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
      {/* <div className="absolute inset-0 bg-black bg-opacity-10"></div> */}

      {/* Content */}
      <div className="relative z-10 flex flex-col flex-grow">
        {/* Header */}
        <header className="bg-blue-700 bg-opacity-80 text-white shadow-md">
          <div className="max-w-7xl mx-auto flex justify-between items-center px-4 py-3 sm:py-4">
            {/* Logo + Title */}
            <Link to="/dashboard" className="flex items-center space-x-2">
              <img
                src={logo}
                alt="SwimSensei Logo"
                className="h-14 w-auto sm:h-16 md:h-20 object-contain drop-shadow-md"
              />
              <h1 className="text-xl sm:text-2xl md:text-3xl font-bold">
                SwimSensei
              </h1>
            </Link>

            {/* Desktop Navigation */}
            {/* Only show Dashboard + Logout if NOT on login, signup, or password reset pages */}
            {!["/", "/signup", "/passwordreset"].includes(location.pathname) && (
              <div className="hidden sm:flex items-center space-x-4">
                {user && (
                  <div className="flex items-center space-x-2">
                    <img
                      src={user.profilePic || alexPic}
                      alt={`${user.name} Profile`}
                      className="h-8 w-8 sm:h-10 sm:w-10 rounded-full object-cover"
                    />
                    <span className="text-sm sm:text-base text-white"> {user.name}</span>
                  </div>
                )}

                {location.pathname !== "/dashboard" && (
                  <Link
                    to="/dashboard"
                    className="text-sm sm:text-base hover:underline"
                  >
                    Dashboard
                  </Link>
                )}

                <button
                  onClick={handleLogout}
                  className="bg-red-500 hover:bg-red-600 px-3 py-1 sm:px-4 sm:py-2 rounded text-sm sm:text-base transition-colors duration-200"
                >
                  Logout
                </button>
              </div>
            )}


            {/* Mobile Menu Button */}
            <div className="sm:hidden flex items-center">
              <button
                onClick={() => setMenuOpen(!menuOpen)}
                className="p-2"
              >
                <img
                  src={menuIcon}
                  alt="Menu"
                  className="h-6 w-6 object-contain"
                />
              </button>
            </div>
          </div>

          {/* Mobile Menu */}
          {menuOpen && (
            <div className="sm:hidden bg-blue-700 bg-opacity-90 px-4 py-2 flex flex-col space-y-2">
              {user && (
                <div className="flex items-center space-x-2 mb-2">
                  <img
                    src={user.profilePic || "/assets/alex_profile_pic.png"}
                    alt={`${user.name} Profile`}
                    className="h-8 w-8 rounded-full object-cover"
                  />
                  <span className="text-white">{user.name}</span>
                </div>
              )}

              {location.pathname !== "/dashboard" && (
                <Link
                  to="/dashboard"
                  onClick={() => setMenuOpen(false)}
                  className="hover:underline text-white"
                >
                  Dashboard
                </Link>
              )}

              <button
                onClick={handleLogout}
                className="bg-red-500 hover:bg-red-600 px-3 py-1 rounded text-white transition-colors duration-200"
              >
                Logout
              </button>
            </div>
          )}
        </header>

        {/* Main Content */}
        <main className="flex-grow flex items-center justify-center p-4">
          {children}
        </main>

        {/* Footer */}
        <footer className="bg-gray-100 bg-opacity-80 text-gray-600 p-4 text-center shadow-inner">
          &copy; {new Date().getFullYear()} SwimSensei. All rights reserved.
        </footer>
      </div>
    </div>
  );
};

export default AppLayout;

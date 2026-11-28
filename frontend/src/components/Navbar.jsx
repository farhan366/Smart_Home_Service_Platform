import { Link, NavLink, useNavigate } from "react-router-dom";
import { Home, LogOut, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";

const linkClass = ({ isActive }) =>
  `rounded-md px-3 py-1.5 text-sm font-medium ${isActive ? "bg-lagoon-tint text-lagoon-dark" : "text-ink/70 hover:text-ink"}`;

export default function Navbar() {
  const { user, logout, hasRole } = useAuth();
  const navigate = useNavigate();

  return (
    <header className="border-b border-line bg-white">
      <nav className="mx-auto flex max-w-7xl flex-wrap items-center gap-1.5 px-4 py-3">
        <Link to={hasRole("admin") ? "/admin/dashboard" : "/"} className="mr-4 flex items-center gap-2 font-display text-lg font-bold">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-lagoon text-white"><Home size={18} /></span>
          Smart Home Services
        </Link>
        {!hasRole("admin") && <NavLink to="/" end className={linkClass}>Find a pro</NavLink>}

        {hasRole("customer") && (
          <>
            <NavLink to="/recommendations" className={linkClass}>
              <span className="inline-flex items-center gap-1"><Sparkles size={14} className="text-marigold" /> AI Picks</span>
            </NavLink>
            <NavLink to="/book" className={linkClass}>Book a service</NavLink>
            <NavLink to="/bookings" className={linkClass}>My bookings</NavLink>
            <NavLink to="/disputes" className={linkClass}>Disputes</NavLink>
            <NavLink to="/account/addresses" className={linkClass}>My addresses</NavLink>
          </>
        )}

        {hasRole("provider") && (
          <>
            <NavLink to="/provider/jobs" className={linkClass}>Requests &amp; jobs</NavLink>
            <NavLink to="/provider/schedule" className={linkClass}>Schedule</NavLink>
            <NavLink to="/provider/revenue" className={linkClass}>Revenue</NavLink>
            <NavLink to="/provider/reviews" className={linkClass}>Reviews</NavLink>
            <NavLink to="/provider/disputes" className={linkClass}>Disputes</NavLink>
            <NavLink to="/provider/dashboard" className={linkClass}>My profile</NavLink>
          </>
        )}

        {hasRole("admin") && (
          <>
            <NavLink to="/admin/dashboard" className={linkClass}>Analytics</NavLink>
            <NavLink to="/admin/disputes" className={linkClass}>Disputes</NavLink>
            <NavLink to="/admin/verifications" className={linkClass}>Verifications</NavLink>
            <NavLink to="/" end className={linkClass}>Directory</NavLink>
          </>
        )}

        <div className="ml-auto flex items-center gap-3">
          {user ? (
            <>
              <span className="hidden text-sm text-ink/70 sm:inline">
                {user.full_name}
                {user.role === "admin" && <span className="ml-1.5 rounded bg-lagoon-tint px-1.5 py-0.5 text-[10px] font-bold uppercase text-lagoon-dark">Admin</span>}
              </span>
              <button className="btn-ghost" onClick={() => { logout(); navigate("/"); }}>
                <LogOut size={16} /> Sign out
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn-ghost">Sign in</Link>
              <Link to="/register" className="btn-primary">Create account</Link>
            </>
          )}
        </div>
      </nav>
    </header>
  );
}

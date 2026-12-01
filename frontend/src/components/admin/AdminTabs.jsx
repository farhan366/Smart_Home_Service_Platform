import { NavLink } from "react-router-dom";
import { BarChart3, ShieldAlert, ShieldCheck } from "lucide-react";


const TABS = [
  { to: "/admin/dashboard", label: "Platform Analytics", icon: BarChart3 },
  { to: "/admin/disputes", label: "Dispute Queue", icon: ShieldAlert },
  { to: "/admin/verifications", label: "Provider Verifications", icon: ShieldCheck },
];

export default function AdminTabs() {
  return (
    <nav className="flex gap-1 overflow-x-auto rounded-lg bg-white p-1 ring-1 ring-line" aria-label="Admin workspace">
      {TABS.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          className={({ isActive }) =>
            `inline-flex shrink-0 items-center gap-2 rounded-md px-3.5 py-1.5 text-sm font-medium ${
              isActive ? "bg-lagoon text-white" : "text-ink/70 hover:bg-lagoon-tint"
            }`
          }
        >
          <Icon size={16} /> {label}
        </NavLink>
      ))}
    </nav>
  );
}

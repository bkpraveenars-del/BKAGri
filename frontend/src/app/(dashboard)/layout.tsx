"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LayoutDashboard, Upload, History, User, LogOut, Leaf } from "lucide-react";
import { clsx } from "clsx";
import api from "@/lib/api";

const navItems = [
  { href: "/dashboard", icon: LayoutDashboard, label: "Dashboard" },
  { href: "/upload",    icon: Upload,          label: "Upload Data" },
  { href: "/analysis",  icon: History,         label: "Analysis History" },
  { href: "/profile",   icon: User,            label: "Profile" },
];

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();

  const logout = async () => {
    try { await api.post("/auth/logout"); } catch { /* silent */ }
    router.push("/login");
  };

  return (
    <div className="flex h-screen bg-gray-50 overflow-hidden">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 bg-primary-800 flex flex-col shadow-xl">
        {/* Logo */}
        <div className="flex items-center gap-3 px-5 py-5 border-b border-primary-700">
          <div className="bg-accent-500 p-2 rounded-lg"><Leaf className="w-5 h-5 text-white" /></div>
          <span className="text-xl font-black text-white tracking-tight">PHENOVISTA</span>
        </div>

        {/* Nav */}
        <nav className="flex-1 p-4 space-y-1">
          {navItems.map(({ href, icon: Icon, label }) => {
            const active = pathname === href || pathname.startsWith(href + "/");
            return (
              <Link key={href} href={href}
                className={clsx(
                  "flex items-center gap-3 px-4 py-2.5 rounded-xl text-sm font-medium transition-all",
                  active ? "bg-primary-600 text-white shadow-sm" : "text-primary-200 hover:bg-primary-700 hover:text-white"
                )}>
                <Icon className="w-4.5 h-4.5 shrink-0" /> {label}
              </Link>
            );
          })}
        </nav>

        {/* Logout */}
        <div className="p-4 border-t border-primary-700">
          <button onClick={logout}
            className="flex items-center gap-3 w-full px-4 py-2.5 rounded-xl text-sm font-medium text-primary-200 hover:bg-red-900/40 hover:text-red-300 transition-all">
            <LogOut className="w-4 h-4" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        <div className="min-h-full">
          {children}
        </div>
      </main>
    </div>
  );
}

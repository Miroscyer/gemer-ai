import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  FileText,
  Calendar,
  BarChart3,
  UserCircle,
  Settings,
  Bell,
  ChevronLeft,
  ChevronRight,
  Gamepad2,
} from "lucide-react";

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

const navItems = [
  { to: "/overview", label: "总览", icon: LayoutDashboard },
  { to: "/content", label: "内容中心", icon: FileText },
  { to: "/publish", label: "发布日历", icon: Calendar },
  { to: "/analytics", label: "数据分析", icon: BarChart3 },
  { to: "/persona", label: "人设管理", icon: UserCircle },
  { to: "/automation", label: "自动化设置", icon: Settings },
  { to: "/alerts", label: "告警日志", icon: Bell },
];

export default function Sidebar({ collapsed, onToggle }: SidebarProps) {
  return (
    <aside
      className={`flex flex-col bg-[var(--color-sidebar)] text-white transition-all duration-200 ${
        collapsed ? "w-16" : "w-56"
      }`}
    >
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 py-5 border-b border-white/10">
        <Gamepad2 className="w-7 h-7 text-[var(--color-primary)] shrink-0" />
        {!collapsed && (
          <span className="font-semibold text-sm leading-tight">
            游戏测评 Agent
          </span>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 py-3 overflow-y-auto">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `flex items-center gap-3 px-4 py-2.5 mx-2 rounded-lg text-sm transition-colors ${
                isActive
                  ? "bg-[var(--color-primary)] text-white"
                  : "text-gray-300 hover:bg-white/10 hover:text-white"
              } ${collapsed ? "justify-center px-2" : ""}`
            }
            title={collapsed ? item.label : undefined}
          >
            <item.icon className="w-5 h-5 shrink-0" />
            {!collapsed && <span>{item.label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Collapse toggle */}
      <button
        onClick={onToggle}
        className="flex items-center justify-center h-10 border-t border-white/10 text-gray-400 hover:text-white hover:bg-white/5 transition-colors"
      >
        {collapsed ? (
          <ChevronRight className="w-4 h-4" />
        ) : (
          <ChevronLeft className="w-4 h-4" />
        )}
      </button>
    </aside>
  );
}

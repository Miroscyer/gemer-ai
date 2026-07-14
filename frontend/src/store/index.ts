import { create } from "zustand";

interface AppState {
  // Automation mode
  mode: "auto" | "semi" | "manual";
  setMode: (mode: "auto" | "semi" | "manual") => void;

  // Sidebar
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;

  // Selected account
  selectedAccountId: string | null;
  setSelectedAccount: (id: string | null) => void;
}

export const useAppStore = create<AppState>((set) => ({
  mode: "semi",
  setMode: (mode) => set({ mode }),

  sidebarCollapsed: false,
  toggleSidebar: () =>
    set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),

  selectedAccountId: null,
  setSelectedAccount: (id) => set({ selectedAccountId: id }),
}));

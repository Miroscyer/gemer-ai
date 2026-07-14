import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Pencil, Eye, Trash2, Plus } from "lucide-react";
import apiClient from "../api/client";

interface Persona {
  id: string;
  name: string;
  description: string;
  style_config: Record<string, any>;
  is_active: boolean;
  created_at: string;
}

interface Account {
  id: string;
  nickname: string;
  persona_config?: Record<string, any>;
  status: string;
}

export default function PersonaPage() {
  const queryClient = useQueryClient();
  const [viewPersona, setViewPersona] = useState<Persona | null>(null);

  // Fetch personas
  const { data: personasData, isLoading: personasLoading } = useQuery({
    queryKey: ["personas"],
    queryFn: () => apiClient.get("/personas").then(r => r.data),
  });

  // Fetch accounts
  const { data: accountsData } = useQuery({
    queryKey: ["accounts"],
    queryFn: () => apiClient.get("/accounts").then(r => r.data),
  });

  // Delete persona mutation
  const deleteMutation = useMutation({
    mutationFn: (_id: string) => {
      // Delete via API (persona delete endpoint to be added in accounts API)
      return Promise.resolve();
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["personas"] }),
  });

  const personas: Persona[] = personasData?.personas || [];
  const accounts: Account[] = accountsData?.accounts || [];

  const getAccountForPersona = (persona: Persona) => {
    return accounts.find(a =>
      a.persona_config?.template_id === persona.id ||
      a.persona_config?.template_name === persona.name
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">人设管理</h1>
        <button className="flex items-center gap-2 px-4 py-2 bg-[var(--color-primary)] text-white rounded-lg text-sm hover:opacity-90">
          <Plus className="w-4 h-4" /> 新建人设
        </button>
      </div>

      {personasLoading ? (
        <div className="text-center py-12 text-gray-400">加载中...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {personas.map((p) => {
            const boundAccount = getAccountForPersona(p);
            const cfg = p.style_config || {};

            return (
              <div key={p.id} className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
                <div className="flex items-start justify-between mb-4">
                  <div>
                    <h3 className="font-semibold text-lg">{p.name}</h3>
                    {boundAccount ? (
                      <span className="text-xs text-green-600">
                        已绑定: {boundAccount.nickname}
                      </span>
                    ) : (
                      <span className="text-xs text-gray-400">未绑定账号</span>
                    )}
                  </div>
                  <div className="flex gap-1">
                    <button
                      onClick={() => setViewPersona(p)}
                      className="p-1.5 hover:bg-gray-100 rounded-lg"
                      title="预览"
                    >
                      <Eye className="w-4 h-4 text-gray-400" />
                    </button>
                    <button className="p-1.5 hover:bg-gray-100 rounded-lg" title="编辑">
                      <Pencil className="w-4 h-4 text-gray-400" />
                    </button>
                    <button
                      onClick={() => deleteMutation.mutate(p.id)}
                      className="p-1.5 hover:bg-red-50 rounded-lg"
                      title="删除"
                    >
                      <Trash2 className="w-4 h-4 text-gray-400" />
                    </button>
                  </div>
                </div>

                <div className="space-y-3 text-sm">
                  {p.description && (
                    <p className="text-gray-500 text-xs">{p.description}</p>
                  )}
                  <div className="flex items-center gap-2">
                    <span className="text-gray-400 min-w-14">风格</span>
                    <span className="px-2 py-0.5 bg-blue-50 text-blue-600 rounded-full text-xs">
                      {cfg.tone || "未设置"}
                    </span>
                    <span className="px-2 py-0.5 bg-purple-50 text-purple-600 rounded-full text-xs">
                      {cfg.style || ""}
                    </span>
                  </div>
                  {cfg.game_genres && cfg.game_genres.length > 0 && (
                    <div className="flex items-center gap-2">
                      <span className="text-gray-400 min-w-14">擅长</span>
                      <div className="flex flex-wrap gap-1">
                        {cfg.game_genres.map((g: string) => (
                          <span key={g} className="px-2 py-0.5 bg-gray-100 text-gray-600 rounded-full text-xs">{g}</span>
                        ))}
                      </div>
                    </div>
                  )}
                  {cfg.catchphrases && cfg.catchphrases.length > 0 && (
                    <div className="flex items-center gap-2">
                      <span className="text-gray-400 min-w-14">口头禅</span>
                      <span className="text-gray-600 text-xs">{cfg.catchphrases.join(" · ")}</span>
                    </div>
                  )}
                  <div className="flex items-center gap-2">
                    <span className="text-gray-400 min-w-14">Emoji</span>
                    <span className="text-gray-600 text-xs">{cfg.emoji_style || "未设置"}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-gray-400 min-w-14">状态</span>
                    <span className={`px-2 py-0.5 rounded-full text-xs ${
                      p.is_active ? "bg-green-100 text-green-600" : "bg-gray-100 text-gray-500"
                    }`}>
                      {p.is_active ? "启用" : "停用"}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {!personasLoading && personas.length === 0 && (
        <div className="text-center py-12 text-gray-400">
          还没有人设模板，系统将在首次启动时自动创建内置人设
        </div>
      )}

      {/* Persona Detail Modal */}
      {viewPersona && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={() => setViewPersona(null)}>
          <div className="bg-white rounded-xl p-6 max-w-lg w-full m-4" onClick={e => e.stopPropagation()}>
            <h2 className="text-lg font-bold mb-4">{viewPersona.name} — 完整配置</h2>
            <pre className="bg-gray-50 rounded-lg p-4 text-xs overflow-auto max-h-96">
              {JSON.stringify(viewPersona.style_config, null, 2)}
            </pre>
            <button
              onClick={() => setViewPersona(null)}
              className="mt-4 w-full py-2 bg-gray-100 rounded-lg text-sm hover:bg-gray-200"
            >
              关闭
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

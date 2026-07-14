import { useState } from "react";
import { ToggleLeft, ToggleRight, Save } from "lucide-react";

export default function AutomationSettingsPage() {
  const [mode, setMode] = useState<"auto" | "semi" | "manual">("semi");
  const [autoReply, setAutoReply] = useState(true);
  const [proactiveEngage, setProactiveEngage] = useState(false);
  const [dailyLimit, setDailyLimit] = useState(2);

  return (
    <div className="space-y-6 max-w-2xl">
      <h1 className="text-2xl font-bold">自动化设置</h1>

      {/* Mode selector */}
      <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
        <h2 className="font-semibold mb-4">运行模式</h2>
        <div className="flex gap-2">
          {[
            { value: "auto", label: "全自动", desc: "从选题到发布全自动" },
            { value: "semi", label: "半自动", desc: "AI生成 + 人工审核" },
            { value: "manual", label: "手动", desc: "仅AI辅助生成" },
          ].map((opt) => (
            <button
              key={opt.value}
              onClick={() => setMode(opt.value as typeof mode)}
              className={`flex-1 p-4 rounded-lg border-2 text-left transition-colors ${
                mode === opt.value
                  ? "border-[var(--color-primary)] bg-red-50"
                  : "border-gray-200 hover:border-gray-300"
              }`}
            >
              <div className="text-sm font-semibold">{opt.label}</div>
              <div className="text-xs text-gray-400 mt-1">{opt.desc}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Toggle Settings */}
      <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100 space-y-4">
        <h2 className="font-semibold mb-4">功能开关</h2>

        <div className="flex items-center justify-between py-3 border-b border-gray-50">
          <div>
            <div className="text-sm font-medium">自动回复评论</div>
            <div className="text-xs text-gray-400">使用LLM生成个性化回复</div>
          </div>
          <button onClick={() => setAutoReply(!autoReply)} className="text-2xl">
            {autoReply ? (
              <ToggleRight className="w-8 h-8 text-[var(--color-primary)]" />
            ) : (
              <ToggleLeft className="w-8 h-8 text-gray-300" />
            )}
          </button>
        </div>

        <div className="flex items-center justify-between py-3 border-b border-gray-50">
          <div>
            <div className="text-sm font-medium">主动互动引流</div>
            <div className="text-xs text-gray-400">在同领域笔记下评论（极低频）</div>
          </div>
          <button onClick={() => setProactiveEngage(!proactiveEngage)} className="text-2xl">
            {proactiveEngage ? (
              <ToggleRight className="w-8 h-8 text-[var(--color-primary)]" />
            ) : (
              <ToggleLeft className="w-8 h-8 text-gray-300" />
            )}
          </button>
        </div>

        <div className="flex items-center justify-between py-3">
          <div>
            <div className="text-sm font-medium">每日发布上限</div>
            <div className="text-xs text-gray-400">每个账号每天最多发布数</div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setDailyLimit(Math.max(1, dailyLimit - 1))}
              className="w-8 h-8 rounded-lg border border-gray-200 hover:bg-gray-50"
            >−</button>
            <span className="w-8 text-center font-semibold">{dailyLimit}</span>
            <button
              onClick={() => setDailyLimit(Math.min(5, dailyLimit + 1))}
              className="w-8 h-8 rounded-lg border border-gray-200 hover:bg-gray-50"
            >+</button>
          </div>
        </div>
      </div>

      {/* Save */}
      <button className="flex items-center gap-2 px-6 py-2.5 bg-[var(--color-primary)] text-white rounded-lg hover:opacity-90">
        <Save className="w-4 h-4" /> 保存设置
      </button>
    </div>
  );
}

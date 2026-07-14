import { AlertTriangle, Info, XCircle, CheckCircle, Clock, Filter } from "lucide-react";

const events: { type: EventType; title: string; detail: string; time: string; account: string }[] = [
  { type: "warning", title: "互动率下降", detail: "账号「硬核老玩家」近3天互动率下降18%", time: "2小时前", account: "硬核老玩家" },
  { type: "error", title: "发布失败", detail: "《黑神话》笔记发布失败：检测到验证码", time: "昨天 18:30", account: "休闲游戏菌" },
  { type: "success", title: "发布成功", detail: "《独立游戏推荐》已成功发布", time: "昨天 10:30", account: "硬核老玩家" },
  { type: "info", title: "每日报告生成", detail: "7月14日运营日报已生成，涨粉 +12", time: "昨天 23:00", account: "系统" },
  { type: "error", title: "Cookie过期", detail: "账号「休闲游戏菌」登录态失效，需重新登录", time: "3天前", account: "休闲游戏菌" },
];

type EventType = "warning" | "error" | "success" | "info";

const iconMap: Record<EventType, React.ReactNode> = {
  warning: <AlertTriangle className="w-5 h-5 text-amber-500" />,
  error: <XCircle className="w-5 h-5 text-red-500" />,
  success: <CheckCircle className="w-5 h-5 text-green-500" />,
  info: <Info className="w-5 h-5 text-blue-500" />,
};

const bgMap: Record<EventType, string> = {
  warning: "bg-amber-50 border-amber-200",
  error: "bg-red-50 border-red-200",
  success: "bg-green-50 border-green-200",
  info: "bg-blue-50 border-blue-200",
};

export default function AlertsPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">告警与日志</h1>
        <button className="flex items-center gap-2 px-3 py-1.5 text-sm border border-gray-200 rounded-lg hover:bg-gray-50">
          <Filter className="w-4 h-4" /> 筛选
        </button>
      </div>

      {/* Stats bar */}
      <div className="flex gap-4 text-sm">
        <span className="flex items-center gap-1"><XCircle className="w-4 h-4 text-red-500" /> 2 错误</span>
        <span className="flex items-center gap-1"><AlertTriangle className="w-4 h-4 text-amber-500" /> 1 警告</span>
        <span className="flex items-center gap-1"><Info className="w-4 h-4 text-blue-500" /> 1 信息</span>
      </div>

      {/* Event list */}
      <div className="space-y-3">
        {events.map((e, i) => (
          <div
            key={i}
            className={`flex items-start gap-4 p-4 rounded-xl border ${bgMap[e.type]}`}
          >
            <div className="mt-0.5">{iconMap[e.type]}</div>
            <div className="flex-1">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-sm">{e.title}</span>
                <span className="text-xs px-1.5 py-0.5 bg-white/60 rounded text-gray-500">{e.account}</span>
              </div>
              <p className="text-sm text-gray-600 mt-0.5">{e.detail}</p>
            </div>
            <div className="flex items-center gap-1 text-xs text-gray-400 shrink-0">
              <Clock className="w-3 h-3" /> {e.time}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

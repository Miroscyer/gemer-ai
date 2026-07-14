import { useQuery } from "@tanstack/react-query";
import {
  TrendingUp,
  Users,
  FileText,
  Heart,
  Activity,
  AlertTriangle,
  CheckCircle,
  Clock,
} from "lucide-react";
import apiClient from "../api/client";

export default function OverviewPage() {
  // Fetch accounts
  const { data: accountsData } = useQuery({
    queryKey: ["accounts"],
    queryFn: () => apiClient.get("/accounts").then(r => r.data),
  });

  // Fetch posts
  const { data: postsData } = useQuery({
    queryKey: ["posts"],
    queryFn: () => apiClient.get("/posts?limit=10").then(r => r.data),
  });

  // Fetch automation status
  const { data: autoStatus } = useQuery({
    queryKey: ["automation-status"],
    queryFn: () => apiClient.get("/automation/status").then(r => r.data),
  });

  const accounts = accountsData?.accounts || [];
  const posts = postsData?.posts || [];
  const totalFollowers = accounts.reduce((sum: number, a: any) => sum + (a.follower_count || 0), 0);
  const recentPosts = posts.slice(0, 5);

  const stats = [
    { label: "粉丝总数", value: totalFollowers.toLocaleString(), change: "", icon: Users, positive: true },
    { label: "管理账号", value: String(accounts.length), change: "", icon: FileText, positive: true },
    { label: "笔记总数", value: String(postsData?.total || 0), change: "", icon: Heart, positive: true },
    { label: "自动模式", value: autoStatus?.auto_publish_enabled ? "开启" : "关闭", change: "", icon: Activity, positive: autoStatus?.auto_publish_enabled },
  ];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">总览面板</h1>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map((s) => (
          <div
            key={s.label}
            className="bg-white rounded-xl p-5 shadow-sm border border-gray-100"
          >
            <div className="flex items-center justify-between mb-3">
              <span className="text-sm text-gray-500">{s.label}</span>
              <s.icon className="w-5 h-5 text-gray-400" />
            </div>
            <div className="text-2xl font-bold">{s.value}</div>
            {s.change && (
              <span className={`text-xs ${s.positive ? "text-green-500" : "text-gray-400"}`}>
                {s.change}
              </span>
            )}
          </div>
        ))}
      </div>

      {/* Recent Posts & System Status */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Posts */}
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <h2 className="font-semibold mb-4">最近笔记</h2>
          <div className="space-y-3">
            {recentPosts.map((post: any, i: number) => (
              <div
                key={post.id || i}
                className="flex items-center justify-between py-2 border-b border-gray-50 last:border-0"
              >
                <div>
                  <div className="text-sm font-medium truncate max-w-60">{post.title}</div>
                  <div className="text-xs text-gray-400 mt-0.5">
                    {post.game_name || ""} · {new Date(post.created_at).toLocaleDateString("zh-CN")}
                  </div>
                </div>
                <div className="flex gap-3 text-xs text-gray-500">
                  <span className={`px-2 py-0.5 rounded-full text-xs ${
                    post.publish_status === "published" ? "bg-teal-100 text-teal-600" :
                    post.publish_status === "draft" ? "bg-gray-100 text-gray-600" :
                    "bg-blue-100 text-blue-600"
                  }`}>
                    {post.publish_status === "published" ? "已发布" :
                     post.publish_status === "draft" ? "草稿" : post.publish_status}
                  </span>
                </div>
              </div>
            ))}
            {recentPosts.length === 0 && (
              <div className="text-sm text-gray-400 py-4 text-center">暂无笔记</div>
            )}
          </div>
        </div>

        {/* System Status */}
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <h2 className="font-semibold mb-4">系统运行状态</h2>
          <div className="space-y-3">
            {[
              { name: "内容引擎", status: "运行中", color: "green" },
              { name: "发布引擎", status: autoStatus?.auto_publish_enabled ? "运行中" : "待机", color: autoStatus?.auto_publish_enabled ? "green" : "yellow" },
              { name: "互动引擎", status: autoStatus?.auto_reply_enabled ? "运行中" : "待机", color: autoStatus?.auto_reply_enabled ? "green" : "yellow" },
              { name: "增长引擎", status: "运行中", color: "green" },
              { name: "API服务", status: "在线", color: "green" },
            ].map((svc) => (
              <div
                key={svc.name}
                className="flex items-center justify-between py-2 border-b border-gray-50 last:border-0"
              >
                <span className="text-sm">{svc.name}</span>
                <span
                  className={`text-xs px-2 py-0.5 rounded-full flex items-center gap-1 ${
                    svc.color === "green"
                      ? "bg-green-100 text-green-700"
                      : "bg-yellow-100 text-yellow-700"
                  }`}
                >
                  {svc.color === "green" ? <CheckCircle className="w-3 h-3" /> : <Clock className="w-3 h-3" />}
                  {svc.status}
                </span>
              </div>
            ))}
          </div>

          {/* Scheduled Tasks */}
          {autoStatus?.active_tasks && (
            <div className="mt-4 p-3 bg-gray-50 rounded-lg">
              <div className="text-xs font-medium text-gray-500 mb-2">定时任务</div>
              <div className="space-y-1">
                {autoStatus.active_tasks.map((t: string) => (
                  <div key={t} className="text-xs text-gray-400">{t}</div>
                ))}
              </div>
            </div>
          )}

          {/* Quick Tip */}
          {accounts.length === 0 && (
            <div className="mt-4 flex items-center gap-2 p-3 bg-blue-50 rounded-lg text-sm text-blue-700">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              还没有配置账号，请先在「人设管理」中创建账号和绑定人设
            </div>
          )}
        </div>
      </div>

      {/* Growth Trend Placeholder */}
      <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
        <h2 className="font-semibold mb-4">粉丝增长趋势 (30天)</h2>
        <div className="h-48 flex items-center justify-center text-gray-400 bg-gray-50 rounded-lg">
          <div className="text-center">
            <TrendingUp className="w-8 h-8 mx-auto mb-2" />
            <span className="text-sm">发布内容后将自动生成数据趋势图</span>
          </div>
        </div>
      </div>
    </div>
  );
}

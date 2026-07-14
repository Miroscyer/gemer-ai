import { BarChart3, TrendingUp, Users, Eye, Heart, Bookmark } from "lucide-react";

const topPosts = [
  { title: "2024 Steam夏促必买清单", views: 12500, likes: 892, collects: 456, comments: 134, rate: "7.1%" },
  { title: "《黑神话》一周目通关测评", views: 8900, likes: 567, collects: 234, comments: 89, rate: "6.4%" },
  { title: "5款被低估的独立游戏", views: 6200, likes: 345, collects: 189, comments: 56, rate: "5.6%" },
];

export default function AnalyticsPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">数据分析</h1>

      {/* KPI Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: "总曝光", value: "45.2K", change: "+15%", icon: Eye },
          { label: "总互动", value: "3.8K", change: "+8.2%", icon: Heart },
          { label: "总收藏", value: "1.2K", change: "+22%", icon: Bookmark },
          { label: "涨粉", value: "+342", change: "+18%", icon: Users },
        ].map((kpi) => (
          <div key={kpi.label} className="bg-white rounded-xl p-4 shadow-sm border border-gray-100">
            <div className="flex items-center gap-2 text-gray-400 text-sm mb-2">
              <kpi.icon className="w-4 h-4" /> {kpi.label}
            </div>
            <div className="text-2xl font-bold">{kpi.value}</div>
            <span className="text-xs text-green-500">{kpi.change} vs 上周</span>
          </div>
        ))}
      </div>

      {/* Charts placeholder */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <h2 className="font-semibold mb-4 flex items-center gap-2">
            <TrendingUp className="w-5 h-5" /> 粉丝增长趋势
          </h2>
          <div className="h-56 flex items-center justify-center text-gray-400 bg-gray-50 rounded-lg">
            <span className="text-sm">增长曲线 — 集成 Recharts 后实现</span>
          </div>
        </div>
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <h2 className="font-semibold mb-4 flex items-center gap-2">
            <BarChart3 className="w-5 h-5" /> 内容类型表现
          </h2>
          <div className="h-56 flex items-center justify-center text-gray-400 bg-gray-50 rounded-lg">
            <span className="text-sm">柱状图 — 集成 Recharts 后实现</span>
          </div>
        </div>
      </div>

      {/* Top Posts Table */}
      <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
        <h2 className="font-semibold mb-4">笔记表现排行</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-gray-500">
                <th className="pb-2 font-medium">标题</th>
                <th className="pb-2 font-medium">曝光</th>
                <th className="pb-2 font-medium">点赞</th>
                <th className="pb-2 font-medium">收藏</th>
                <th className="pb-2 font-medium">评论</th>
                <th className="pb-2 font-medium">互动率</th>
              </tr>
            </thead>
            <tbody>
              {topPosts.map((post, i) => (
                <tr key={i} className="border-b last:border-0">
                  <td className="py-2.5 font-medium">{post.title}</td>
                  <td className="py-2.5">{post.views.toLocaleString()}</td>
                  <td className="py-2.5">❤️ {post.likes}</td>
                  <td className="py-2.5">📌 {post.collects}</td>
                  <td className="py-2.5">💬 {post.comments}</td>
                  <td className="py-2.5">
                    <span className="text-green-600 font-medium">{post.rate}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

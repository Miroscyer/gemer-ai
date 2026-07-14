import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Eye, Clock, CheckCircle, XCircle, Plus, RefreshCw, Trash2 } from "lucide-react";
import apiClient from "../api/client";

interface Post {
  id: string;
  account_id: string;
  title: string;
  content: string;
  tags: string[];
  topic_tags: string[];
  game_name?: string;
  topic_type?: string;
  publish_status: string;
  stats?: Record<string, number>;
  quality_score?: number;
  created_at: string;
}

interface Topic {
  id: string;
  game_name: string;
  topic_type: string;
  title: string;
  source_type: string;
  hot_score: number;
  status: string;
}

const TYPE_LABELS: Record<string, string> = {
  new_game_review: "新游测评",
  hidden_gem: "冷门宝藏",
  game_comparison: "游戏对比",
  guide_tips: "攻略技巧",
  game_ranking: "游戏推荐",
  industry_news: "游戏资讯",
  funny_moment: "搞笑时刻",
};

const statusBadge = (status: string) => {
  const map: Record<string, { label: string; cls: string }> = {
    draft: { label: "草稿", cls: "bg-gray-100 text-gray-600" },
    reviewing: { label: "审核中", cls: "bg-blue-100 text-blue-600" },
    approved: { label: "已通过", cls: "bg-green-100 text-green-600" },
    scheduled: { label: "已排期", cls: "bg-purple-100 text-purple-600" },
    published: { label: "已发布", cls: "bg-teal-100 text-teal-600" },
    failed: { label: "失败", cls: "bg-red-100 text-red-600" },
  };
  const s = map[status] || { label: status, cls: "bg-gray-100" };
  return <span className={`text-xs px-2 py-0.5 rounded-full ${s.cls}`}>{s.label}</span>;
};

export default function ContentCenterPage() {
  const queryClient = useQueryClient();
  const [viewPost, setViewPost] = useState<Post | null>(null);

  // Fetch posts
  const { data: postsData, isLoading: postsLoading } = useQuery({
    queryKey: ["posts"],
    queryFn: () => apiClient.get("/posts?limit=50").then(r => r.data),
  });

  // Fetch topics
  const { data: topicsData, isLoading: topicsLoading } = useQuery({
    queryKey: ["topics"],
    queryFn: () => apiClient.get("/topics?limit=30").then(r => r.data),
  });

  // Fetch accounts for generation
  const { data: accountsData } = useQuery({
    queryKey: ["accounts"],
    queryFn: () => apiClient.get("/accounts").then(r => r.data),
  });

  // Generate content mutation
  const generateMutation = useMutation({
    mutationFn: (body: { topic_id: string; account_id: string }) =>
      apiClient.post("/posts/generate", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["posts"] });
      queryClient.invalidateQueries({ queryKey: ["topics"] });
    },
  });

  // Delete post mutation
  const deleteMutation = useMutation({
    mutationFn: (id: string) => apiClient.delete(`/posts/${id}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["posts"] }),
  });

  // Trigger topic fetch
  const triggerFetchTopics = useMutation({
    mutationFn: () => apiClient.post("/automation/trigger", { task_name: "fetch_topics" }),
    onSuccess: () => {
      setTimeout(() => queryClient.invalidateQueries({ queryKey: ["topics"] }), 3000);
    },
  });

  const posts: Post[] = postsData?.posts || [];
  const reviewQueue = posts.filter(p => p.publish_status === "draft");
  const topics: Topic[] = topicsData?.topics || [];
  const accounts = accountsData?.accounts || [];

  const handleGenerate = (topicId: string) => {
    const accountId = accounts[0]?.id;
    if (accountId) {
      generateMutation.mutate({ topic_id: topicId, account_id: accountId });
    }
  };

  const handleDelete = (id: string) => {
    if (confirm("确认删除这篇笔记？")) {
      deleteMutation.mutate(id);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">内容中心</h1>
        <div className="flex gap-2">
          <button
            onClick={() => triggerFetchTopics.mutate()}
            disabled={triggerFetchTopics.isPending}
            className="flex items-center gap-2 px-3 py-2 text-sm border border-gray-200 rounded-lg hover:bg-gray-50 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${triggerFetchTopics.isPending ? "animate-spin" : ""}`} />
            更新选题
          </button>
          <button className="flex items-center gap-2 px-4 py-2 bg-[var(--color-primary)] text-white rounded-lg text-sm hover:opacity-90">
            <Plus className="w-4 h-4" /> 手动创建
          </button>
        </div>
      </div>

      {/* Topics Pool */}
      <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
        <h2 className="font-semibold mb-4 flex items-center gap-2">
          <Clock className="w-5 h-5 text-blue-500" /> 选题库 ({topics.length})
        </h2>
        {topicsLoading ? (
          <div className="text-sm text-gray-400 py-4 text-center">加载中...</div>
        ) : (
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {topics.slice(0, 10).map((t) => (
              <div key={t.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                <div>
                  <div className="text-sm font-medium">{t.game_name}</div>
                  <div className="text-xs text-gray-400 mt-0.5">
                    {TYPE_LABELS[t.topic_type] || t.topic_type} · {t.source_type} · 热度 {t.hot_score.toFixed(1)}
                  </div>
                </div>
                <button
                  onClick={() => handleGenerate(t.id)}
                  disabled={generateMutation.isPending || accounts.length === 0}
                  className="px-3 py-1.5 text-xs bg-[var(--color-primary)] text-white rounded-lg hover:opacity-90 disabled:opacity-50"
                >
                  生成笔记
                </button>
              </div>
            ))}
            {topics.length === 0 && (
              <div className="text-sm text-gray-400 py-4 text-center">
                暂无选题，点击"更新选题"获取最新游戏热点
              </div>
            )}
          </div>
        )}
      </div>

      {/* Review Queue */}
      {reviewQueue.length > 0 && (
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <h2 className="font-semibold mb-4 flex items-center gap-2">
            <Clock className="w-5 h-5 text-amber-500" /> 待审核队列 ({reviewQueue.length})
          </h2>
          <div className="space-y-2">
            {reviewQueue.map((p) => (
              <div key={p.id} className="flex items-center justify-between p-3 bg-amber-50 rounded-lg">
                <div>
                  <div className="text-sm font-medium">{p.title}</div>
                  <div className="text-xs text-gray-400 mt-0.5">
                    {p.game_name} · {TYPE_LABELS[p.topic_type || ""] || p.topic_type}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button className="p-2 text-green-600 hover:bg-green-100 rounded-lg" title="通过">
                    <CheckCircle className="w-4 h-4" />
                  </button>
                  <button className="p-2 text-red-600 hover:bg-red-100 rounded-lg" title="驳回">
                    <XCircle className="w-4 h-4" />
                  </button>
                  <button onClick={() => setViewPost(p)} className="p-2 text-blue-600 hover:bg-blue-100 rounded-lg" title="查看">
                    <Eye className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* All Posts */}
      <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
        <h2 className="font-semibold mb-4">全部笔记 ({posts.length})</h2>
        {postsLoading ? (
          <div className="text-sm text-gray-400 py-8 text-center">加载中...</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-gray-500">
                  <th className="pb-2 font-medium">标题</th>
                  <th className="pb-2 font-medium">游戏</th>
                  <th className="pb-2 font-medium">类型</th>
                  <th className="pb-2 font-medium">状态</th>
                  <th className="pb-2 font-medium">质量分</th>
                  <th className="pb-2 font-medium">操作</th>
                </tr>
              </thead>
              <tbody>
                {posts.map((p) => (
                  <tr key={p.id} className="border-b last:border-0 hover:bg-gray-50">
                    <td className="py-2.5 font-medium max-w-60 truncate">{p.title}</td>
                    <td className="py-2.5 text-gray-500">{p.game_name || "-"}</td>
                    <td className="py-2.5 text-gray-500 text-xs">
                      {TYPE_LABELS[p.topic_type || ""] || "-"}
                    </td>
                    <td className="py-2.5">{statusBadge(p.publish_status)}</td>
                    <td className="py-2.5">
                      {p.quality_score ? (
                        <span className={p.quality_score >= 7 ? "text-green-600" : "text-amber-600"}>
                          {p.quality_score}/10
                        </span>
                      ) : "-"}
                    </td>
                    <td className="py-2.5 flex gap-1">
                      <button
                        onClick={() => setViewPost(p)}
                        className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded"
                        title="查看"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => handleDelete(p.id)}
                        className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded"
                        title="删除"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
                {posts.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-gray-400">
                      暂无笔记，从选题库生成第一篇内容吧
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Post Detail Modal */}
      {viewPost && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50" onClick={() => setViewPost(null)}>
          <div className="bg-white rounded-xl p-6 max-w-2xl w-full max-h-[80vh] overflow-y-auto m-4" onClick={e => e.stopPropagation()}>
            <div className="flex items-start justify-between mb-4">
              <div>
                <h2 className="text-lg font-bold">{viewPost.title}</h2>
                <div className="flex gap-2 mt-1">
                  {statusBadge(viewPost.publish_status)}
                  {viewPost.game_name && (
                    <span className="text-xs text-gray-400">{viewPost.game_name}</span>
                  )}
                </div>
              </div>
              <button onClick={() => setViewPost(null)} className="p-1 hover:bg-gray-100 rounded">
                <XCircle className="w-5 h-5 text-gray-400" />
              </button>
            </div>
            <div className="prose prose-sm max-w-none whitespace-pre-wrap text-sm leading-relaxed">
              {viewPost.content}
            </div>
            {viewPost.tags && viewPost.tags.length > 0 && (
              <div className="flex flex-wrap gap-1 mt-4 pt-4 border-t">
                {viewPost.tags.map((t, i) => (
                  <span key={i} className="px-2 py-0.5 bg-gray-100 text-gray-500 rounded text-xs">#{t}</span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

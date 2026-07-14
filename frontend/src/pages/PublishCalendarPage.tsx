import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Clock, Send, Calendar } from "lucide-react";
import apiClient from "../api/client";

interface ScheduledPost {
  id: string;
  title: string;
  game_name?: string;
  publish_status: string;
  scheduled_time: string | null;
  published_time: string | null;
  account_id: string;
  tag?: string;
}

export default function PublishCalendarPage() {
  const queryClient = useQueryClient();
  const [selectedDate, setSelectedDate] = useState("");

  // Fetch scheduled/approved posts
  const { data: postsData, isLoading } = useQuery({
    queryKey: ["posts", "scheduled"],
    queryFn: () =>
      apiClient.get("/posts?status=scheduled&limit=50").then(r => r.data),
  });

  // Fetch published posts
  const { data: publishedData } = useQuery({
    queryKey: ["posts", "published"],
    queryFn: () =>
      apiClient.get("/posts?status=published&limit=30").then(r => r.data),
  });

  // Fetch accounts for display names
  const { data: accountsData } = useQuery({
    queryKey: ["accounts"],
    queryFn: () => apiClient.get("/accounts").then(r => r.data),
  });

  // Trigger publish
  const triggerPublish = useMutation({
    mutationFn: () =>
      apiClient.post("/automation/trigger", { task_name: "publish" }),
    onSuccess: () => {
      setTimeout(() => {
        queryClient.invalidateQueries({ queryKey: ["posts"] });
      }, 2000);
    },
  });

  const accounts = accountsData?.accounts || [];
  const scheduledPosts: ScheduledPost[] = postsData?.posts || [];
  const publishedPosts: ScheduledPost[] = publishedData?.posts || [];

  const accountMap = Object.fromEntries(
    accounts.map((a: any) => [a.id, a.nickname])
  );

  // Build calendar data
  const today = new Date();
  const year = today.getFullYear();
  const month = today.getMonth() + 1;
  const daysInMonth = new Date(year, month, 0).getDate();

  const postsByDate: Record<string, ScheduledPost[]> = {};
  for (const post of scheduledPosts) {
    if (post.scheduled_time) {
      const dateKey = post.scheduled_time.slice(0, 10);
      if (!postsByDate[dateKey]) postsByDate[dateKey] = [];
      postsByDate[dateKey].push(post);
    }
  }

  // Also add published posts to calendar
  for (const post of publishedPosts) {
    if (post.published_time) {
      const dateKey = post.published_time.slice(0, 10);
      if (!postsByDate[dateKey]) postsByDate[dateKey] = [];
      postsByDate[dateKey].push(post);
    }
  }

  const selectedPosts = selectedDate ? (postsByDate[selectedDate] || []) : [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">发布日历</h1>
        <div className="flex items-center gap-3">
          <button className="p-2 hover:bg-gray-100 rounded-lg">
            <ChevronLeft className="w-5 h-5" />
          </button>
          <span className="font-semibold">
            {year}年{month}月
          </span>
          <button className="p-2 hover:bg-gray-100 rounded-lg">
            <ChevronRight className="w-5 h-5" />
          </button>
          <button
            onClick={() => triggerPublish.mutate()}
            disabled={triggerPublish.isPending}
            className="flex items-center gap-2 px-4 py-2 bg-[var(--color-primary)] text-white rounded-lg text-sm hover:opacity-90 disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            {triggerPublish.isPending ? "发布中..." : "立即发布到期笔记"}
          </button>
        </div>
      </div>

      {/* Calendar grid */}
      <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
        {isLoading ? (
          <div className="text-center py-8 text-gray-400">加载中...</div>
        ) : (
          <div className="grid grid-cols-7 gap-1 text-center text-sm">
            {["一", "二", "三", "四", "五", "六", "日"].map((d) => (
              <div key={d} className="py-2 text-gray-400 font-medium">{d}</div>
            ))}
            {/* Offset for first day of month */}
            {Array.from({
              length: (new Date(year, month - 1, 1).getDay() + 6) % 7,
            }).map((_, i) => (
              <div key={`empty-${i}`} />
            ))}
            {Array.from({ length: daysInMonth }, (_, i) => i + 1).map((day) => {
              const dateKey = `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
              const hasPost = postsByDate[dateKey]?.length > 0;
              const isToday = dateKey === today.toISOString().slice(0, 10);
              const isSelected = dateKey === selectedDate;

              return (
                <button
                  key={day}
                  onClick={() => setSelectedDate(isSelected ? "" : dateKey)}
                  className={`py-2 rounded-lg text-sm transition-colors relative ${
                    isToday
                      ? "bg-[var(--color-primary)] text-white"
                      : isSelected
                      ? "bg-blue-100 text-blue-700"
                      : hasPost
                      ? "bg-blue-50 text-blue-700 hover:bg-blue-100"
                      : "hover:bg-gray-50 text-gray-700"
                  }`}
                >
                  {day}
                  {hasPost && (
                    <div
                      className={`mx-auto mt-0.5 w-1.5 h-1.5 rounded-full ${
                        isToday ? "bg-white" : "bg-blue-500"
                      }`}
                    />
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Selected Date Posts */}
      {selectedDate && (
        <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
          <h2 className="font-semibold mb-4 flex items-center gap-2">
            <Calendar className="w-5 h-5" />
            {selectedDate} ({selectedPosts.length} 篇笔记)
          </h2>
          {selectedPosts.length === 0 ? (
            <div className="text-sm text-gray-400 py-4 text-center">当天暂无笔记</div>
          ) : (
            <div className="space-y-3">
              {selectedPosts.map((post) => (
                <div
                  key={post.id}
                  className="flex items-center gap-4 p-3 hover:bg-gray-50 rounded-lg transition-colors"
                >
                  <div className="text-center min-w-16">
                    <div className="flex items-center gap-1 text-sm font-medium">
                      <Clock className="w-3 h-3" />
                      {post.scheduled_time
                        ? new Date(post.scheduled_time).toLocaleTimeString("zh-CN", {
                            hour: "2-digit",
                            minute: "2-digit",
                          })
                        : post.published_time
                        ? new Date(post.published_time).toLocaleTimeString("zh-CN", {
                            hour: "2-digit",
                            minute: "2-digit",
                          })
                        : "--:--"}
                    </div>
                  </div>
                  <div className="flex-1">
                    <div className="text-sm font-medium">{post.title}</div>
                    <div className="text-xs text-gray-400 mt-0.5">
                      {accountMap[post.account_id] || "未知账号"}
                      {post.game_name && ` · ${post.game_name}`}
                    </div>
                  </div>
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full ${
                      post.publish_status === "published"
                        ? "bg-teal-100 text-teal-600"
                        : post.publish_status === "scheduled"
                        ? "bg-purple-100 text-purple-600"
                        : "bg-gray-100 text-gray-600"
                    }`}
                  >
                    {post.publish_status === "published"
                      ? "已发布"
                      : post.publish_status === "scheduled"
                      ? "已排期"
                      : post.publish_status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Upcoming Schedule Summary */}
      <div className="bg-white rounded-xl p-5 shadow-sm border border-gray-100">
        <h2 className="font-semibold mb-4">即将发布 ({scheduledPosts.length})</h2>
        {scheduledPosts.length === 0 ? (
          <div className="text-sm text-gray-400 py-4 text-center">
            暂无排期笔记。在内容中心审核通过后会自动排期
          </div>
        ) : (
          <div className="space-y-3 max-h-80 overflow-y-auto">
            {scheduledPosts.slice(0, 10).map((post) => (
              <div
                key={post.id}
                className="flex items-center gap-4 p-3 hover:bg-gray-50 rounded-lg transition-colors"
              >
                <div className="text-center min-w-16">
                  <div className="text-xs text-gray-400">
                    {post.scheduled_time
                      ? new Date(post.scheduled_time).toLocaleDateString("zh-CN", {
                          month: "short",
                          day: "numeric",
                        })
                      : "待排期"}
                  </div>
                  <div className="flex items-center gap-1 text-sm font-medium">
                    <Clock className="w-3 h-3" />
                    {post.scheduled_time
                      ? new Date(post.scheduled_time).toLocaleTimeString("zh-CN", {
                          hour: "2-digit",
                          minute: "2-digit",
                        })
                      : "--:--"}
                  </div>
                </div>
                <div className="flex-1">
                  <div className="text-sm font-medium truncate max-w-60">
                    {post.title}
                  </div>
                  <div className="text-xs text-gray-400 mt-0.5">
                    {accountMap[post.account_id] || "未知账号"}
                    {post.game_name && ` · ${post.game_name}`}
                  </div>
                </div>
                <span className="text-xs px-2 py-0.5 rounded-full bg-purple-100 text-purple-600">
                  已排期
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

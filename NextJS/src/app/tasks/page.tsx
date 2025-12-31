"use client";

import { useSession } from "next-auth/react";
import { useEffect, useState } from "react";

interface Task {
    id: number;
    title: string;
    description?: string;
    due_date?: string;
    priority: "low" | "medium" | "high";
    status: "pending" | "pending_acceptance" | "in_progress" | "completed";
    tags?: string[];
    assigned_to?: string;
    assigned_by?: string;
    created_at?: string;
}

const priorityColors = {
    low: "bg-green-500/20 text-green-400 border-green-500/30",
    medium: "bg-yellow-500/20 text-yellow-400 border-yellow-500/30",
    high: "bg-red-500/20 text-red-400 border-red-500/30",
};

const statusColors = {
    pending: "bg-gray-500/20 text-gray-400",
    pending_acceptance: "bg-orange-500/20 text-orange-400",
    in_progress: "bg-blue-500/20 text-blue-400",
    completed: "bg-green-500/20 text-green-400",
};

const statusLabels = {
    pending: "Chờ xử lý",
    pending_acceptance: "Chờ xác nhận",
    in_progress: "Đang thực hiện",
    completed: "Hoàn thành",
};

export default function TasksPage() {
    const { data: session } = useSession();
    const [tasks, setTasks] = useState<Task[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [filter, setFilter] = useState<string>("all");

    const fetchTasks = async () => {
        try {
            const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:9001";
            const response = await fetch(`${apiUrl}/api/filter-user-tasks`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    selected_emails: [session?.user?.email],
                    current_user_email: session?.user?.email,
                }),
            });

            if (response.ok) {
                const data = await response.json();
                setTasks(data.tasks || []);
            }
        } catch (error) {
            console.error("Error fetching tasks:", error);
        } finally {
            setIsLoading(false);
        }
    };

    useEffect(() => {
        if (session?.user?.email) {
            fetchTasks();
        }
    }, [session?.user?.email]);

    const handleCompleteTask = async (taskId: number) => {
        try {
            const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:9001";
            const response = await fetch(`${apiUrl}/api/complete-task`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    task_id: taskId,
                    user_email: session?.user?.email,
                }),
            });

            if (response.ok) {
                fetchTasks();
            }
        } catch (error) {
            console.error("Error completing task:", error);
        }
    };

    const handleAcknowledgeTask = async (taskId: number) => {
        try {
            const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:9001";
            const response = await fetch(`${apiUrl}/api/acknowledge-task`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    task_id: taskId,
                    user_email: session?.user?.email,
                }),
            });

            if (response.ok) {
                fetchTasks();
            }
        } catch (error) {
            console.error("Error acknowledging task:", error);
        }
    };

    const filteredTasks = tasks.filter((task) => {
        if (filter === "all") return true;
        if (filter === "uncompleted") return task.status !== "completed";
        return task.status === filter;
    });

    return (
        <div className="min-h-screen bg-gradient-to-b from-gray-900 to-gray-800">
            {/* Header */}
            <header className="flex items-center justify-between px-6 py-4 border-b border-gray-700/50 backdrop-blur-xl bg-gray-900/50">
                <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-green-500 to-teal-600 flex items-center justify-center">
                        <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
                        </svg>
                    </div>
                    <div>
                        <h1 className="text-lg font-semibold text-white">Công việc</h1>
                        <p className="text-xs text-gray-400">{filteredTasks.length} công việc</p>
                    </div>
                </div>
                <a
                    href="/chat"
                    className="px-4 py-2 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-300 text-sm transition-colors"
                >
                    💬 Chat
                </a>
            </header>

            {/* Filters */}
            <div className="px-6 py-4 flex gap-2 flex-wrap">
                {[
                    { value: "all", label: "Tất cả" },
                    { value: "uncompleted", label: "Chưa xong" },
                    { value: "pending_acceptance", label: "Chờ xác nhận" },
                    { value: "in_progress", label: "Đang làm" },
                    { value: "completed", label: "Đã xong" },
                ].map((f) => (
                    <button
                        key={f.value}
                        onClick={() => setFilter(f.value)}
                        className={`px-4 py-2 rounded-lg text-sm transition-colors ${filter === f.value
                                ? "bg-indigo-500 text-white"
                                : "bg-gray-800 text-gray-400 hover:bg-gray-700"
                            }`}
                    >
                        {f.label}
                    </button>
                ))}
            </div>

            {/* Task List */}
            <div className="px-6 py-4">
                {isLoading ? (
                    <div className="flex items-center justify-center py-12">
                        <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-indigo-400"></div>
                    </div>
                ) : filteredTasks.length === 0 ? (
                    <div className="text-center py-12">
                        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gray-800 mb-4">
                            <svg className="w-8 h-8 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                            </svg>
                        </div>
                        <p className="text-gray-400">Không có công việc nào</p>
                    </div>
                ) : (
                    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                        {filteredTasks.map((task) => (
                            <div
                                key={task.id}
                                className="bg-gray-800 rounded-2xl p-5 border border-gray-700/50 hover:border-gray-600/50 transition-colors"
                            >
                                {/* Header */}
                                <div className="flex items-start justify-between mb-3">
                                    <h3 className="font-semibold text-white line-clamp-2">{task.title}</h3>
                                    <span className={`px-2 py-1 rounded-lg text-xs ${priorityColors[task.priority]} border`}>
                                        {task.priority === "high" ? "Cao" : task.priority === "medium" ? "TB" : "Thấp"}
                                    </span>
                                </div>

                                {/* Description */}
                                {task.description && (
                                    <p className="text-gray-400 text-sm mb-3 line-clamp-2">{task.description}</p>
                                )}

                                {/* Meta */}
                                <div className="flex flex-wrap gap-2 mb-4">
                                    <span className={`px-2 py-1 rounded-lg text-xs ${statusColors[task.status]}`}>
                                        {statusLabels[task.status]}
                                    </span>
                                    {task.due_date && (
                                        <span className="px-2 py-1 rounded-lg text-xs bg-gray-700 text-gray-300">
                                            📅 {task.due_date}
                                        </span>
                                    )}
                                </div>

                                {/* Actions */}
                                <div className="flex gap-2">
                                    {task.status === "pending_acceptance" && (
                                        <button
                                            onClick={() => handleAcknowledgeTask(task.id)}
                                            className="flex-1 px-3 py-2 rounded-lg bg-orange-500/20 text-orange-400 hover:bg-orange-500/30 text-sm transition-colors"
                                        >
                                            ✓ Xác nhận
                                        </button>
                                    )}
                                    {task.status !== "completed" && task.status !== "pending_acceptance" && (
                                        <button
                                            onClick={() => handleCompleteTask(task.id)}
                                            className="flex-1 px-3 py-2 rounded-lg bg-green-500/20 text-green-400 hover:bg-green-500/30 text-sm transition-colors"
                                        >
                                            ✓ Hoàn thành
                                        </button>
                                    )}
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

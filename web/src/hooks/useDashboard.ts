import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';

// Types for API responses
export interface DashboardSummary {
  github_configured: boolean;
  github_user: string | null;
  github_last4: string | null;
  next_run_at: string | null;
  last_run: {
    id: string;
    success: boolean;
    timestamp: string;
    files_processed: number;
    total_size_mb: number;
  } | null;
  daemon_online: boolean;
}

export interface TriggerBackupResult {
  success: boolean;
  message: string;
  run_id: string;
}

// Query Keys
export const dashboardKeys = {
  all: ['dashboard'] as const,
  summary: () => [...dashboardKeys.all, 'summary'] as const,
};

// Dashboard Summary Query
export function useDashboardSummary() {
  return useQuery({
    queryKey: dashboardKeys.summary(),
    queryFn: () => apiClient.getDashboardSummary(),
    staleTime: 30 * 1000, // 30 seconds
    refetchInterval: 60 * 1000, // Refetch every minute
  });
}

// Trigger Backup Mutation
export function useTriggerBackup() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: () => apiClient.triggerBackup(),
    onSuccess: () => {
      // Invalidate dashboard data to refresh the UI
      queryClient.invalidateQueries({ queryKey: dashboardKeys.all });
    },
  });
}
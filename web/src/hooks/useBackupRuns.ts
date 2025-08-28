import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';

export const backupRunsKeys = {
  all: ['backupRuns'] as const,
  lists: () => [...backupRunsKeys.all, 'list'] as const,
  list: (page: number, limit: number) => [...backupRunsKeys.lists(), page, limit] as const,
  details: () => [...backupRunsKeys.all, 'details'] as const,
  detail: (id: string) => [...backupRunsKeys.details(), id] as const,
  active: () => [...backupRunsKeys.all, 'active'] as const,
};

export function useBackupRuns(page = 1, limit = 20) {
  return useQuery({
    queryKey: backupRunsKeys.list(page, limit),
    queryFn: () => apiClient.getBackupRuns(page, limit),
    staleTime: 30 * 1000, // 30 seconds
    refetchInterval: (data) => {
      // If any runs are in 'running' status, poll more frequently
      const hasRunningRuns = data?.data?.runs?.some(run => run.status === 'running');
      return hasRunningRuns ? 5 * 1000 : 60 * 1000; // 5 seconds if running, 1 minute otherwise
    },
  });
}

export function useBackupRunDetails(runId: string, enabled = true) {
  return useQuery({
    queryKey: backupRunsKeys.detail(runId),
    queryFn: () => apiClient.getBackupRunDetails(runId),
    enabled: !!runId && enabled,
    staleTime: 60 * 1000, // 1 minute
    refetchInterval: (data) => {
      // If run is in 'running' status, poll more frequently for status updates
      const isRunning = data?.data?.status === 'running';
      return isRunning ? 3 * 1000 : false; // 3 seconds if running, no interval otherwise
    },
  });
}

export function useActiveBackup() {
  return useQuery({
    queryKey: backupRunsKeys.active(),
    queryFn: () => apiClient.getActiveBackup(),
    refetchInterval: 5 * 1000, // Check every 5 seconds
    staleTime: 0, // Always considered stale for real-time updates
  });
}

export function useCancelBackupRun() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (runId: string) => apiClient.cancelBackupRun(runId),
    onSuccess: (data) => {
      // Invalidate and refetch active backup status
      queryClient.invalidateQueries({ queryKey: backupRunsKeys.active() });
      
      // Invalidate runs list to reflect updated status
      queryClient.invalidateQueries({ queryKey: backupRunsKeys.lists() });
      
      // If run was actually cancelled, invalidate run details
      if (data.data.was_running) {
        queryClient.invalidateQueries({ queryKey: backupRunsKeys.detail(data.data.run_id) });
      }
    },
  });
}
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';

export interface ScheduleConfig {
  enabled: boolean;
  cron: string | null;
  timezone: string;
  jitter_sec: number;
  misfire_policy: string;
  misfire_grace_time: number;
  max_instances: number;
  next_run_time: string | null;
  last_run_time: string | null;
  effective_cron: string | null;
  source: string;
  daemon_status: {
    online: boolean;
    pid: number | null;
  };
}

export interface ScheduleUpdateConfig {
  enabled: boolean;
  cron?: string | null;
  timezone?: string;
  jitter_sec?: number;
  misfire_policy?: string;
  misfire_grace_time?: number;
  max_instances?: number;
}

export interface ScheduleValidationResult {
  success: boolean;
  message: string;
  data: {
    valid: boolean;
    cron?: string;
    timezone?: string;
    next_runs?: string[];
    error?: string;
    similar_timezones?: string[];
  };
}

// Query Keys
export const scheduleKeys = {
  all: ['schedule'] as const,
  config: () => [...scheduleKeys.all, 'config'] as const,
};

// Get Schedule Configuration
export function useScheduleConfig() {
  return useQuery({
    queryKey: scheduleKeys.config(),
    queryFn: () => apiClient.getScheduleConfig(),
    staleTime: 30 * 1000, // 30 seconds
    refetchInterval: 60 * 1000, // Refetch every minute
  });
}

// Validate Schedule Configuration
export function useValidateSchedule() {
  return useMutation({
    mutationFn: ({ cron, timezone }: { cron: string; timezone?: string }) =>
      apiClient.validateScheduleConfig(cron, timezone),
  });
}

// Update Schedule Configuration
export function useUpdateSchedule() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (config: ScheduleUpdateConfig) =>
      apiClient.updateScheduleConfig(config),
    onSuccess: () => {
      // Invalidate schedule data to refresh the UI
      queryClient.invalidateQueries({ queryKey: scheduleKeys.all });
    },
  });
}
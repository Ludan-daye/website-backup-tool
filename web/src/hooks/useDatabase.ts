import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';

export const databaseKeys = {
  all: ['database'] as const,
  config: () => [...databaseKeys.all, 'config'] as const,
  validation: () => [...databaseKeys.all, 'validation'] as const,
  test: (name?: string) => [...databaseKeys.all, 'test', name || 'all'] as const,
  dump: (name?: string) => [...databaseKeys.all, 'dump', name || 'all'] as const,
};

export function useDatabaseConfig() {
  return useQuery({
    queryKey: databaseKeys.config(),
    queryFn: () => apiClient.getDatabaseConfig(),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useDatabaseValidation() {
  return useQuery({
    queryKey: databaseKeys.validation(),
    queryFn: () => apiClient.validateDatabaseConfig(),
    staleTime: 30 * 1000, // 30 seconds
  });
}

export function useTestDatabaseConnections() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (name?: string) => apiClient.testDatabaseConnections(name),
    onSuccess: () => {
      // Invalidate validation cache since connection test may reveal new issues
      queryClient.invalidateQueries({ queryKey: databaseKeys.validation() });
    },
  });
}

export function useDumpDatabases() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (name?: string) => apiClient.dumpDatabases(name),
    onSuccess: () => {
      // Optionally invalidate related queries if needed
      queryClient.invalidateQueries({ queryKey: databaseKeys.validation() });
    },
  });
}

// Helper hook to check if database backup is enabled
export function useDatabaseStatus() {
  const { data: config, isLoading, error } = useDatabaseConfig();
  
  return {
    isEnabled: config?.data.enabled ?? false,
    hasItems: (config?.data.items?.length ?? 0) > 0,
    itemCount: config?.data.items?.length ?? 0,
    isLoading,
    error,
    config: config?.data
  };
}
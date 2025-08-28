import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';

// Query Keys
export const systemKeys = {
  all: ['system'] as const,
  status: () => [...systemKeys.all, 'status'] as const,
  health: () => [...systemKeys.all, 'health'] as const,
};

// System Status Query
export function useSystemStatus() {
  return useQuery({
    queryKey: systemKeys.status(),
    queryFn: () => apiClient.getSystemStatus(),
    staleTime: 30 * 1000, // 30 seconds
    refetchInterval: 60 * 1000, // Refetch every minute
  });
}

// Health Check Query
export function useHealthCheck() {
  return useQuery({
    queryKey: systemKeys.health(),
    queryFn: () => apiClient.healthCheck(),
    staleTime: 10 * 1000, // 10 seconds
    refetchInterval: 30 * 1000, // Refetch every 30 seconds
    retry: 3,
  });
}
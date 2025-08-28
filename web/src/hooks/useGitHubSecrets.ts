import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';

// Types for API responses
export interface GitHubTokenStatus {
  configured: boolean;
  last4: string | null;
  updated_at: string | null;
  scopes: string[];
  repo_access: boolean;
  user: string | null;
}

export interface GitHubTestResult {
  success: boolean;
  message: string;
  data?: {
    user: string;
    scopes: string[];
    repo_access: boolean;
  };
}

export interface GitHubSaveResult {
  success: boolean;
  message: string;
  data: {
    user: string;
    scopes: string[];
    repo_access: boolean;
    last4: string;
    updated_at: string;
  };
}

// Query Keys
export const gitHubSecretsKeys = {
  all: ['github-secrets'] as const,
  status: () => [...gitHubSecretsKeys.all, 'status'] as const,
};

// GitHub Token Status Query
export function useGitHubTokenStatus() {
  return useQuery({
    queryKey: gitHubSecretsKeys.status(),
    queryFn: () => apiClient.getGitHubTokenStatus(),
    staleTime: 2 * 60 * 1000, // 2 minutes
    refetchInterval: 30 * 1000, // Refetch every 30 seconds
  });
}

// Test GitHub Token Mutation
export function useTestGitHubToken() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (token: string) => apiClient.testGitHubToken(token),
    onSuccess: () => {
      // Invalidate status query to refresh the UI
      queryClient.invalidateQueries({ queryKey: gitHubSecretsKeys.status() });
    },
  });
}

// Save GitHub Token Mutation
export function useSaveGitHubToken() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (token: string) => apiClient.saveGitHubToken(token),
    onSuccess: () => {
      // Invalidate status query to refresh the UI
      queryClient.invalidateQueries({ queryKey: gitHubSecretsKeys.status() });
    },
  });
}
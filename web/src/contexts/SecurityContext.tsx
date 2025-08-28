import { createContext, useContext, type ReactNode } from 'react';
import { env } from '@/lib/env';

interface SecurityContextType {
  hasAdminToken: boolean;
  isSecureConnection: boolean;
  isDevelopment: boolean;
  appVersion: string;
}

const SecurityContext = createContext<SecurityContextType | undefined>(undefined);

interface SecurityProviderProps {
  children: ReactNode;
}

export function SecurityProvider({ children }: SecurityProviderProps) {
  const securityState: SecurityContextType = {
    hasAdminToken: !!env.ADMIN_TOKEN,
    isSecureConnection: env.ENABLE_HTTPS || window.location.protocol === 'https:',
    isDevelopment: import.meta.env.DEV,
    appVersion: env.APP_VERSION,
  };

  return (
    <SecurityContext.Provider value={securityState}>
      {children}
    </SecurityContext.Provider>
  );
}

export function useSecurity() {
  const context = useContext(SecurityContext);
  if (context === undefined) {
    throw new Error('useSecurity must be used within a SecurityProvider');
  }
  return context;
}

// Security utility hooks
export function useRequireAdminToken() {
  const { hasAdminToken } = useSecurity();
  return hasAdminToken;
}

export function useSecurityWarnings(): string[] {
  const { hasAdminToken, isSecureConnection, isDevelopment } = useSecurity();
  const warnings: string[] = [];

  if (!hasAdminToken) {
    warnings.push('管理员令牌未配置，部分功能可能不可用');
  }

  if (!isSecureConnection && !isDevelopment) {
    warnings.push('建议使用 HTTPS 连接以确保数据传输安全');
  }

  return warnings;
}
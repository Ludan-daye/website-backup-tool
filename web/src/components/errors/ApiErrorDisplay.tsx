import { AlertCircle, RefreshCw } from 'lucide-react';
import { ApiError } from '@/lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';

interface ApiErrorDisplayProps {
  error: ApiError | Error;
  onRetry?: () => void;
  title?: string;
  compact?: boolean;
}

export function ApiErrorDisplay({ 
  error, 
  onRetry, 
  title = "请求失败", 
  compact = false 
}: ApiErrorDisplayProps) {
  const isApiError = error instanceof ApiError;
  
  const getErrorMessage = () => {
    if (isApiError) {
      switch (error.status) {
        case 401:
          return '身份验证失败，请检查管理员令牌配置';
        case 403:
          return '权限不足，无法访问此资源';
        case 404:
          return '请求的资源不存在';
        case 500:
          return '服务器内部错误，请稍后重试';
        case 503:
          return '服务暂时不可用，请稍后重试';
        default:
          return error.message || '未知错误';
      }
    }
    return error.message || '网络连接失败';
  };

  const getErrorDetails = () => {
    if (isApiError) {
      return {
        status: error.status,
        code: error.code,
      };
    }
    return null;
  };

  if (compact) {
    return (
      <div className="flex items-center space-x-2 p-3 border border-destructive/20 bg-destructive/5 rounded-md">
        <AlertCircle className="h-4 w-4 text-destructive flex-shrink-0" />
        <p className="text-sm text-destructive flex-1">{getErrorMessage()}</p>
        {onRetry && (
          <Button variant="ghost" size="sm" onClick={onRetry}>
            <RefreshCw className="h-3 w-3" />
          </Button>
        )}
      </div>
    );
  }

  return (
    <Card className="border-destructive/20">
      <CardHeader>
        <div className="flex items-center space-x-2">
          <AlertCircle className="h-5 w-5 text-destructive" />
          <CardTitle className="text-destructive">{title}</CardTitle>
        </div>
        <CardDescription>{getErrorMessage()}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {getErrorDetails() && (
          <div className="p-3 bg-muted rounded-md">
            <div className="text-xs text-muted-foreground space-y-1">
              <div>状态码: {getErrorDetails()?.status}</div>
              {getErrorDetails()?.code && (
                <div>错误码: {getErrorDetails()?.code}</div>
              )}
            </div>
          </div>
        )}
        
        {onRetry && (
          <Button onClick={onRetry} variant="outline" className="w-full">
            <RefreshCw className="h-4 w-4 mr-2" />
            重试
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
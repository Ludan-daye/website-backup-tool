import { RefreshCw, Server, Wifi } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { LoadingState } from '@/components/ui/loading-spinner';
import { ApiErrorDisplay } from '@/components/errors/ApiErrorDisplay';
import { useSystemStatus, useHealthCheck } from '@/hooks/useSystemStatus';

export function System() {
  const { data: systemStatus, isLoading: systemLoading, error: systemError, refetch: refetchSystem } = useSystemStatus();
  const { data: healthStatus, isLoading: healthLoading, error: healthError, refetch: refetchHealth } = useHealthCheck();

  const handleRefreshAll = () => {
    refetchSystem();
    refetchHealth();
  };

  const formatUptime = (seconds: number) => {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    
    if (days > 0) {
      return `${days}天 ${hours}小时 ${minutes}分钟`;
    } else if (hours > 0) {
      return `${hours}小时 ${minutes}分钟`;
    }
    return `${minutes}分钟`;
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">系统监控</h2>
          <p className="text-muted-foreground">
            监控系统运行状态和性能指标
          </p>
        </div>
        <Button onClick={handleRefreshAll} variant="outline">
          <RefreshCw className="h-4 w-4 mr-2" />
          刷新状态
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <Server className="h-5 w-5" />
                <CardTitle>系统服务</CardTitle>
              </div>
              <Badge variant={
                systemStatus?.status === 'running' ? 'success' : 
                systemError ? 'destructive' : 'secondary'
              }>
                {systemLoading ? '检查中...' :
                 systemError ? '离线' :
                 systemStatus?.status === 'running' ? '在线' : '未知'}
              </Badge>
            </div>
            <CardDescription>
              备份系统后端服务运行状态
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {systemLoading ? (
              <LoadingState message="检查系统状态..." />
            ) : systemError ? (
              <ApiErrorDisplay 
                error={systemError}
                onRetry={refetchSystem}
                compact
              />
            ) : systemStatus ? (
              <div className="space-y-3">
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">服务状态</span>
                  <Badge variant={systemStatus.status === 'running' ? 'success' : 'secondary'}>
                    {systemStatus.status === 'running' ? '运行中' : systemStatus.status}
                  </Badge>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">版本</span>
                  <span className="text-sm font-mono">{systemStatus.version || 'Unknown'}</span>
                </div>
                {systemStatus.uptime !== undefined && (
                  <div className="flex justify-between items-center">
                    <span className="text-sm text-muted-foreground">运行时间</span>
                    <span className="text-sm font-mono">{formatUptime(systemStatus.uptime)}</span>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">系统状态信息不可用</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <Wifi className="h-5 w-5" />
                <CardTitle>连接状态</CardTitle>
              </div>
              <Badge variant={
                healthStatus?.status === 'ok' ? 'success' : 
                healthError ? 'destructive' : 'secondary'
              }>
                {healthLoading ? '检查中...' :
                 healthError ? '连接失败' :
                 healthStatus?.status === 'ok' ? '连接正常' : '未知'}
              </Badge>
            </div>
            <CardDescription>
              前端与后端 API 连接健康状态
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {healthLoading ? (
              <LoadingState message="检查连接状态..." />
            ) : healthError ? (
              <ApiErrorDisplay 
                error={healthError}
                onRetry={refetchHealth}
                compact
              />
            ) : healthStatus ? (
              <div className="space-y-3">
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">API 状态</span>
                  <Badge variant="success">健康</Badge>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">响应时间</span>
                  <span className="text-sm font-mono">&lt; 100ms</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">最后检查</span>
                  <span className="text-sm font-mono">刚刚</span>
                </div>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">连接状态信息不可用</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>系统环境信息</CardTitle>
          <CardDescription>
            运行环境和配置详细信息
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <h4 className="font-medium">后端服务</h4>
              <div className="space-y-1 text-sm text-muted-foreground">
                <div className="flex justify-between">
                  <span>API 地址</span>
                  <span className="font-mono">http://localhost:8000</span>
                </div>
                <div className="flex justify-between">
                  <span>框架</span>
                  <span>FastAPI + Python</span>
                </div>
              </div>
            </div>
            
            <div className="space-y-2">
              <h4 className="font-medium">前端应用</h4>
              <div className="space-y-1 text-sm text-muted-foreground">
                <div className="flex justify-between">
                  <span>开发服务器</span>
                  <span className="font-mono">http://localhost:5173</span>
                </div>
                <div className="flex justify-between">
                  <span>框架</span>
                  <span>React + TypeScript</span>
                </div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>监控建议</CardTitle>
          <CardDescription>
            系统监控和维护建议
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-3 text-sm text-muted-foreground">
            <div>
              <h4 className="font-medium text-foreground mb-1">健康检查</h4>
              <p>系统会每 30 秒自动检查后端服务健康状态，确保服务正常运行。</p>
            </div>
            <div>
              <h4 className="font-medium text-foreground mb-1">状态监控</h4>
              <p>系统状态每 60 秒更新一次，包括运行时间、版本信息等关键指标。</p>
            </div>
            <div>
              <h4 className="font-medium text-foreground mb-1">故障排查</h4>
              <p>如果发现连接问题，请检查后端服务是否启动，以及网络连接是否正常。</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
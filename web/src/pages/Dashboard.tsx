import { Activity, GitBranch, Server, Calendar, Database } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { StatusIndicator } from '@/components/ui/status-indicator';
import { LoadingState, LoadingSpinner } from '@/components/ui/loading-spinner';
import { ApiErrorDisplay } from '@/components/errors/ApiErrorDisplay';
import { useSystemStatus, useHealthCheck } from '@/hooks/useSystemStatus';
import { useDashboardSummary } from '@/hooks/useDashboard';
import { useDatabaseStatus } from '@/hooks/useDatabase';

export function Dashboard() {
  const { data: systemStatus, isLoading: systemLoading, error: systemError } = useSystemStatus();
  const { data: healthStatus, isLoading: healthLoading, error: healthError } = useHealthCheck();
  const { data: dashboardData, isLoading: dashboardLoading, error: dashboardError } = useDashboardSummary();
  const { isEnabled: dbEnabled, hasItems: dbHasItems, itemCount: dbItemCount, isLoading: dbLoading, error: dbError } = useDatabaseStatus();

  const formatDateTime = (isoString: string | null) => {
    if (!isoString) return null;
    return new Date(isoString).toLocaleString('zh-CN');
  };

  const getSystemStatusDisplay = () => {
    if (systemLoading || healthLoading) {
      return { text: '检查中...', color: 'text-muted-foreground' };
    }
    if (systemError || healthError) {
      return { text: '连接失败', color: 'text-red-600' };
    }
    if (healthStatus?.status === 'ok') {
      return { text: '运行中', color: 'text-green-600' };
    }
    return { text: '未知', color: 'text-muted-foreground' };
  };


  const statusDisplay = getSystemStatusDisplay();

  return (
    <div className="space-y-8">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">仪表盘</h1>
          <p className="text-muted-foreground mt-1">
            网站备份系统概览和关键指标
          </p>
        </div>
        <div className="flex space-x-2">
          {/* TODO: 实现立即备份功能 - 需要 API 端点 */}
          {/* <Button 
            onClick={handleTriggerBackup}
            disabled={triggerBackupMutation.isPending || !dashboardData?.github_configured}
            className="flex items-center space-x-2"
          >
            {triggerBackupMutation.isPending ? (
              <LoadingSpinner size="sm" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            <span>立即备份</span>
          </Button> */}
        </div>
      </div>

      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="relative">
          <div className="absolute left-0 top-4 bottom-4">
            <StatusIndicator 
              status={dashboardData?.last_run?.success ? 'success' : dashboardData?.last_run ? 'error' : 'neutral'} 
              size="lg" 
            />
          </div>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2 ml-4">
            <CardTitle className="text-xs font-medium">最后备份</CardTitle>
            <GitBranch className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent className="ml-4">
            {dashboardLoading ? (
              <LoadingSpinner size="sm" />
            ) : dashboardData?.last_run ? (
              <div>
                <div className={`text-2xl font-bold ${dashboardData.last_run.success ? 'text-green-600' : 'text-red-600'}`}>
                  {dashboardData.last_run.success ? '成功' : '失败'}
                </div>
                <p className="text-xs text-muted-foreground">
                  {formatDateTime(dashboardData.last_run.timestamp)} · {dashboardData.last_run.files_processed} 个文件
                </p>
              </div>
            ) : (
              <div>
                <div className="text-2xl font-bold text-muted-foreground">-</div>
                <p className="text-xs text-muted-foreground">暂无备份记录</p>
              </div>
            )}
          </CardContent>
        </Card>
        
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-medium">下次运行</CardTitle>
            <Calendar className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            {dashboardLoading ? (
              <LoadingSpinner size="sm" />
            ) : dashboardData?.next_run_at ? (
              <div>
                <div className="text-2xl font-bold">已计划</div>
                <p className="text-xs text-muted-foreground">
                  {formatDateTime(dashboardData.next_run_at)}
                </p>
              </div>
            ) : (
              <div>
                <div className="text-2xl font-bold text-muted-foreground">未计划</div>
                <p className="text-xs text-muted-foreground">请配置定时任务</p>
              </div>
            )}
          </CardContent>
        </Card>
        
        <Card className="relative">
          <div className="absolute left-0 top-4 bottom-4">
            <StatusIndicator 
              status={dashboardData?.daemon_online ? 'success' : 'error'} 
              size="lg" 
            />
          </div>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2 ml-4">
            <CardTitle className="text-xs font-medium">守护进程</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent className="ml-4">
            {dashboardLoading ? (
              <LoadingSpinner size="sm" />
            ) : (
              <div>
                <div className={`text-2xl font-bold ${
                  dashboardData?.daemon_online ? 'text-green-600' : 'text-red-600'
                }`}>
                  {dashboardData?.daemon_online ? '在线' : '离线'}
                </div>
                <p className="text-xs text-muted-foreground">
                  定时任务执行状态
                </p>
              </div>
            )}
          </CardContent>
        </Card>
        
        <Card className="relative">
          <div className="absolute left-0 top-4 bottom-4">
            <StatusIndicator 
              status={healthStatus?.status === 'ok' ? 'success' : systemError || healthError ? 'error' : 'neutral'} 
              size="lg" 
            />
          </div>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2 ml-4">
            <CardTitle className="text-xs font-medium">系统状态</CardTitle>
            <Server className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent className="ml-4">
            <div className={`text-2xl font-bold ${statusDisplay.color}`}>
              {statusDisplay.text}
            </div>
            <p className="text-xs text-muted-foreground">
              {systemStatus?.version ? `版本: ${systemStatus.version}` : 'API 服务状态'}
            </p>
          </CardContent>
        </Card>
      </div>

      {(systemError || healthError) && (
        <ApiErrorDisplay 
          error={systemError || healthError!}
          title="系统状态检查失败"
          compact
        />
      )}

      {dashboardError && (
        <ApiErrorDisplay 
          error={dashboardError}
          title="无法加载仪表盘数据"
          compact
        />
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-xl">系统信息</CardTitle>
            <CardDescription>
              当前系统运行状态和配置信息
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {systemLoading ? (
              <LoadingState message="加载系统信息..." />
            ) : systemStatus ? (
              <div className="space-y-2">
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">版本</span>
                  <Badge variant="outline">{systemStatus.version || 'Unknown'}</Badge>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">状态</span>
                  <Badge variant="success">运行中</Badge>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">调度器</span>
                  <Badge variant={systemStatus.scheduler.online ? 'success' : 'secondary'}>
                    {systemStatus.scheduler.online ? '在线' : '离线'}
                  </Badge>
                </div>
                {systemStatus.scheduler.next_run_at && (
                  <div className="flex justify-between items-center">
                    <span className="text-sm text-muted-foreground">下次执行</span>
                    <span className="text-xs font-mono">{formatDateTime(systemStatus.scheduler.next_run_at)}</span>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">系统信息不可用</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-xl">GitHub 配置状态</CardTitle>
            <CardDescription>
              GitHub 令牌配置和连接状态
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {dashboardLoading ? (
              <LoadingState message="检查 GitHub 配置..." />
            ) : dashboardData ? (
              <div className="space-y-2">
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">配置状态</span>
                  <Badge variant={dashboardData.github_configured ? 'success' : 'outline'}>
                    {dashboardData.github_configured ? '已配置' : '未配置'}
                  </Badge>
                </div>
                {dashboardData.github_user && (
                  <div className="flex justify-between items-center">
                    <span className="text-sm text-muted-foreground">GitHub 用户</span>
                    <span className="text-sm font-mono">{dashboardData.github_user}</span>
                  </div>
                )}
                {dashboardData.github_last4 && (
                  <div className="flex justify-between items-center">
                    <span className="text-sm text-muted-foreground">令牌</span>
                    <span className="text-sm font-mono">{dashboardData.github_last4}</span>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">GitHub 配置信息不可用</p>
            )}
          </CardContent>
        </Card>
        
        <Card className="relative">
          <div className="absolute left-0 top-4 bottom-4">
            <StatusIndicator 
              status={dbError ? 'error' : dbEnabled && dbHasItems ? 'success' : 'neutral'} 
              size="lg" 
            />
          </div>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2 ml-4">
            <CardTitle className="text-xs font-medium">数据库备份</CardTitle>
            <Database className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent className="ml-4">
            {dbLoading ? (
              <LoadingSpinner size="sm" />
            ) : dbError ? (
              <div>
                <div className="text-2xl font-bold text-red-600">错误</div>
                <p className="text-xs text-muted-foreground">无法获取配置</p>
              </div>
            ) : dbEnabled ? (
              <div>
                <div className={`text-2xl font-bold ${dbHasItems ? 'text-green-600' : 'text-yellow-600'}`}>
                  {dbHasItems ? '已配置' : '已启用'}
                </div>
                <p className="text-xs text-muted-foreground">
                  {dbHasItems ? `${dbItemCount} 个数据库` : '无数据库配置'}
                </p>
              </div>
            ) : (
              <div>
                <div className="text-2xl font-bold text-muted-foreground">未启用</div>
                <p className="text-xs text-muted-foreground">数据库备份已禁用</p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-xl">最近备份记录</CardTitle>
          <CardDescription>
            最近的备份任务执行情况
          </CardDescription>
        </CardHeader>
        <CardContent>
          {dashboardLoading ? (
            <LoadingState message="加载备份记录..." />
          ) : dashboardData?.last_run ? (
            <div className="space-y-4">
              <div className="flex items-center justify-between p-4 border rounded-lg">
                <div className="flex items-center space-x-4">
                  <div className={`w-3 h-3 rounded-full ${
                    dashboardData.last_run.success ? 'bg-green-500' : 'bg-red-500'
                  }`} />
                  <div>
                    <p className="font-medium">
                      备份任务 {dashboardData.last_run.id}
                    </p>
                    <p className="text-sm text-muted-foreground">
                      {formatDateTime(dashboardData.last_run.timestamp)}
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-sm font-medium">
                    {dashboardData.last_run.files_processed} 个文件
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {dashboardData.last_run.total_size_mb.toFixed(1)} MB
                  </p>
                </div>
              </div>
              
            </div>
          ) : (
            <div className="text-center py-8">
              <GitBranch className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
              <p className="text-muted-foreground mb-4">暂无备份记录</p>
              <p className="text-sm text-muted-foreground mb-4">
                配置定时任务或使用 CLI 工具进行备份
              </p>
              {!dashboardData?.github_configured && (
                <p className="text-sm text-yellow-600">
                  请先在密钥管理页面配置 GitHub 令牌
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
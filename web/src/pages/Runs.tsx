import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Calendar, Clock, FileText, GitBranch, AlertCircle, XCircle } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { LoadingState } from '@/components/ui/loading-spinner';
import { ApiErrorDisplay } from '@/components/errors/ApiErrorDisplay';
import { StatusIndicator } from '@/components/ui/status-indicator';
import { CancelRunButton } from '@/components/runs/CancelRunButton';
import { useBackupRuns } from '@/hooks/useBackupRuns';

export function Runs() {
  const [currentPage, setCurrentPage] = useState(1);
  const { data, isLoading, error } = useBackupRuns(currentPage, 10);

  const formatDateTime = (isoString: string) => {
    return new Date(isoString).toLocaleString('zh-CN');
  };

  const formatDuration = (seconds: number) => {
    if (seconds < 60) return `${seconds}s`;
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;
    return `${minutes}m ${remainingSeconds}s`;
  };


  const getStatusColor = (status: string) => {
    switch (status) {
      case 'success': return 'success';
      case 'error': return 'destructive';
      case 'running': return 'default';
      case 'cancelled': return 'secondary';
      default: return 'secondary';
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'success': return '成功';
      case 'error': return '失败';
      case 'running': return '进行中';
      case 'cancelled': return '已取消';
      default: return '未知';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'cancelled': return XCircle;
      default: return null;
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">备份记录</h1>
          <p className="text-muted-foreground mt-1">
            查看所有备份任务的执行历史和详细信息
          </p>
        </div>
        {data?.data && (
          <div className="text-sm text-muted-foreground">
            总计 {data.data.pagination.total} 条记录
          </div>
        )}
      </div>

      {error && (
        <ApiErrorDisplay 
          error={error}
          title="无法加载备份记录"
          compact
        />
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-xl flex items-center space-x-2">
            <GitBranch className="h-5 w-5" />
            <span>备份历史记录</span>
          </CardTitle>
          <CardDescription>
            按时间倒序显示的备份任务执行记录
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <LoadingState message="加载备份记录..." />
          ) : data?.success && data.data.runs.length > 0 ? (
            <div className="space-y-4">
              {data.data.runs.map((run) => (
                <div
                  key={run.id}
                  className="group relative"
                >
                  <Link 
                    to={`/runs/${run.id}`}
                    className="flex items-center justify-between p-4 border rounded-lg hover:bg-accent/50 transition-colors block"
                  >
                    <div className="flex items-center space-x-4 flex-1 min-w-0">
                      <StatusIndicator 
                        status={run.status === 'success' ? 'success' : run.status === 'error' ? 'error' : 'neutral'}
                        size="lg"
                      />
                      <div className="flex-1 min-w-0">
                          <div className="flex items-center space-x-2 mb-1">
                            <h3 className="font-medium text-sm truncate">{run.id}</h3>
                            <Badge variant={getStatusColor(run.status) as any}>
                              {(() => {
                                const StatusIcon = getStatusIcon(run.status);
                                return (
                                  <>
                                    {StatusIcon && <StatusIcon className="h-3 w-3" />}
                                    {getStatusText(run.status)}
                                  </>
                                );
                              })()}
                            </Badge>
                            {run.status === 'cancelled' && (
                              <span className="text-xs text-muted-foreground">
                                由管理员取消
                              </span>
                            )}
                          </div>
                          <div className="flex items-center space-x-4 text-xs text-muted-foreground">
                            <div className="flex items-center space-x-1">
                              <Calendar className="h-3 w-3" />
                              <span>{formatDateTime(run.timestamp)}</span>
                            </div>
                            <div className="flex items-center space-x-1">
                              <Clock className="h-3 w-3" />
                              <span>{formatDuration(run.duration_seconds)}</span>
                            </div>
                            <div className="flex items-center space-x-1">
                              <FileText className="h-3 w-3" />
                              <span>{run.files_processed} 个文件</span>
                            </div>
                            <div className="flex items-center space-x-1">
                              <GitBranch className="h-3 w-3" />
                              <span>{run.github_repo}/{run.branch}</span>
                            </div>
                          </div>
                          {run.error_message && (
                            <div className="mt-1 text-xs text-red-600 flex items-center space-x-1">
                              <AlertCircle className="h-3 w-3" />
                              <span>{run.error_message}</span>
                            </div>
                          )}
                        </div>
                    </div>
                    
                    <div className="flex items-center space-x-3">
                      <div className="text-right flex flex-col items-end space-y-1">
                        <span className="text-sm font-medium">{run.total_size_mb.toFixed(1)} MB</span>
                        {run.commit_hash && (
                          <span className="text-xs text-muted-foreground font-mono">
                            {run.commit_hash.slice(0, 8)}
                          </span>
                        )}
                      </div>
                    </div>
                  </Link>
                  
                  {/* Cancel button positioned absolutely to prevent navigation */}
                  {run.status === 'running' && (
                    <div className="absolute right-4 top-1/2 -translate-y-1/2 z-10">
                      <CancelRunButton 
                        runId={run.id}
                        variant="ghost"
                        size="icon"
                        showText={false}
                      />
                    </div>
                  )}
                </div>
              ))}
              
              {data.data.pagination.pages > 1 && (
                <div className="flex items-center justify-between pt-4 border-t">
                  <div className="text-sm text-muted-foreground">
                    第 {data.data.pagination.page} 页，共 {data.data.pagination.pages} 页
                  </div>
                  <div className="flex space-x-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={currentPage === 1}
                      onClick={() => setCurrentPage(currentPage - 1)}
                    >
                      上一页
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={currentPage >= data.data.pagination.pages}
                      onClick={() => setCurrentPage(currentPage + 1)}
                    >
                      下一页
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center py-12">
              <GitBranch className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
              <p className="text-lg font-medium text-muted-foreground mb-2">暂无备份记录</p>
              <p className="text-sm text-muted-foreground">
                执行第一次备份后，记录将在这里显示
              </p>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
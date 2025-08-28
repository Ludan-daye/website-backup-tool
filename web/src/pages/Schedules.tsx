import { useState, useEffect } from 'react';
import { Clock, Settings, Play, Pause, CheckCircle, AlertCircle } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { LoadingState, LoadingSpinner } from '@/components/ui/loading-spinner';
import { ApiErrorDisplay } from '@/components/errors/ApiErrorDisplay';
import { useScheduleConfig, useValidateSchedule, useUpdateSchedule } from '@/hooks/useSchedule';

export function Schedules() {
  const { data: scheduleConfig, isLoading, error } = useScheduleConfig();
  const validateMutation = useValidateSchedule();
  const updateMutation = useUpdateSchedule();
  
  const [isEditing, setIsEditing] = useState(false);
  const [formData, setFormData] = useState({
    enabled: false,
    cron: '',
    timezone: 'UTC',
  });
  const [validationResult, setValidationResult] = useState<any>(null);

  // Initialize form data when scheduleConfig loads
  useEffect(() => {
    if (scheduleConfig) {
      setFormData({
        enabled: scheduleConfig.enabled,
        cron: scheduleConfig.cron || '',
        timezone: scheduleConfig.timezone,
      });
    }
  }, [scheduleConfig]);

  const formatDateTime = (isoString: string | null) => {
    if (!isoString) return null;
    return new Date(isoString).toLocaleString('zh-CN');
  };

  const handleValidateCron = async () => {
    if (!formData.cron.trim()) return;
    
    try {
      const result = await validateMutation.mutateAsync({
        cron: formData.cron.trim(),
        timezone: formData.timezone,
      });
      setValidationResult(result);
    } catch (error) {
      setValidationResult({
        success: false,
        message: '验证失败，请检查网络连接',
        data: { valid: false, error: '网络错误' }
      });
    }
  };

  const handleSave = async () => {
    try {
      await updateMutation.mutateAsync({
        enabled: formData.enabled,
        cron: formData.cron.trim() || null,
        timezone: formData.timezone,
      });
      setIsEditing(false);
      setValidationResult(null);
    } catch (error) {
      console.error('Failed to save schedule config:', error);
    }
  };

  const handleCancel = () => {
    if (scheduleConfig) {
      setFormData({
        enabled: scheduleConfig.enabled,
        cron: scheduleConfig.cron || '',
        timezone: scheduleConfig.timezone,
      });
    }
    setIsEditing(false);
    setValidationResult(null);
  };

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">定时任务</h2>
          <p className="text-muted-foreground">
            管理自动备份任务的定时计划和触发条件
          </p>
        </div>
        <LoadingState message="加载调度配置..." />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">定时任务</h1>
          <p className="text-muted-foreground mt-1">
            管理自动备份任务的定时计划和触发条件
          </p>
        </div>
        {!isEditing && (
          <Button onClick={() => setIsEditing(true)} className="flex items-center space-x-2">
            <Settings className="h-4 w-4" />
            <span>编辑配置</span>
          </Button>
        )}
      </div>

      {error && (
        <ApiErrorDisplay 
          error={error}
          title="无法加载调度配置"
          compact
        />
      )}

      {/* 当前配置状态 */}
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-medium">调度状态</CardTitle>
            {scheduleConfig?.enabled ? (
              <Play className="h-4 w-4 text-green-600" />
            ) : (
              <Pause className="h-4 w-4 text-red-600" />
            )}
          </CardHeader>
          <CardContent>
            <div className={`text-2xl font-bold ${
              scheduleConfig?.enabled ? 'text-green-600' : 'text-red-600'
            }`}>
              {scheduleConfig?.enabled ? '已启用' : '已禁用'}
            </div>
            <p className="text-xs text-muted-foreground">
              定时备份任务状态
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-medium">Cron 表达式</CardTitle>
            <Clock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold font-mono">
              {scheduleConfig?.cron || '-'}
            </div>
            <p className="text-xs text-muted-foreground">
              定时执行表达式
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-medium">下次执行</CardTitle>
            <Clock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {scheduleConfig?.next_run_time ? '已计划' : '未计划'}
            </div>
            <p className="text-xs text-muted-foreground">
              {scheduleConfig?.next_run_time 
                ? formatDateTime(scheduleConfig.next_run_time)
                : '无计划执行时间'
              }
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-medium">守护进程</CardTitle>
            <Settings className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className={`text-2xl font-bold ${
              scheduleConfig?.daemon_status.online ? 'text-green-600' : 'text-red-600'
            }`}>
              {scheduleConfig?.daemon_status.online ? '在线' : '离线'}
            </div>
            <p className="text-xs text-muted-foreground">
              {scheduleConfig?.daemon_status.pid 
                ? `PID: ${scheduleConfig.daemon_status.pid}`
                : '守护进程状态'
              }
            </p>
          </CardContent>
        </Card>
      </div>

      {/* 配置详情 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">调度配置</CardTitle>
          <CardDescription>
            当前的定时备份调度配置详情
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!isEditing ? (
            // 显示模式
            <div className="space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-sm text-muted-foreground">启用状态</span>
                <Badge variant={scheduleConfig?.enabled ? 'success' : 'secondary'}>
                  {scheduleConfig?.enabled ? '启用' : '禁用'}
                </Badge>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-sm text-muted-foreground">Cron 表达式</span>
                <span className="text-sm font-mono">{scheduleConfig?.cron || '未设置'}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-sm text-muted-foreground">时区</span>
                <span className="text-sm">{scheduleConfig?.timezone}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-sm text-muted-foreground">配置来源</span>
                <Badge variant="outline">{scheduleConfig?.source}</Badge>
              </div>
              {scheduleConfig?.last_run_time && (
                <div className="flex justify-between items-center">
                  <span className="text-sm text-muted-foreground">上次执行</span>
                  <span className="text-sm">{formatDateTime(scheduleConfig.last_run_time)}</span>
                </div>
              )}
            </div>
          ) : (
            // 编辑模式
            <div className="space-y-4">
              <div className="flex items-center space-x-2">
                <input
                  type="checkbox"
                  id="enabled"
                  checked={formData.enabled}
                  onChange={(e) => setFormData({ ...formData, enabled: e.target.checked })}
                  className="rounded"
                />
                <label htmlFor="enabled" className="text-sm font-medium">
                  启用定时备份
                </label>
              </div>

              {formData.enabled && (
                <>
                  <div>
                    <label className="text-sm font-medium mb-2 block">
                      Cron 表达式
                    </label>
                    <div className="flex space-x-2">
                      <Input
                        placeholder="例如: 0 2 * * * (每天凌晨2点)"
                        value={formData.cron}
                        onChange={(e) => setFormData({ ...formData, cron: e.target.value })}
                        className="font-mono"
                      />
                      <Button
                        type="button"
                        variant="outline"
                        onClick={handleValidateCron}
                        disabled={validateMutation.isPending || !formData.cron.trim()}
                      >
                        {validateMutation.isPending ? (
                          <LoadingSpinner size="sm" />
                        ) : (
                          '验证'
                        )}
                      </Button>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">
                      使用 Cron 格式：分 时 日 月 周 (例如 0 2 * * * 表示每天凌晨2点)
                    </p>
                  </div>

                  <div>
                    <label className="text-sm font-medium mb-2 block">
                      时区
                    </label>
                    <Input
                      placeholder="UTC"
                      value={formData.timezone}
                      onChange={(e) => setFormData({ ...formData, timezone: e.target.value })}
                    />
                  </div>
                </>
              )}

              {/* 验证结果 */}
              {validationResult && (
                <div className={`p-3 rounded-md ${
                  validationResult.success ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'
                }`}>
                  <div className="flex items-center space-x-2">
                    {validationResult.success ? (
                      <CheckCircle className="h-4 w-4 text-green-600" />
                    ) : (
                      <AlertCircle className="h-4 w-4 text-red-600" />
                    )}
                    <span className={`text-sm font-medium ${
                      validationResult.success ? 'text-green-800' : 'text-red-800'
                    }`}>
                      {validationResult.message}
                    </span>
                  </div>
                  {validationResult.success && validationResult.data?.next_runs && (
                    <div className="mt-2">
                      <p className="text-xs text-green-700 font-medium">下5次执行时间：</p>
                      <ul className="text-xs text-green-600 mt-1 space-y-1">
                        {validationResult.data.next_runs.slice(0, 5).map((time: string, index: number) => (
                          <li key={index}>• {formatDateTime(time)}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              <div className="flex space-x-2">
                <Button
                  onClick={handleSave}
                  disabled={updateMutation.isPending}
                >
                  {updateMutation.isPending ? (
                    <>
                      <LoadingSpinner size="sm" />
                      <span>保存中...</span>
                    </>
                  ) : (
                    '保存配置'
                  )}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={handleCancel}
                >
                  取消
                </Button>
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
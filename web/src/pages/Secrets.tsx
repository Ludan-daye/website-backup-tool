import { useState } from 'react';
import { Eye, EyeOff, Key, CheckCircle2, XCircle, AlertCircle, Clock } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { LoadingSpinner } from '@/components/ui/loading-spinner';
import { ApiErrorDisplay } from '@/components/errors/ApiErrorDisplay';
import { 
  useGitHubTokenStatus, 
  useTestGitHubToken, 
  useSaveGitHubToken,
  type GitHubTestResult 
} from '@/hooks/useGitHubSecrets';

export function Secrets() {
  const [token, setToken] = useState('');
  const [showToken, setShowToken] = useState(false);
  const [testResult, setTestResult] = useState<GitHubTestResult | null>(null);

  const { data: tokenStatus, isLoading: statusLoading, error: statusError, refetch } = useGitHubTokenStatus();
  const testTokenMutation = useTestGitHubToken();
  const saveTokenMutation = useSaveGitHubToken();

  const handleTestToken = async () => {
    if (!token.trim()) return;
    
    try {
      const result = await testTokenMutation.mutateAsync(token);
      setTestResult(result);
    } catch {
      setTestResult({
        success: false,
        message: '测试失败，请检查网络连接和令牌格式'
      });
    }
  };

  const handleSaveToken = async () => {
    if (!token.trim()) return;
    
    try {
      await saveTokenMutation.mutateAsync(token);
      setToken('');
      setTestResult(null);
      refetch();
    } catch (error) {
      console.error('保存令牌失败:', error);
    }
  };

  const getStatusBadge = () => {
    if (!tokenStatus) return null;
    
    if (tokenStatus.configured && tokenStatus.repo_access) {
      return <Badge variant="success">已配置且有效</Badge>;
    } else if (tokenStatus.configured && !tokenStatus.repo_access) {
      return <Badge variant="warning">已配置但权限不足</Badge>;
    } else if (tokenStatus.configured) {
      return <Badge variant="secondary">已配置</Badge>;
    }
    return <Badge variant="outline">未配置</Badge>;
  };

  const formatDateTime = (isoString: string | null) => {
    if (!isoString) return null;
    return new Date(isoString).toLocaleString('zh-CN');
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">密钥管理</h1>
        <p className="text-muted-foreground mt-1">
          安全管理GitHub令牌和其他敏感凭据
        </p>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="flex items-center space-x-2 text-xl">
                <Key className="h-5 w-5" />
                <span>GitHub 访问令牌</span>
              </CardTitle>
              <CardDescription>
                用于自动推送备份到GitHub仓库的个人访问令牌 (PAT)
              </CardDescription>
            </div>
            {getStatusBadge()}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {statusError && (
            <ApiErrorDisplay 
              error={statusError} 
              onRetry={refetch}
              compact 
            />
          )}

          {statusLoading && (
            <div className="flex items-center space-x-2">
              <LoadingSpinner size="sm" />
              <span className="text-sm text-muted-foreground">检查令牌状态...</span>
            </div>
          )}

          {tokenStatus && (
            <div className="p-4 bg-muted/50 rounded-lg space-y-3">
              <div className="flex items-center space-x-2">
                {tokenStatus.configured && tokenStatus.repo_access ? (
                  <CheckCircle2 className="h-4 w-4 text-green-600" />
                ) : tokenStatus.configured ? (
                  <AlertCircle className="h-4 w-4 text-yellow-600" />
                ) : (
                  <XCircle className="h-4 w-4 text-muted-foreground" />
                )}
                <span className="font-medium">
                  {tokenStatus.configured ? '令牌已配置' : '令牌未配置'}
                </span>
              </div>
              
              {tokenStatus.configured && (
                <div className="grid grid-cols-2 gap-4 text-sm">
                  {tokenStatus.user && (
                    <div>
                      <span className="text-muted-foreground">GitHub 用户:</span>
                      <span className="ml-2 font-mono">{tokenStatus.user}</span>
                    </div>
                  )}
                  
                  {tokenStatus.last4 && (
                    <div>
                      <span className="text-muted-foreground">令牌:</span>
                      <span className="ml-2 font-mono">{tokenStatus.last4}</span>
                    </div>
                  )}
                  
                  {tokenStatus.scopes.length > 0 && (
                    <div className="col-span-2">
                      <span className="text-muted-foreground">权限范围:</span>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {tokenStatus.scopes.map((scope) => (
                          <Badge key={scope} variant="outline" className="text-xs">
                            {scope}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}
                  
                  {tokenStatus.updated_at && (
                    <div className="col-span-2 flex items-center space-x-2">
                      <Clock className="h-3 w-3 text-muted-foreground" />
                      <span className="text-muted-foreground">
                        最后更新: {formatDateTime(tokenStatus.updated_at)}
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="space-y-4">
            <div>
              <label className="text-sm font-medium mb-2 block">
                GitHub 个人访问令牌
              </label>
              <div className="flex space-x-2">
                <div className="relative flex-1">
                  <Input
                    type={showToken ? 'text' : 'password'}
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                    placeholder="ghp_..."
                    className="pr-10"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="absolute right-0 top-0 h-full px-3"
                    onClick={() => setShowToken(!showToken)}
                  >
                    {showToken ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </Button>
                </div>
                <Button 
                  onClick={handleTestToken}
                  disabled={!token.trim() || testTokenMutation.isPending}
                  variant="outline"
                >
                  {testTokenMutation.isPending && <LoadingSpinner size="sm" className="mr-2" />}
                  测试
                </Button>
              </div>
            </div>

            {testResult && (
              <div className={`p-3 rounded-md border ${
                testResult.success 
                  ? 'bg-green-50 text-green-800 border-green-200' 
                  : 'bg-red-50 text-red-800 border-red-200'
              }`}>
                <div className="flex items-start space-x-3">
                  {testResult.success ? (
                    <CheckCircle2 className="h-4 w-4 mt-0.5 flex-shrink-0" />
                  ) : (
                    <XCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
                  )}
                  <div className="flex-1">
                    <p className="font-medium">
                      {testResult.success ? '令牌验证成功' : '令牌验证失败'}
                    </p>
                    <p className="text-sm mt-1">{testResult.message}</p>
                    
                    {testResult.success && testResult.data && (
                      <div className="mt-2 space-y-1 text-sm">
                        <div>
                          <strong>GitHub 用户:</strong> {testResult.data.user}
                        </div>
                        <div>
                          <strong>仓库访问:</strong> {testResult.data.repo_access ? '有权限' : '无权限'}
                        </div>
                        {testResult.data.scopes.length > 0 && (
                          <div>
                            <strong>权限范围:</strong>
                            <div className="flex flex-wrap gap-1 mt-1">
                              {testResult.data.scopes.map((scope) => (
                                <Badge key={scope} variant="outline" className="text-xs">
                                  {scope}
                                </Badge>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            <div className="flex space-x-2">
              <Button 
                onClick={handleSaveToken}
                disabled={!token.trim() || saveTokenMutation.isPending || (testResult && !testResult.success)}
                className="flex-1"
              >
                {saveTokenMutation.isPending && <LoadingSpinner size="sm" className="mr-2" />}
                保存令牌
              </Button>
            </div>

            {(testTokenMutation.error || saveTokenMutation.error) && (
              <ApiErrorDisplay 
                error={testTokenMutation.error || saveTokenMutation.error!}
                compact
              />
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>使用说明</CardTitle>
        </CardHeader>
        <CardContent className="prose prose-sm max-w-none">
          <div className="space-y-3 text-sm text-muted-foreground">
            <div>
              <h4 className="font-medium text-foreground">1. 创建 GitHub Personal Access Token</h4>
              <ul className="mt-1 space-y-1 list-disc list-inside">
                <li>访问 GitHub Settings → Developer settings → Personal access tokens</li>
                <li>点击 "Generate new token" → "Generate new token (classic)"</li>
                <li>设置适当的过期时间和权限范围</li>
              </ul>
            </div>
            <div>
              <h4 className="font-medium text-foreground">2. 必要的权限范围</h4>
              <ul className="mt-1 space-y-1 list-disc list-inside">
                <li><code>repo</code> - 完整的仓库访问权限</li>
                <li><code>user:email</code> - 访问用户邮箱信息</li>
              </ul>
            </div>
            <div>
              <h4 className="font-medium text-foreground">3. 安全提示</h4>
              <ul className="mt-1 space-y-1 list-disc list-inside">
                <li>令牌将被加密存储，不会以明文形式保存</li>
                <li>建议定期更换令牌以确保安全</li>
                <li>如果令牌泄露，请立即在 GitHub 中撤销并生成新的令牌</li>
              </ul>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

export function Config() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">配置管理</h2>
        <p className="text-muted-foreground">
          管理备份系统的全局配置和参数设置
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>系统配置</CardTitle>
          <CardDescription>
            备份路径、过滤规则等基础配置
          </CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-muted-foreground">配置管理功能开发中</p>
        </CardContent>
      </Card>
    </div>
  );
}
import { Bell, Settings, AlertTriangle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useSecurityWarnings } from '@/contexts/SecurityContext';
import { env } from '@/lib/env';

export function Header() {
  const warnings = useSecurityWarnings();

  return (
    <header className="border-b border-white/20 bg-white/60 backdrop-blur-lg px-6 py-4 shadow-xl shadow-slate-200/20">
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <h1 className="text-xl font-bold bg-gradient-to-r from-slate-800 to-slate-600 bg-clip-text text-transparent">网站备份系统</h1>
          {warnings.length > 0 && (
            <div className="flex items-center space-x-1">
              <AlertTriangle className="h-4 w-4 text-yellow-600" />
              <span className="text-xs text-yellow-600">{warnings.length} 警告</span>
            </div>
          )}
        </div>
        
        <div className="flex items-center space-x-3">
          {warnings.length > 0 && (
            <Button variant="ghost" size="icon" title={warnings.join('; ')} className="hover:bg-yellow-50 hover:border-yellow-200 transition-all duration-300">
              <Bell className="h-4 w-4 text-yellow-600" />
            </Button>
          )}
          <Button variant="ghost" size="icon" className="hover:bg-slate-50 hover:border-slate-200 transition-all duration-300">
            <Settings className="h-4 w-4 text-slate-600" />
          </Button>
          <Badge variant="outline" className="text-xs bg-gradient-to-r from-blue-50 to-purple-50 border-blue-200/50 text-blue-700 hover:shadow-md transition-all duration-300">
            v{env.APP_VERSION}
          </Badge>
        </div>
      </div>
    </header>
  );
}
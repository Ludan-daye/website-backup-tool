import { NavLink } from 'react-router-dom';
import { 
  LayoutDashboard, 
  History, 
  Calendar, 
  Settings, 
  Key, 
  Monitor 
} from 'lucide-react';
import { cn } from '@/lib/utils';

const navigationGroups = [
  {
    name: '备份',
    items: [
      {
        name: '仪表盘',
        href: '/dashboard',
        icon: LayoutDashboard,
      },
      {
        name: '备份记录',
        href: '/runs',
        icon: History,
      },
      {
        name: '定时任务',
        href: '/schedules',
        icon: Calendar,
      },
    ]
  },
  {
    name: '系统',
    items: [
      {
        name: '密钥管理',
        href: '/secrets',
        icon: Key,
      },
      {
        name: '配置管理',
        href: '/config',
        icon: Settings,
      },
      {
        name: '系统监控',
        href: '/system',
        icon: Monitor,
      },
    ]
  }
];

export function Sidebar() {
  return (
    <aside className="w-64 border-r border-white/20 bg-white/60 backdrop-blur-sm">
      <nav className="p-4 space-y-6">
        {navigationGroups.map((group) => (
          <div key={group.name} className="space-y-2">
            <h3 className="px-3 text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              {group.name}
            </h3>
            <div className="space-y-1">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.name}
                    to={item.href}
                    className={({ isActive }) =>
                      cn(
                        'flex items-center space-x-3 px-3 py-2 rounded-lg text-sm font-medium transition-all duration-200',
                        isActive
                          ? 'bg-gradient-to-r from-blue-500 to-purple-600 text-white shadow-lg shadow-blue-500/25'
                          : 'text-muted-foreground hover:bg-white/80 hover:text-foreground hover:shadow-sm'
                      )
                    }
                  >
                    <Icon className="h-4 w-4" />
                    <span>{item.name}</span>
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
    </aside>
  );
}
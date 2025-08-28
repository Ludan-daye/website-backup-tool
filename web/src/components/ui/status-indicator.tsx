import { cn } from '@/lib/utils';

interface StatusIndicatorProps {
  status: 'success' | 'warning' | 'error' | 'info' | 'neutral';
  size?: 'sm' | 'md' | 'lg';
  position?: 'left' | 'inline';
}

const statusColors = {
  success: 'bg-green-500',
  warning: 'bg-yellow-500', 
  error: 'bg-red-500',
  info: 'bg-blue-500',
  neutral: 'bg-gray-400',
};

const sizes = {
  sm: 'w-1 h-4',
  md: 'w-1.5 h-6', 
  lg: 'w-2 h-8',
};

export function StatusIndicator({ 
  status, 
  size = 'md',
  position = 'left' 
}: StatusIndicatorProps) {
  if (position === 'inline') {
    return (
      <div 
        className={cn(
          'rounded-full',
          statusColors[status],
          size === 'sm' && 'w-2 h-2',
          size === 'md' && 'w-3 h-3',
          size === 'lg' && 'w-4 h-4',
        )}
      />
    );
  }
  
  return (
    <div 
      className={cn(
        'rounded-full',
        statusColors[status],
        sizes[size]
      )}
    />
  );
}
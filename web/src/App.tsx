import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactQueryDevtools } from '@tanstack/react-query-devtools';
import { Toaster } from 'sonner';
import { ErrorBoundary } from '@/components/errors/ErrorBoundary';
import { SecurityProvider } from '@/contexts/SecurityContext';
import { Layout } from '@/components/layout/Layout';
import { Dashboard } from '@/pages/Dashboard';
import { Runs } from '@/pages/Runs';
import { RunDetail } from '@/pages/runs/RunDetail';
import { Schedules } from '@/pages/Schedules';
import { Config } from '@/pages/Config';
import { Secrets } from '@/pages/Secrets';
import { System } from '@/pages/System';
import { env, validateEnvironment, logEnvironmentInfo } from '@/lib/env';

// Validate environment on app startup
validateEnvironment();
logEnvironmentInfo();

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60 * 1000,
      retry: 1,
    },
  },
});

function App() {
  return (
    <ErrorBoundary>
      <SecurityProvider>
        <QueryClientProvider client={queryClient}>
          <Router>
            <Layout>
              <Routes>
                <Route path="/" element={<Dashboard />} />
                <Route path="/dashboard" element={<Dashboard />} />
                <Route path="/runs" element={<Runs />} />
                <Route path="/runs/:runId" element={<RunDetail />} />
                <Route path="/schedules" element={<Schedules />} />
                <Route path="/config" element={<Config />} />
                <Route path="/secrets" element={<Secrets />} />
                <Route path="/system" element={<System />} />
              </Routes>
            </Layout>
          </Router>
          <Toaster position="top-right" />
          {env.ENABLE_DEVTOOLS && <ReactQueryDevtools initialIsOpen={false} />}
        </QueryClientProvider>
      </SecurityProvider>
    </ErrorBoundary>
  );
}

export default App

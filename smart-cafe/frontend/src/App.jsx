import { SessionProvider } from './hooks/useSession.jsx';
import AppRoutes from './routes/AppRoutes.jsx';

export default function App() {
  return (
    <SessionProvider>
      <AppRoutes />
    </SessionProvider>
  );
}

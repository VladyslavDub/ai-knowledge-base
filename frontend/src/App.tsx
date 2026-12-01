import type { ReactNode } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { Spinner } from "./components/ui";
import { Logo } from "./components/Logo";
import { AuthPage } from "./pages/AuthPage";
import { WorkspacesPage } from "./pages/WorkspacesPage";
import { WorkspacePage } from "./pages/WorkspacePage";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<PublicOnly><AuthPage mode="login" /></PublicOnly>} />
      <Route path="/register" element={<PublicOnly><AuthPage mode="register" /></PublicOnly>} />
      <Route path="/" element={<RequireAuth><WorkspacesPage /></RequireAuth>} />
      <Route path="/w/:workspaceId" element={<RequireAuth><WorkspacePage /></RequireAuth>} />
      <Route path="/w/:workspaceId/c/:conversationId" element={<RequireAuth><WorkspacePage /></RequireAuth>} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

function FullPageLoader() {
  return (
    <div className="page-center">
      <Spinner label="Loading your account" />
    </div>
  );
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "loading") return <FullPageLoader />;
  if (status === "anonymous") return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}

function PublicOnly({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "loading") return <FullPageLoader />;
  if (status === "authenticated") {
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from && from !== "/login" ? from : "/"} replace />;
  }
  return <>{children}</>;
}

function NotFoundPage() {
  return (
    <div className="page-center not-found">
      <Logo />
      <h1 className="not-found__title">This page doesn't exist</h1>
      <p className="not-found__text">The link may be outdated, or the workspace was removed.</p>
      <Link className="btn btn--primary btn--md" to="/">
        Go to your workspaces
      </Link>
    </div>
  );
}

import { Compass } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Button } from "../components/common/Button";
import { PageContainer } from "../components/layout/PageContainer";

export function NotFoundPage() {
  const navigate = useNavigate();

  return (
    <PageContainer>
      <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
        <div className="flex h-12 w-12 items-center justify-center rounded-full border border-line bg-card text-faint">
          <Compass className="h-5 w-5" aria-hidden="true" />
        </div>
        <p className="mt-4 font-mono text-[11px] uppercase tracking-[0.14em] text-faint">404</p>
        <h1 className="mt-1 text-[20px] font-semibold text-ink">This page is not part of the mesh</h1>
        <p className="mt-1.5 max-w-md text-[13px] leading-5 text-muted">
          The route you requested does not exist. Return to the dashboard to continue exploring your memories.
        </p>
        <div className="mt-5 flex gap-2">
          <Button variant="primary" onClick={() => navigate("/dashboard")}>
            Go to dashboard
          </Button>
          <Button variant="secondary" onClick={() => navigate("/memories")}>
            Open memory explorer
          </Button>
        </div>
      </div>
    </PageContainer>
  );
}

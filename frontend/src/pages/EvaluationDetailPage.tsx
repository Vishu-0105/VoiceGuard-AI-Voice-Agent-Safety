import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ResultView } from "../components/ResultView";
import { ErrorBanner, Loading } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";

export function EvaluationDetailPage() {
  const { id = "" } = useParams();
  const evaluation = useAsync(() => api.evaluation(id), [id]);
  return (
    <>
      <Link to="/history" className="mb-4 inline-flex items-center gap-1 text-sm text-brand"><ArrowLeft size={14} />Back to history</Link>
      <h1 className="mb-5 text-[28px] font-bold">Evaluation record</h1>
      {evaluation.loading && !evaluation.data ? <Loading /> : evaluation.error ? <ErrorBanner message={evaluation.error} onRetry={evaluation.reload} /> : evaluation.data && <ResultView result={evaluation.data} showLink={false} />}
    </>
  );
}

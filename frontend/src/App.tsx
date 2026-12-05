import { Route, Routes } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { AdversarialPage } from "./pages/AdversarialPage";
import { AnalyzePage } from "./pages/AnalyzePage";
import { BenchmarksPage } from "./pages/BenchmarksPage";
import { EvaluationDetailPage } from "./pages/EvaluationDetailPage";
import { HistoryPage } from "./pages/HistoryPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PoliciesPage } from "./pages/PoliciesPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ViolationsPage } from "./pages/ViolationsPage";
import { EmptyState } from "./components/ui";
import { ToastProvider } from "./components/Toast";

export function App() {
  return (
    <ToastProvider>
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="analyze" element={<AnalyzePage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="history/:id" element={<EvaluationDetailPage />} />
        <Route path="violations" element={<ViolationsPage />} />
        <Route path="policies" element={<PoliciesPage />} />
        <Route path="adversarial" element={<AdversarialPage />} />
        <Route path="benchmarks" element={<BenchmarksPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<EmptyState title="Page not found">Use the navigation to pick a page.</EmptyState>} />
      </Route>
    </Routes>
    </ToastProvider>
  );
}

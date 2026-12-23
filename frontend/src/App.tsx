import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { TransitionProvider } from './context/TransitionContext';
import { WorkspaceLayout } from './layouts/WorkspaceLayout';
import { BatchPage } from './pages/BatchPage';
import { ControlValvePage } from './pages/ControlValvePage';
import { LandingPage } from './pages/LandingPage';
import { LinePage } from './pages/LinePage';
import { ModulesPage } from './pages/ModulesPage';
import { PsvPage } from './pages/PsvPage';
import { PumpPage } from './pages/PumpPage';
import { ReferencePage } from './pages/ReferencePage';
import { SanitaryPage } from './pages/SanitaryPage';
import { SizingPage } from './pages/SizingPage';
import { ThicknessPage } from './pages/ThicknessPage';

export function App() {
  return (
    <BrowserRouter>
      <TransitionProvider>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/modul" element={<ModulesPage />} />
          <Route path="/app" element={<WorkspaceLayout />}>
            <Route index element={<Navigate to="/app/sizing" replace />} />
            <Route path="sizing" element={<SizingPage />} />
            <Route path="line" element={<LinePage />} />
            <Route path="pump" element={<PumpPage />} />
            <Route path="cv" element={<ControlValvePage />} />
            <Route path="psv" element={<PsvPage />} />
            <Route path="sanitary" element={<SanitaryPage />} />
            <Route path="thickness" element={<ThicknessPage />} />
            <Route path="batch" element={<BatchPage />} />
            <Route path="reference" element={<ReferencePage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </TransitionProvider>
    </BrowserRouter>
  );
}

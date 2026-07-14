import { Routes, Route, Navigate } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import OverviewPage from "./pages/OverviewPage";
import ContentCenterPage from "./pages/ContentCenterPage";
import PublishCalendarPage from "./pages/PublishCalendarPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import PersonaPage from "./pages/PersonaPage";
import AutomationSettingsPage from "./pages/AutomationSettingsPage";
import AlertsPage from "./pages/AlertsPage";

function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Navigate to="/overview" replace />} />
        <Route path="/overview" element={<OverviewPage />} />
        <Route path="/content" element={<ContentCenterPage />} />
        <Route path="/publish" element={<PublishCalendarPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/persona" element={<PersonaPage />} />
        <Route path="/automation" element={<AutomationSettingsPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
      </Route>
    </Routes>
  );
}

export default App;

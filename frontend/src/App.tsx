import { BrowserRouter, Route, Routes } from "react-router-dom";
import AppShell from "./components/layout/AppShell";
import { LabDataProvider } from "./state/LabDataContext";
import Dashboard from "./pages/Dashboard";
import LabResults from "./pages/LabResults";
import Trends from "./pages/Trends";
import MLLab from "./pages/MLLab";
import AIAssistant from "./pages/AIAssistant";
import Reports from "./pages/Reports";
import Methodology from "./pages/Methodology";

export default function App() {
  return (
    <LabDataProvider>
      <BrowserRouter>
        <AppShell>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/results" element={<LabResults />} />
            <Route path="/trends" element={<Trends />} />
            <Route path="/ml-lab" element={<MLLab />} />
            <Route path="/assistant" element={<AIAssistant />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/methodology" element={<Methodology />} />
          </Routes>
        </AppShell>
      </BrowserRouter>
    </LabDataProvider>
  );
}

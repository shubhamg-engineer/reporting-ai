import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { PersonaProvider } from './context/PersonaContext';
import Sidebar from './components/layout/Sidebar';
import Header from './components/layout/Header';
import Dashboard from './pages/Dashboard';
import KPIs from './pages/KPIs';
import Narratives from './pages/Narratives';
import NLQuery from './pages/NLQuery';
import Alerts from './pages/Alerts';
import Briefings from './pages/Briefings';
import BoardPack from './pages/BoardPack';
import BudgetVsActual from './pages/BudgetVsActual';
import DepartmentAnalytics from './pages/DepartmentAnalytics';
import DataSources from './pages/DataSources';
import './App.css';

function App() {
  return (
    <PersonaProvider>
      <Router>
        <div className="app-container">
          <Sidebar />
          <main className="main-content">
            <Header />
            <div className="page-content">
              <Routes>
                <Route path="/"            element={<Dashboard />} />
                <Route path="/kpis"        element={<KPIs />} />
                <Route path="/budget"      element={<BudgetVsActual />} />
                <Route path="/departments" element={<DepartmentAnalytics />} />
                <Route path="/narratives"  element={<Narratives />} />
                <Route path="/query"       element={<NLQuery />} />
                <Route path="/alerts"      element={<Alerts />} />
                <Route path="/briefings"   element={<Briefings />} />
                <Route path="/boardpack"   element={<BoardPack />} />
                <Route path="/sources"     element={<DataSources />} />
                <Route path="/settings"    element={<div className="glass padding-2">Settings — Coming Soon</div>} />
              </Routes>
            </div>
          </main>
        </div>
      </Router>
    </PersonaProvider>
  );
}

export default App;

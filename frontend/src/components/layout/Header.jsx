import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { User, Search, Bell } from 'lucide-react';
import { usePersona } from '../../context/PersonaContext';
import './Header.css';

export default function Header() {
  const { persona, setPersona } = usePersona();
  const navigate = useNavigate();
  const [unreadAlerts, setUnreadAlerts] = useState(0);

  const personas = ['CEO', 'CFO', 'Finance Team', 'Operations Lead', 'Board'];

  useEffect(() => {
    // Connect to WebSocket for live alerts
    const ws = new WebSocket('ws://localhost:8000/api/v1/ws/alerts');
    
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'NEW_ALERT') {
          setUnreadAlerts(prev => prev + 1);
        }
      } catch (err) {
        console.error("WS parsing error:", err);
      }
    };

    return () => {
      ws.close();
    };
  }, []);

  const handleSearchClick = () => {
    navigate('/query');
  };

  const handleAlertsClick = () => {
    setUnreadAlerts(0); // Clear badge on click
    navigate('/alerts');
  };

  return (
    <header className="top-header">
      <div className="header-search" onClick={handleSearchClick} style={{ cursor: 'pointer' }}>
        <Search size={20} className="search-icon" />
        <input type="text" placeholder="Ask the Reporting AI..." readOnly />
      </div>
      
      <div className="header-actions">
        <div className="persona-selector">
          <span className="persona-label">Viewing As:</span>
          <select value={persona} onChange={(e) => setPersona(e.target.value)}>
            {personas.map(p => <option key={p} value={p}>{p}</option>)}
          </select>
        </div>
        
        <button className="icon-btn" onClick={handleAlertsClick}>
          <Bell size={20} />
          {unreadAlerts > 0 && <span className="badge">{unreadAlerts}</span>}
        </button>
        
        <div className="user-profile">
          <User size={24} />
        </div>
      </div>
    </header>
  );
}

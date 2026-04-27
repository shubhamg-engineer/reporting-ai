import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard, FileText, Bell, Settings, PieChart,
  MessageSquare, Calendar, Presentation, BarChart2,
  Building2, Database
} from 'lucide-react';
import './Sidebar.css';

const NAV_SECTIONS = [
  {
    label: 'Overview',
    items: [
      { name: 'Dashboard',    path: '/',           icon: <LayoutDashboard size={18} /> },
      { name: 'KPI Explorer', path: '/kpis',       icon: <PieChart size={18} /> },
    ],
  },
  {
    label: 'Analytics',
    items: [
      { name: 'Budget vs Actual', path: '/budget',      icon: <BarChart2 size={18} /> },
      { name: 'Departments',      path: '/departments', icon: <Building2 size={18} /> },
      { name: 'Data Sources',     path: '/sources',     icon: <Database size={18} /> },
    ],
  },
  {
    label: 'Intelligence',
    items: [
      { name: 'AI Narratives', path: '/narratives', icon: <FileText size={18} /> },
      { name: 'Ask AI',        path: '/query',      icon: <MessageSquare size={18} /> },
      { name: 'Alerts',        path: '/alerts',     icon: <Bell size={18} /> },
    ],
  },
  {
    label: 'Reports',
    items: [
      { name: 'Briefings',  path: '/briefings', icon: <Calendar size={18} /> },
      { name: 'Board Pack', path: '/boardpack', icon: <Presentation size={18} /> },
    ],
  },
  {
    label: 'System',
    items: [
      { name: 'Settings', path: '/settings', icon: <Settings size={18} /> },
    ],
  },
];

export default function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar-logo">
        <div className="logo-icon" />
        <div className="logo-text">
          <h2>Reporting AI</h2>
          <span>Financial Intelligence</span>
        </div>
      </div>

      <nav className="sidebar-nav">
        {NAV_SECTIONS.map(section => (
          <div key={section.label} className="nav-section">
            <p className="nav-section-label">{section.label}</p>
            {section.items.map(item => (
              <NavLink
                key={item.name}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
              >
                <span className="nav-icon">{item.icon}</span>
                <span>{item.name}</span>
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
    </aside>
  );
}

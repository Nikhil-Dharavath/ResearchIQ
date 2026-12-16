
import {
  LayoutDashboard,
  Building2,
  Search,
  ClipboardCheck,
  Bell,
  Plus,
  Users,
  Clock,
  Zap,
} from 'lucide-react'

import StatCard from './components/StatCard'
import './App.css'

function App() {
  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">T</div>
          <span>TenderIQ</span>
        </div>

        <div className="nav-section">
          <p className="nav-label">WORKSPACE</p>

          <a className="nav-item active" href="#">
            <LayoutDashboard size={18} /> Overview
          </a>

          <a className="nav-item" href="#">
            <Building2 size={18} /> Companies
          </a>

          <a className="nav-item" href="#">
            <Search size={18} /> Research
          </a>

          <a className="nav-item" href="#">
            <ClipboardCheck size={18} /> Qualification
          </a>
        </div>

        <div className="sidebar-bottom">
          <div className="user-profile">
            <div className="avatar">N</div>
            <div>
              <strong>Workspace Admin</strong>
              <small>Administrator</small>
            </div>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <span className="breadcrumb">Workspace / Overview</span>

          <div className="topbar-right">
            <button className="notification" aria-label="Notifications">
              <Bell size={19} />
            </button>
            <div className="avatar">N</div>
          </div>
        </header>

        <section className="dashboard">
          <div className="page-heading">
            <div>
              <h1>Overview</h1>
              <p>Here's what's happening with your sales intelligence.</p>
            </div>

            <button className="primary-button">
              <Plus size={16} />
              Add Company
            </button>
          </div>

          <div className="stats-grid">
            <StatCard
              title="Companies Researched"
              value="24"
              description="Total companies in workspace"
              icon={Building2}
            />

            <StatCard
              title="Qualified Prospects"
              value="12"
              description="Ready for review"
              icon={Users}
            />

            <StatCard
              title="Pending Review"
              value="7"
              description="Awaiting human verification"
              icon={Clock}
            />

            <StatCard
              title="Research Runs"
              value="31"
              description="Total research executions"
              icon={Zap}
            />
          </div>

          <div className="content-panel">
            <div className="panel-heading">
              <div>
                <h2>Recent Companies</h2>
                <p>Recently researched companies in your workspace.</p>
              </div>

              <button className="secondary-button">View all</button>
            </div>

            <div className="empty-state">
              <div className="empty-icon">▤</div>
              <h3>No live company data yet</h3>
              <p>We'll connect this dashboard to your FastAPI backend.</p>
            </div>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App

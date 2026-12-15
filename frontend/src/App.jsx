import {
  BarChart3,
  Bell,
  Briefcase,
  ClipboardList,
  HardHat,
  PlusCircle,
  Search,
  UserCog,
  Users,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import { EmployerMatchesView } from "./components/EmployerMatchesView";
import { EngagementsView } from "./components/EngagementsView";
import { EvaluationView } from "./components/EvaluationView";
import { NotificationsDrawer } from "./components/NotificationsDrawer";
import { PostJobView } from "./components/PostJobView";
import { ReportModal } from "./components/ReportModal";
import { RoleSwitcherModal } from "./components/RoleSwitcherModal";
import { WorkerJobsView } from "./components/WorkerJobsView";
import { WorkerProfileView } from "./components/WorkerProfileView";

export default function App() {
  const [taxonomy, setTaxonomy] = useState({ sectors: [], skills: [] });
  const [localities, setLocalities] = useState([]);
  const [demoProfiles, setDemoProfiles] = useState({ workers: [], employers: [] });
  const [activeAccount, setActiveAccount] = useState(null);
  const [activeTab, setActiveTab] = useState("discover");

  const [workerProfile, setWorkerProfile] = useState(null);
  const [workerRecs, setWorkerRecs] = useState(null);
  const [employerProfile, setEmployerProfile] = useState(null);
  const [employerJobs, setEmployerJobs] = useState([]);
  const [selectedJobId, setSelectedJobId] = useState(null);

  const [engagements, setEngagements] = useState([]);
  const [notifications, setNotifications] = useState([]);

  const [sectorFilter, setSectorFilter] = useState("");
  const [minWageFilter, setMinWageFilter] = useState(0);

  const [switcherOpen, setSwitcherOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [reportTarget, setReportTarget] = useState(null);
  const [toast, setToast] = useState(null);
  const [bootError, setBootError] = useState("");

  const showToast = useCallback((message, isError = false) => {
    setToast({ message, isError });
    window.setTimeout(() => setToast(null), 3600);
  }, []);

  const loadBootstrap = useCallback(async () => {
    try {
      const [tax, locs, demo] = await Promise.all([
        api.getTaxonomy(),
        api.getLocalities(),
        api.getDemoProfiles(),
      ]);
      setTaxonomy(tax);
      setLocalities(locs);
      setDemoProfiles(demo);
      setBootError("");

      setActiveAccount((prev) => {
        if (prev) return prev;
        const firstWorker = demo.workers[0];
        if (!firstWorker) return null;
        return {
          role: "worker",
          profile_id: firstWorker.profile_id,
          user_id: firstWorker.user_id,
          name: firstWorker.name,
        };
      });
    } catch (err) {
      setBootError(
        `Cannot reach FastAPI backend (${err.message}). Start uvicorn on port 8000.`
      );
    }
  }, []);

  const refreshActiveWorkspace = useCallback(async () => {
    if (!activeAccount) return;
    try {
      const notifsPromise = api.listNotifications(activeAccount.user_id);

      if (activeAccount.role === "worker") {
        const [profile, recs, engs, notifs] = await Promise.all([
          api.getWorker(activeAccount.profile_id, activeAccount.user_id),
          api.getWorkerRecommendations(activeAccount.profile_id, {
            sector: sectorFilter,
            min_wage: minWageFilter > 0 ? minWageFilter : undefined,
          }),
          api.listEngagements({ worker_id: activeAccount.profile_id }),
          notifsPromise,
        ]);
        setWorkerProfile(profile);
        setWorkerRecs(recs);
        setEngagements(engs);
        setNotifications(notifs);
      } else {
        const [emp, jobs, engs, notifs] = await Promise.all([
          api.getEmployer(activeAccount.profile_id, activeAccount.user_id),
          api.listJobs({ employer_id: activeAccount.profile_id }),
          api.listEngagements({ employer_id: activeAccount.profile_id }),
          notifsPromise,
        ]);
        setEmployerProfile(emp);
        setEmployerJobs(jobs);
        setEngagements(engs);
        setNotifications(notifs);
        setSelectedJobId((prev) =>
          jobs.length > 0 && !jobs.some((j) => j.id === prev) ? jobs[0].id : prev
        );
      }
    } catch (err) {
      showToast(err.message, true);
    }
  }, [activeAccount, sectorFilter, minWageFilter, showToast]);

  useEffect(() => {
    loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    refreshActiveWorkspace();
  }, [refreshActiveWorkspace]);

  const handleSelectAccount = (account) => {
    setActiveAccount(account);
    setActiveTab("discover");
    setSelectedJobId(null);
  };

  const handleProfileCreated = async (newAccount) => {
    const demo = await api.getDemoProfiles();
    setDemoProfiles(demo);
    handleSelectAccount(newAccount);
    showToast(`Welcome, ${newAccount.name}!`);
  };

  const handleMarkRead = async (notifId) => {
    await api.markNotificationRead(notifId);
    setNotifications((prev) =>
      prev.map((n) => (n.id === notifId ? { ...n, is_read: true } : n))
    );
  };

  const handleMarkAllRead = async () => {
    if (!activeAccount) return;
    await api.markAllNotificationsRead(activeAccount.user_id);
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const tabs =
    activeAccount?.role === "employer"
      ? [
          { id: "discover", label: "Matches", icon: Users },
          { id: "post_job", label: "Post Job", icon: PlusCircle },
          { id: "requests", label: "Requests", icon: ClipboardList },
          { id: "eval", label: "Match Lab", icon: BarChart3 },
        ]
      : [
          { id: "discover", label: "Jobs", icon: Search },
          { id: "requests", label: "My Work", icon: ClipboardList },
          { id: "profile", label: "Profile", icon: UserCog },
          { id: "eval", label: "Match Lab", icon: BarChart3 },
        ];

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand-block">
            <div className="brand-badge">
              <HardHat size={20} />
            </div>
            <div>
              <h1>Local Worker</h1>
              <span className="brand-sub">Bhatkal Daily-Wage Skill Portal</span>
            </div>
          </div>

          <div className="topbar-actions">
            {activeAccount && (
              <button
                type="button"
                className="role-pill-btn"
                onClick={() => setSwitcherOpen(true)}
              >
                {activeAccount.role === "worker" ? (
                  <HardHat size={15} />
                ) : (
                  <Briefcase size={15} />
                )}
                <span>
                  <strong>{activeAccount.name}</strong> ({activeAccount.role})
                </span>
                <span className="switch-tag">Switch</span>
              </button>
            )}

            <button
              type="button"
              className="notif-btn"
              onClick={() => setNotifOpen(true)}
              aria-label="Notifications"
            >
              <Bell size={19} />
              {unreadCount > 0 && <span className="notif-badge">{unreadCount}</span>}
            </button>
          </div>
        </div>
      </header>

      <nav className="desktop-nav" aria-label="Primary navigation">
        <div className="desktop-nav-inner">
          {tabs.map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                className={`nav-tab ${activeTab === tab.id ? "active" : ""}`}
                onClick={() => setActiveTab(tab.id)}
              >
                <Icon size={17} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </nav>

      <main className="main-content">
        {bootError ? (
          <div className="card alert-error">
            <p>{bootError}</p>
            <button type="button" className="btn-primary" onClick={loadBootstrap}>
              Retry Connection
            </button>
          </div>
        ) : !activeAccount ? (
          <div className="card">Loading Bhatkal Skill Portal...</div>
        ) : activeTab === "eval" ? (
          <EvaluationView onToast={showToast} />
        ) : activeTab === "requests" ? (
          <EngagementsView
            role={activeAccount.role}
            engagements={engagements}
            onRefresh={refreshActiveWorkspace}
            onToast={showToast}
          />
        ) : activeAccount.role === "worker" ? (
          activeTab === "profile" ? (
            <WorkerProfileView
              workerData={workerProfile}
              taxonomy={taxonomy}
              localities={localities}
              onSaved={refreshActiveWorkspace}
              onToast={showToast}
            />
          ) : (
            <WorkerJobsView
              workerData={workerProfile}
              recommendations={workerRecs}
              taxonomy={taxonomy}
              sectorFilter={sectorFilter}
              onSectorChange={setSectorFilter}
              minWageFilter={minWageFilter}
              onMinWageChange={setMinWageFilter}
              onRefresh={refreshActiveWorkspace}
              onOpenReport={setReportTarget}
              onToast={showToast}
            />
          )
        ) : activeTab === "post_job" ? (
          <PostJobView
            employerData={employerProfile}
            taxonomy={taxonomy}
            localities={localities}
            onJobCreated={async (jobId) => {
              setSelectedJobId(jobId);
              await refreshActiveWorkspace();
              setActiveTab("discover");
            }}
            onToast={showToast}
          />
        ) : (
          <EmployerMatchesView
            employerJobs={employerJobs}
            selectedJobId={selectedJobId}
            onSelectJobId={setSelectedJobId}
            onRefreshAll={refreshActiveWorkspace}
            onOpenReport={setReportTarget}
            onGoToPostJob={() => setActiveTab("post_job")}
            onToast={showToast}
          />
        )}
      </main>

      <nav className="mobile-bottom-nav" aria-label="Mobile navigation">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              type="button"
              className={`bottom-tab ${activeTab === tab.id ? "active" : ""}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <Icon size={20} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </nav>

      <RoleSwitcherModal
        isOpen={switcherOpen}
        onClose={() => setSwitcherOpen(false)}
        demoProfiles={demoProfiles}
        activeAccount={activeAccount}
        onSelectAccount={handleSelectAccount}
        taxonomy={taxonomy}
        localities={localities}
        onProfileCreated={handleProfileCreated}
      />

      <NotificationsDrawer
        isOpen={notifOpen}
        onClose={() => setNotifOpen(false)}
        notifications={notifications}
        onMarkRead={handleMarkRead}
        onMarkAllRead={handleMarkAllRead}
      />

      <ReportModal
        target={reportTarget}
        reporterUserId={activeAccount?.user_id}
        onClose={() => setReportTarget(null)}
        onSubmitted={() => showToast("Safety report submitted for review.")}
      />

      {toast && (
        <div
          className={`toast ${toast.isError ? "toast-error" : "toast-ok"}`}
          role="status"
        >
          {toast.message}
        </div>
      )}
    </div>
  );
}

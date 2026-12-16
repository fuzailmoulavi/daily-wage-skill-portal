import {
  BarChart3,
  Bell,
  Briefcase,
  Building2,
  ClipboardList,
  Compass,
  HardHat,
  PlusCircle,
  RefreshCw,
  Search,
  TrendingUp,
  UserCog,
  Users,
  WifiOff,
} from "lucide-react";
import { Suspense, lazy, useCallback, useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "./api/client";
import { EmployerMatchesView } from "./components/EmployerMatchesView";
import { EngagementsView } from "./components/EngagementsView";
import { NotificationsDrawer } from "./components/NotificationsDrawer";
import { PostJobView } from "./components/PostJobView";
import { ReportModal, type ReportTarget } from "./components/ReportModal";
import { RoleSwitcherModal } from "./components/RoleSwitcherModal";
import { SkeletonCards } from "./components/SkeletonCards";
import { WorkerJobsView } from "./components/WorkerJobsView";
import { WorkerProfileView } from "./components/WorkerProfileView";
import type {
  AccountSummary,
  AuthTokenResponse,
  ClientProfile,
  DemoProfiles,
  EmployerProfile,
  Engagement,
  Job,
  Locality,
  MatchingContextType,
  NotificationItem,
  ProfessionalProfile,
  ProfessionalRecommendationsResponse,
  Project,
  QueuedAction,
  Taxonomy,
  WorkerProfile,
  WorkerRecommendationsResponse,
} from "./types";
import {
  getOfflineQueue,
  removeQueuedAction,
  useDebouncedValue,
} from "./utils/offline";

const ClientProjectsView = lazy(() => import("./components/ClientProjectsView"));
const PostProjectView = lazy(() => import("./components/PostProjectView"));
const ProfessionalProjectsView = lazy(
  () => import("./components/ProfessionalProjectsView")
);
const ProfessionalProfileView = lazy(
  () => import("./components/ProfessionalProfileView")
);
const EvaluationView = lazy(() => import("./components/EvaluationView"));
const ForecastView = lazy(() => import("./components/ForecastView"));
const PreferencesModal = lazy(() => import("./components/PreferencesModal"));

export default function App() {
  const [taxonomy, setTaxonomy] = useState<Taxonomy>({
    sectors: [],
    skills: [],
    professional_specializations: [],
    standard_qualifications: [],
    standard_licenses: [],
  });
  const [localities, setLocalities] = useState<Locality[]>([]);
  const [demoProfiles, setDemoProfiles] = useState<DemoProfiles>({
    workers: [],
    employers: [],
    clients: [],
    professionals: [],
  });

  const [activeAccount, setActiveAccount] = useState<AccountSummary | null>(null);
  const [activeTab, setActiveTab] = useState<string>("discover");

  const [workerProfile, setWorkerProfile] = useState<WorkerProfile | null>(null);
  const [workerRecs, setWorkerRecs] = useState<WorkerRecommendationsResponse | null>(null);
  const [employerProfile, setEmployerProfile] = useState<EmployerProfile | null>(null);
  const [employerJobs, setEmployerJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);

  const [clientProfile, setClientProfile] = useState<ClientProfile | null>(null);
  const [clientProjects, setClientProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [profProfile, setProfProfile] = useState<ProfessionalProfile | null>(null);
  const [profRecs, setProfRecs] = useState<ProfessionalRecommendationsResponse | null>(null);

  const [engagements, setEngagements] = useState<Engagement[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const [sectorFilter, setSectorFilter] = useState("");
  const [minWageFilter, setMinWageFilter] = useState(0);
  const [specFilter, setSpecFilter] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const debouncedSearch = useDebouncedValue(searchQuery, 300);

  const [switcherOpen, setSwitcherOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [prefsOpen, setPrefsOpen] = useState(false);
  const [prefVersion, setPrefVersion] = useState(0);
  const [reportTarget, setReportTarget] = useState<ReportTarget | null>(null);

  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const [queuedActions, setQueuedActions] = useState<QueuedAction[]>(getOfflineQueue());
  const [toast, setToast] = useState<{ message: string; isError: boolean } | null>(null);
  const [bootError, setBootError] = useState("");

  const showToast = useCallback((message: string, isError = false) => {
    setToast({ message, isError });
    window.setTimeout(() => setToast(null), 3600);
  }, []);

  const syncOfflineQueue = useCallback(async () => {
    const queue = getOfflineQueue();
    if (queue.length === 0 || !navigator.onLine) return;
    let synced = 0;
    for (const item of queue) {
      try {
        if (item.endpoint === "/engagements" && item.method === "POST") {
          await api.createEngagement(item.body);
        }
        removeQueuedAction(item.id);
        synced += 1;
      } catch {
        // Leave item if still failing transiently or remove on 4xx conflict
        removeQueuedAction(item.id);
      }
    }
    setQueuedActions(getOfflineQueue());
    if (synced > 0) {
      showToast(`Synced ${synced} offline submission(s)!`);
    }
  }, [showToast]);

  useEffect(() => {
    const onOnline = () => {
      setIsOnline(true);
      syncOfflineQueue();
    };
    const onOffline = () => setIsOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [syncOfflineQueue]);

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

      let account: AccountSummary | null = null;
      if (getStoredToken()) {
        try {
          account = await api.getMe();
        } catch {
          setStoredToken(null);
        }
      }
      if (!account && demo.workers[0]) {
        const auth = await api.demoLogin(demo.workers[0].account_id);
        setStoredToken(auth.access_token);
        account = auth.account;
      }
      setActiveAccount(account);
    } catch (err) {
      setBootError(
        `Cannot reach FastAPI backend (${
          err instanceof Error ? err.message : "offline"
        }). Start uvicorn on port 8000.`
      );
    }
  }, []);

  const refreshActiveWorkspace = useCallback(async () => {
    if (!activeAccount) return;
    try {
      const [notifs, engs] = await Promise.all([
        api.listNotifications(),
        api.listEngagements(),
      ]);
      setNotifications(notifs);
      setEngagements(engs);

      if (activeAccount.role === "worker") {
        const [profile, recs] = await Promise.all([
          api.getWorker(activeAccount.profile_id),
          api.getWorkerRecommendations(activeAccount.profile_id, {
            sector: sectorFilter,
            min_wage: minWageFilter > 0 ? minWageFilter : undefined,
            search: debouncedSearch,
          }),
        ]);
        setWorkerProfile(profile);
        setWorkerRecs(recs);
      } else if (activeAccount.role === "employer") {
        const [emp, jobs] = await Promise.all([
          api.getEmployer(activeAccount.profile_id),
          api.listJobs({ employer_id: activeAccount.profile_id }),
        ]);
        setEmployerProfile(emp);
        setEmployerJobs(jobs);
        setSelectedJobId((prev) =>
          jobs.length > 0 && !jobs.some((j) => j.id === prev) ? jobs[0].id : prev
        );
      } else if (activeAccount.role === "client") {
        const [cli, projects] = await Promise.all([
          api.getClient(activeAccount.profile_id),
          api.listProjects({ client_id: activeAccount.profile_id }),
        ]);
        setClientProfile(cli);
        setClientProjects(projects);
        setSelectedProjectId((prev) =>
          projects.length > 0 && !projects.some((p) => p.id === prev)
            ? projects[0].id
            : prev
        );
      } else if (activeAccount.role === "professional") {
        const [prof, recs] = await Promise.all([
          api.getProfessional(activeAccount.profile_id),
          api.getProfessionalRecommendations(activeAccount.profile_id, {
            specialization: specFilter,
            search: debouncedSearch,
          }),
        ]);
        setProfProfile(prof);
        setProfRecs(recs);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Refresh failed", true);
    }
  }, [
    activeAccount,
    sectorFilter,
    minWageFilter,
    specFilter,
    debouncedSearch,
    showToast,
  ]);

  useEffect(() => {
    loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    refreshActiveWorkspace();
  }, [refreshActiveWorkspace, prefVersion]);

  const handleAuthenticated = async (auth: AuthTokenResponse) => {
    setStoredToken(auth.access_token);
    setActiveAccount(auth.account);
    setActiveTab("discover");
    setSelectedJobId(null);
    setSelectedProjectId(null);
    setSearchQuery("");
    const demo = await api.getDemoProfiles();
    setDemoProfiles(demo);
    showToast(`Signed in as ${auth.account.full_name} (${auth.account.role})`);
  };

  const handleMarkRead = async (notifId: number) => {
    await api.markNotificationRead(notifId);
    setNotifications((prev) =>
      prev.map((n) => (n.id === notifId ? { ...n, is_read: true } : n))
    );
  };

  const handleMarkAllRead = async () => {
    await api.markAllNotificationsRead();
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;
  const matchingContext: MatchingContextType =
    activeAccount?.role === "client" || activeAccount?.role === "professional"
      ? "professional_project"
      : "daily_wage";

  const roleIcon =
    activeAccount?.role === "worker"
      ? HardHat
      : activeAccount?.role === "employer"
      ? Briefcase
      : activeAccount?.role === "client"
      ? Building2
      : Compass;
  const ActiveRoleIcon = roleIcon;

  const tabs =
    activeAccount?.role === "employer"
      ? [
          { id: "discover", label: "Matches", icon: Users },
          { id: "post_job", label: "Post Job", icon: PlusCircle },
          { id: "requests", label: "Requests", icon: ClipboardList },
          { id: "forecast", label: "Forecast", icon: TrendingUp },
          { id: "eval", label: "Match Lab", icon: BarChart3 },
        ]
      : activeAccount?.role === "client"
      ? [
          { id: "discover", label: "Projects", icon: Building2 },
          { id: "post_project", label: "New Project", icon: PlusCircle },
          { id: "requests", label: "Teams", icon: ClipboardList },
          { id: "forecast", label: "Forecast", icon: TrendingUp },
          { id: "eval", label: "Match Lab", icon: BarChart3 },
        ]
      : activeAccount?.role === "professional"
      ? [
          { id: "discover", label: "Projects", icon: Search },
          { id: "requests", label: "Proposals", icon: ClipboardList },
          { id: "profile", label: "Portfolio", icon: UserCog },
          { id: "forecast", label: "Forecast", icon: TrendingUp },
          { id: "eval", label: "Match Lab", icon: BarChart3 },
        ]
      : [
          { id: "discover", label: "Jobs", icon: Search },
          { id: "requests", label: "My Work", icon: ClipboardList },
          { id: "profile", label: "Profile", icon: UserCog },
          { id: "forecast", label: "Forecast", icon: TrendingUp },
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
              <span className="brand-sub">
                Multi-Role Skill &amp; Project Marketplace
              </span>
            </div>
          </div>

          <div className="topbar-actions">
            {activeAccount && (
              <button
                type="button"
                className="role-pill-btn"
                onClick={() => setSwitcherOpen(true)}
              >
                <ActiveRoleIcon size={15} />
                <span>
                  <strong>{activeAccount.full_name}</strong> ({activeAccount.role})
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

      {(!isOnline || queuedActions.length > 0) && (
        <div className="offline-bar">
          <div className="offline-bar-inner">
            <span className="row-gap-sm">
              <WifiOff size={15} />
              {!isOnline
                ? "Offline mode — cached data shown; new submissions are queued."
                : `${queuedActions.length} offline action(s) pending sync.`}
            </span>
            {isOnline && queuedActions.length > 0 && (
              <button
                type="button"
                className="btn-ghost-sm"
                onClick={() => syncOfflineQueue().then(refreshActiveWorkspace)}
              >
                <RefreshCw size={13} /> Sync Now
              </button>
            )}
          </div>
        </div>
      )}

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
          <SkeletonCards count={2} />
        ) : (
          <Suspense fallback={<SkeletonCards count={2} />}>
            {activeTab === "eval" ? (
              <EvaluationView onToast={showToast} />
            ) : activeTab === "forecast" ? (
              <ForecastView onToast={showToast} />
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
                  searchQuery={searchQuery}
                  onSearchChange={setSearchQuery}
                  queuedActions={queuedActions}
                  onQueueUpdated={() => setQueuedActions(getOfflineQueue())}
                  onOpenPreferences={() => setPrefsOpen(true)}
                  onRefresh={refreshActiveWorkspace}
                  onOpenReport={setReportTarget}
                  onToast={showToast}
                />
              )
            ) : activeAccount.role === "employer" ? (
              activeTab === "post_job" ? (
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
                  onOpenPreferences={() => setPrefsOpen(true)}
                  prefVersion={prefVersion}
                  onRefreshAll={refreshActiveWorkspace}
                  onOpenReport={setReportTarget}
                  onGoToPostJob={() => setActiveTab("post_job")}
                  onToast={showToast}
                />
              )
            ) : activeAccount.role === "client" ? (
              activeTab === "post_project" ? (
                <PostProjectView
                  clientData={clientProfile}
                  taxonomy={taxonomy}
                  localities={localities}
                  onProjectCreated={async (projectId) => {
                    setSelectedProjectId(projectId);
                    await refreshActiveWorkspace();
                    setActiveTab("discover");
                  }}
                  onToast={showToast}
                />
              ) : (
                <ClientProjectsView
                  clientProjects={clientProjects}
                  selectedProjectId={selectedProjectId}
                  onSelectProjectId={setSelectedProjectId}
                  onOpenPreferences={() => setPrefsOpen(true)}
                  prefVersion={prefVersion}
                  onRefreshAll={refreshActiveWorkspace}
                  onOpenReport={setReportTarget}
                  onGoToPostProject={() => setActiveTab("post_project")}
                  onToast={showToast}
                />
              )
            ) : activeTab === "profile" ? (
              <ProfessionalProfileView
                professionalData={profProfile}
                taxonomy={taxonomy}
                localities={localities}
                onSaved={refreshActiveWorkspace}
                onToast={showToast}
              />
            ) : (
              <ProfessionalProjectsView
                professionalData={profProfile}
                recommendations={profRecs}
                taxonomy={taxonomy}
                specFilter={specFilter}
                onSpecChange={setSpecFilter}
                searchQuery={searchQuery}
                onSearchChange={setSearchQuery}
                onOpenPreferences={() => setPrefsOpen(true)}
                onRefresh={refreshActiveWorkspace}
                onOpenReport={setReportTarget}
                onToast={showToast}
              />
            )}
          </Suspense>
        )}
      </main>

      <nav className="mobile-bottom-nav-5" aria-label="Mobile navigation">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              type="button"
              className={`bottom-tab ${activeTab === tab.id ? "active" : ""}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <Icon size={19} />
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
        onAuthenticated={handleAuthenticated}
        taxonomy={taxonomy}
        localities={localities}
      />

      <NotificationsDrawer
        isOpen={notifOpen}
        onClose={() => setNotifOpen(false)}
        notifications={notifications}
        onMarkRead={handleMarkRead}
        onMarkAllRead={handleMarkAllRead}
      />

      <Suspense fallback={null}>
        {prefsOpen && (
          <PreferencesModal
            isOpen={prefsOpen}
            context={matchingContext}
            onClose={() => setPrefsOpen(false)}
            onSaved={async () => {
              setPrefVersion((v) => v + 1);
            }}
            onToast={showToast}
          />
        )}
      </Suspense>

      <ReportModal
        target={reportTarget}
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

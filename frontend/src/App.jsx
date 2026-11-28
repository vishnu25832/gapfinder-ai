
import {
  lazy,
  Suspense,
  useEffect,
  useState
} from "react";

import {
  BrainCircuit,
  LayoutDashboard,
  BookOpen,
  FileText,
  ClipboardList,
  BarChart3,
  Target,
  LogOut,
  Menu,
  X,
  TrendingUp,
  Award,
  Clock,
  LoaderCircle,
  LockKeyhole,
  User,
  AlertCircle,
  RefreshCw
} from "lucide-react";

import {
  loginStudent,
  logoutStudent,
  getAnalysis,
  getQuizHistory,
  getTopics
} from "./api";

import "./App.css";

// =========================================================
// LAZY-LOADED COMPONENTS
// =========================================================

const DashboardChart = lazy(() => import("./DashboardChart"));
const Documents = lazy(() => import("./Documents"));
const Topics = lazy(() => import("./Topics"));
const DiagnosticQuiz = lazy(() => import("./DiagnosticQuiz"));
const Analytics = lazy(() => import("./Analytics"));
const Recommendations = lazy(() => import("./Recommendations"));

// =========================================================
// NAVIGATION
// =========================================================

const navigation = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "documents", label: "Documents", icon: FileText },
  { id: "topics", label: "Topics", icon: BookOpen },
  { id: "quiz", label: "Diagnostic Quiz", icon: ClipboardList },
  { id: "analytics", label: "Analytics", icon: BarChart3 },
  { id: "recommendations", label: "Recommendations", icon: Target }
];

// =========================================================
// PAGE LOADER
// =========================================================

function PageLoader() {
  return (
    <div className="loading-state">
      <LoaderCircle className="spin" size={32} />
      <p>Loading page...</p>
    </div>
  );
}

// =========================================================
// LOGIN
// =========================================================

function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();

    setError("");
    setLoading(true);

    try {
      await loginStudent(username, password);
      onLogin();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        "Unable to log in. Check your credentials."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-decoration">
        <div className="decoration-circle circle-one" />
        <div className="decoration-circle circle-two" />

        <div className="login-brand">
          <div className="brand-icon large">
            <BrainCircuit size={30} />
          </div>

          <h1>GapFinder AI</h1>
          <p>Understand your gaps. Improve your performance.</p>
        </div>
      </div>

      <div className="login-panel">
        <form className="login-card" onSubmit={handleSubmit}>
          <div className="login-heading">
            <span className="eyebrow">STUDENT PORTAL</span>
            <h2>Welcome back</h2>
            <p>Sign in to continue your learning journey.</p>
          </div>

          <label htmlFor="username">Username</label>

          <div className="input-wrapper">
            <User size={18} />

            <input
              id="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter your username"
              required
            />
          </div>

          <label htmlFor="password">Password</label>

          <div className="input-wrapper">
            <LockKeyhole size={18} />

            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              required
            />
          </div>

          {error && (
            <div className="error-message">
              <AlertCircle size={17} />
              {error}
            </div>
          )}

          <button
            className="primary-button login-button"
            disabled={loading}
          >
            {loading ? "Signing in..." : "Sign in"}
          </button>

          <p className="login-footer">
            AI-powered diagnostic study assistant
          </p>
        </form>
      </div>
    </div>
  );
}

// =========================================================
// DASHBOARD
// =========================================================

function DashboardContent({ student }) {
  const [analysis, setAnalysis] = useState(null);
  const [history, setHistory] = useState([]);
  const [topics, setTopics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = async () => {
    setLoading(true);
    setError("");

    try {
      const results = await Promise.allSettled([
        getAnalysis(),
        getQuizHistory(),
        getTopics()
      ]);

      if (results[0].status === "fulfilled") {
        setAnalysis(results[0].value);
      } else {
        throw results[0].reason;
      }

      if (results[1].status === "fulfilled") {
        const data = results[1].value;

        setHistory(
          Array.isArray(data)
            ? data
            : data.history || data.attempts || []
        );
      }

      if (results[2].status === "fulfilled") {
        const data = results[2].value;

        setTopics(
          Array.isArray(data)
            ? data
            : data.topics || []
        );
      }
    } catch (err) {
      if (err.response?.status === 401) {
        logoutStudent();
        window.location.reload();
        return;
      }

      setError(
        err.response?.data?.detail ||
        "Unable to load dashboard."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const accuracy = analysis?.overall_accuracy ?? 0;
  const topicPerformance = analysis?.topic_performance || [];
  const recommendations = analysis?.recommendations || [];
  const progress = analysis?.progress || {};

  const chartData = [...history].reverse().map((item, index) => ({
    attempt: `Quiz ${index + 1}`,
    accuracy: Number(item.accuracy) || 0
  }));

  return (
    <>
      <div className="topbar">
        <div>
          <span className="topbar-label">LEARNING OVERVIEW</span>
          <h1>Dashboard</h1>
        </div>

        <button className="refresh-button" onClick={loadDashboard}>
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {loading ? (
        <div className="loading-state">
          <LoaderCircle className="spin" size={32} />
          <p>Loading your learning analytics...</p>
        </div>
      ) : (
        <>
          <section className="welcome-section">
            <div>
              <span className="eyebrow">YOUR LEARNING SPACE</span>
              <h2>
                Welcome back, {student?.username || "Student"}!
              </h2>
              <p>
                Here's an overview of your learning performance.
              </p>
            </div>

            <div className="welcome-icon">
              <BrainCircuit size={44} />
            </div>
          </section>

          <section className="stats-grid">
            <StatCard
              label="Overall Accuracy"
              value={`${accuracy}%`}
              icon={<Target size={21} />}
              color="purple"
            />

            <StatCard
              label="Quiz Attempts"
              value={analysis?.total_attempts ?? 0}
              icon={<ClipboardList size={21} />}
              color="blue"
            />

            <StatCard
              label="Questions Answered"
              value={analysis?.total_questions ?? 0}
              icon={<BookOpen size={21} />}
              color="green"
            />

            <StatCard
              label="Topics Assessed"
              value={topicPerformance.length}
              icon={<Award size={21} />}
              color="orange"
            />
          </section>

          <section className="dashboard-grid">
            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Performance Overview</h3>
                  <p>Your quiz accuracy over time</p>
                </div>

                <TrendingUp className="muted-icon" />
              </div>

              {chartData.length ? (
                <Suspense fallback={<PageLoader />}>
                  <DashboardChart data={chartData} />
                </Suspense>
              ) : (
                <EmptyState text="Complete a quiz to see your performance trend." />
              )}
            </div>

            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Proficiency Level</h3>
                  <p>Your current learning level</p>
                </div>

                <Award className="muted-icon" />
              </div>

              <div className="proficiency-content">
                <div className="proficiency-score">
                  {accuracy}%
                </div>

                <h2>
                  {analysis?.proficiency || "Not Assessed"}
                </h2>

                <p>
                  Based on {analysis?.total_attempts ?? 0} quiz attempts.
                </p>
              </div>

              <div className="progress-track">
                <div
                  className="progress-fill"
                  style={{ width: `${accuracy}%` }}
                />
              </div>
            </div>
          </section>

          <section className="dashboard-grid">
            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Topic Performance</h3>
                  <p>Performance across assessed topics</p>
                </div>

                <BookOpen className="muted-icon" />
              </div>

              {topicPerformance.length ? (
                topicPerformance.map((topic) => (
                  <div className="topic-row" key={topic.topic_id}>
                    <div className="topic-details">
                      <strong>{topic.topic_name}</strong>
                      <span>{topic.proficiency}</span>
                    </div>

                    <div className="topic-score">
                      <strong>{topic.accuracy}%</strong>

                      <div className="mini-progress">
                        <div
                          style={{ width: `${topic.accuracy}%` }}
                        />
                      </div>
                    </div>
                  </div>
                ))
              ) : (
                <EmptyState text="No topic performance available." />
              )}
            </div>

            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h3>Learning Progress</h3>
                  <p>Topic-wise progress tracking</p>
                </div>

                <TrendingUp className="muted-icon" />
              </div>

              <div className="trend-value">
                {progress.change > 0 ? "+" : ""}
                {progress.change ?? 0}%
              </div>

              <span className="trend-label">
                {progress.trend || "No data"}
              </span>

              {(progress.topic_progress || []).map((item) => (
                <div
                  className="progress-topic"
                  key={item.topic_id}
                >
                  <span>{item.topic_name}</span>
                  <strong>{item.trend}</strong>
                </div>
              ))}
            </div>
          </section>

          <section className="panel recommendations-panel">
            <div className="panel-heading">
              <div>
                <h3>Personalized Recommendations</h3>
                <p>
                  Suggested next steps based on your performance
                </p>
              </div>

              <Target className="muted-icon" />
            </div>

            {recommendations.length ? (
              recommendations.map((item) => (
                <div
                  className="recommendation-item"
                  key={item.topic_id}
                >
                  <div className="recommendation-icon">
                    <BookOpen size={20} />
                  </div>

                  <div className="recommendation-body">
                    <div className="recommendation-title">
                      <strong>{item.topic_name}</strong>

                      <span className={`priority ${item.priority}`}>
                        {item.priority} priority
                      </span>
                    </div>

                    <p>{item.action}</p>

                    {item.study_materials?.map((source, index) => (
                      <p key={`${source.filename}-${index}`}>
                        <FileText size={13} />
                        {source.filename} · Page {source.page}
                      </p>
                    ))}
                  </div>
                </div>
              ))
            ) : (
              <EmptyState text="No recommendations available." />
            )}
          </section>

          <section className="panel history-panel">
            <div className="panel-heading">
              <div>
                <h3>Recent Quiz Activity</h3>
                <p>Your previous quiz attempts</p>
              </div>

              <Clock className="muted-icon" />
            </div>

            {history.length ? (
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      <th>Topic</th>
                      <th>Questions</th>
                      <th>Correct</th>
                      <th>Accuracy</th>
                      <th>Date</th>
                    </tr>
                  </thead>

                  <tbody>
                    {history.slice(0, 5).map((item, index) => (
                      <tr key={item.attempt_id || index}>
                        <td>{item.topic_name || "Unknown topic"}</td>
                        <td>{item.total_questions}</td>
                        <td>{item.correct_answers}</td>
                        <td>
                          <span className="accuracy-badge">
                            {item.accuracy}%
                          </span>
                        </td>
                        <td>
                          {item.attempted_at
                            ? new Date(item.attempted_at).toLocaleDateString()
                            : "Unavailable"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState text="No quiz attempts recorded yet." />
            )}
          </section>

          <footer className="dashboard-footer">
            <span>
              GapFinder AI · AI-powered diagnostic study assistant
            </span>

            <span>
              {topics.length} syllabus topics available
            </span>
          </footer>
        </>
      )}
    </>
  );
}

// =========================================================
// REUSABLE COMPONENTS
// =========================================================

function StatCard({ label, value, icon, color }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon ${color}`}>
        {icon}
      </div>

      <div>
        <span>{label}</span>
        <strong>{value}</strong>
      </div>
    </div>
  );
}

function EmptyState({ text }) {
  return (
    <div className="empty-state">
      {text}
    </div>
  );
}

// =========================================================
// MAIN APPLICATION
// =========================================================

function App() {
  const [authenticated, setAuthenticated] = useState(
    Boolean(localStorage.getItem("gapfinder_token"))
  );

  const [student, setStudent] = useState(() => {
    try {
      return JSON.parse(
        localStorage.getItem("gapfinder_student") || "null"
      );
    } catch {
      return null;
    }
  });

  const [activePage, setActivePage] = useState("dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogin = () => {
    setStudent(
      JSON.parse(
        localStorage.getItem("gapfinder_student") || "null"
      )
    );

    setAuthenticated(true);
  };

  const handleLogout = () => {
    logoutStudent();
    setStudent(null);
    setAuthenticated(false);
    setActivePage("dashboard");
  };

  if (!authenticated) {
    return <Login onLogin={handleLogin} />;
  }

  const pageTitles = {
    dashboard: "Dashboard",
    documents: "Documents",
    topics: "Topics",
    quiz: "Diagnostic Quiz",
    analytics: "Analytics",
    recommendations: "Recommendations"
  };

  return (
    <div className="app-layout">
      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="sidebar-brand">
          <div className="brand-icon">
            <BrainCircuit size={23} />
          </div>

          <div>
            <h2>GapFinder AI</h2>
            <span>STUDY INTELLIGENCE</span>
          </div>

          <button
            className="mobile-close"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={20} />
          </button>
        </div>

        <div className="nav-label">WORKSPACE</div>

        <nav className="sidebar-nav">
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`nav-item ${activePage === id ? "active" : ""}`}
              onClick={() => {
                setActivePage(id);
                setSidebarOpen(false);
              }}
            >
              <Icon size={19} />
              {label}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="profile-card">
            <div className="avatar">
              {student?.username?.charAt(0).toUpperCase() || "S"}
            </div>

            <div className="profile-info">
              <strong>{student?.username || "Student"}</strong>
              <span>Student account</span>
            </div>
          </div>

          <button
            className="logout-button"
            onClick={handleLogout}
          >
            <LogOut size={18} />
            Sign out
          </button>
        </div>
      </aside>

      {sidebarOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <main className="main-content">
        <header className="topbar">
          <button
            className="mobile-menu"
            onClick={() => setSidebarOpen(true)}
          >
            <Menu size={22} />
          </button>

          <div>
            <span className="topbar-label">LEARNING WORKSPACE</span>
            <h1>{pageTitles[activePage]}</h1>
          </div>
        </header>

        {activePage === "dashboard" && (
          <DashboardContent student={student} />
        )}

        <Suspense fallback={<PageLoader />}>
          {activePage === "documents" && <Documents />}
          {activePage === "topics" && <Topics />}
          {activePage === "quiz" && <DiagnosticQuiz />}
          {activePage === "analytics" && <Analytics />}
          {activePage === "recommendations" && <Recommendations />}
        </Suspense>
      </main>
    </div>
  );
}

export default App;

import { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";

import {
  Activity,
  Award,
  Target,
  TrendingUp,
  TrendingDown,
  Minus,
  AlertCircle,
  LoaderCircle,
  BookOpen,
  BrainCircuit,
} from "lucide-react";

import { getAnalysis, getQuizHistory } from "./api";

function Analytics() {
  const [analysis, setAnalysis] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    loadAnalytics();
  }, []);

  const loadAnalytics = async () => {
    setLoading(true);
    setError("");

    try {
      const [analysisData, historyData] = await Promise.all([
        getAnalysis(),
        getQuizHistory(),
      ]);

      setAnalysis(analysisData);

      const attempts = Array.isArray(historyData)
        ? historyData
        : historyData.history || historyData.attempts || [];

      setHistory(attempts);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load analytics. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="analytics-loading">
        <LoaderCircle className="spin" size={30} />
        <p>Analyzing your learning performance...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="analytics-page">
        <div className="analytics-error">
          <AlertCircle size={19} />
          <span>{error}</span>
          <button onClick={loadAnalytics}>Retry</button>
        </div>
      </div>
    );
  }

  const topicPerformance = analysis?.topic_performance || [];
  const difficultyAnalysis = analysis?.difficulty_analysis || {};
  const weakTopics = analysis?.weak_topics || [];
  const progress = analysis?.progress || {};

  const trendData = [...history]
    .reverse()
    .map((item, index) => ({
      attempt: `Quiz ${index + 1}`,
      accuracy: Number(item.accuracy) || 0,
      topic: item.topic_name || "Unknown topic",
    }));

  const topicChartData = topicPerformance.map((topic) => ({
    topic:
      topic.topic_name.length > 22
        ? `${topic.topic_name.slice(0, 22)}...`
        : topic.topic_name,
    accuracy: Number(topic.accuracy) || 0,
  }));

  const difficultyChartData = ["easy", "medium", "hard"]
    .filter((level) => difficultyAnalysis[level])
    .map((level) => ({
      difficulty: level.charAt(0).toUpperCase() + level.slice(1),
      accuracy: Number(difficultyAnalysis[level].accuracy) || 0,
      questions: difficultyAnalysis[level].total_questions,
      correct: difficultyAnalysis[level].correct_answers,
    }));

  const trend = progress.trend || "Insufficient data";
  const change = Number(progress.change) || 0;

  const TrendIcon =
    trend === "Improving"
      ? TrendingUp
      : trend === "Declining"
      ? TrendingDown
      : Minus;

  return (
    <div className="analytics-page">
      <div className="analytics-heading">
        <div>
          <span className="eyebrow">PERFORMANCE INSIGHTS</span>
          <h2>Learning Analytics</h2>
          <p>
            Understand your performance, strengths, and areas that need
            improvement.
          </p>
        </div>

        <button className="analytics-refresh" onClick={loadAnalytics}>
          <Activity size={16} />
          Refresh
        </button>
      </div>

      {/* Overview cards */}
      <section className="analytics-stats">
        <AnalyticsStat
          label="Overall Accuracy"
          value={`${analysis?.overall_accuracy ?? 0}%`}
          icon={<Target size={21} />}
          color="purple"
        />

        <AnalyticsStat
          label="Quiz Attempts"
          value={analysis?.total_attempts ?? 0}
          icon={<BookOpen size={21} />}
          color="blue"
        />

        <AnalyticsStat
          label="Correct Answers"
          value={analysis?.correct_answers ?? 0}
          icon={<Award size={21} />}
          color="green"
        />

        <AnalyticsStat
          label="Proficiency"
          value={analysis?.proficiency || "Not Assessed"}
          icon={<BrainCircuit size={21} />}
          color="orange"
        />
      </section>

      {/* Trend and progress */}
      <section className="analytics-grid">
        <div className="panel analytics-panel">
          <div className="panel-heading">
            <div>
              <h3>Performance Trend</h3>
              <p>Accuracy across your quiz attempts</p>
            </div>
            <TrendingUp className="muted-icon" />
          </div>

          {trendData.length > 0 ? (
            <div className="analytics-chart">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trendData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="attempt" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip
                    formatter={(value) => [`${value}%`, "Accuracy"]}
                    labelFormatter={(label) => label}
                  />
                  <Area
                    type="monotone"
                    dataKey="accuracy"
                    stroke="#8064e9"
                    fill="#8064e930"
                    strokeWidth={3}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <AnalyticsEmpty text="Complete a quiz to view your performance trend." />
          )}
        </div>

        <div className="panel analytics-panel">
          <div className="panel-heading">
            <div>
              <h3>Learning Progress</h3>
              <p>Comparison between recent attempts</p>
            </div>
            <TrendIcon className="muted-icon" />
          </div>

          <div className="analytics-trend-card">
            <div
              className={`analytics-trend-value ${
                change > 0
                  ? "positive"
                  : change < 0
                  ? "negative"
                  : ""
              }`}
            >
              {change > 0 ? "+" : ""}
              {change}%
            </div>

            <strong>{trend}</strong>

            <p>
              {trend === "Insufficient data"
                ? "Complete more quizzes to compare your progress."
                : "Average change across topics with comparable attempts."}
            </p>
          </div>
        </div>
      </section>

      {/* Topic performance */}
      <section className="analytics-grid">
        <div className="panel analytics-panel">
          <div className="panel-heading">
            <div>
              <h3>Topic-wise Performance</h3>
              <p>Accuracy across assessed topics</p>
            </div>
            <BookOpen className="muted-icon" />
          </div>

          {topicChartData.length > 0 ? (
            <div className="analytics-chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topicChartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="topic" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip
                    formatter={(value) => [`${value}%`, "Accuracy"]}
                  />
                  <Bar
                    dataKey="accuracy"
                    fill="#8064e9"
                    radius={[6, 6, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <AnalyticsEmpty text="No topic performance data available." />
          )}
        </div>

        <div className="panel analytics-panel">
          <div className="panel-heading">
            <div>
              <h3>Topic Performance Details</h3>
              <p>Accuracy and proficiency by topic</p>
            </div>
            <Target className="muted-icon" />
          </div>

          {topicPerformance.length > 0 ? (
            <div className="analytics-topic-list">
              {topicPerformance.map((topic) => (
                <div className="analytics-topic-item" key={topic.topic_id}>
                  <div className="analytics-topic-info">
                    <strong>{topic.topic_name}</strong>
                    <span>{topic.proficiency}</span>
                  </div>

                  <div className="analytics-topic-score">
                    <strong>{topic.accuracy}%</strong>
                    <div className="analytics-mini-track">
                      <div
                        style={{
                          width: `${Math.min(
                            100,
                            Math.max(0, topic.accuracy)
                          )}%`,
                        }}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <AnalyticsEmpty text="No assessed topics yet." />
          )}
        </div>
      </section>

      {/* Difficulty analysis */}
      <section className="panel analytics-panel">
        <div className="panel-heading">
          <div>
            <h3>Difficulty-wise Analysis</h3>
            <p>How you perform at different question difficulty levels</p>
          </div>
          <BrainCircuit className="muted-icon" />
        </div>

        {difficultyChartData.length > 0 ? (
          <>
            <div className="analytics-chart difficulty-chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={difficultyChartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="difficulty" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip
                    formatter={(value) => [`${value}%`, "Accuracy"]}
                  />
                  <Bar
                    dataKey="accuracy"
                    fill="#8064e9"
                    radius={[6, 6, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="difficulty-summary">
              {difficultyChartData.map((item) => (
                <div className="difficulty-card" key={item.difficulty}>
                  <span>{item.difficulty}</span>
                  <strong>{item.accuracy}%</strong>
                  <small>
                    {item.correct}/{item.questions} correct
                  </small>
                </div>
              ))}
            </div>
          </>
        ) : (
          <AnalyticsEmpty text="Difficulty analysis will appear after quiz attempts." />
        )}
      </section>

      {/* Weak topics */}
      <section className="panel analytics-panel">
        <div className="panel-heading">
          <div>
            <h3>Areas Requiring Improvement</h3>
            <p>Topics with accuracy below 70%</p>
          </div>
          <AlertCircle className="muted-icon" />
        </div>

        {weakTopics.length > 0 ? (
          <div className="weak-topic-list">
            {weakTopics.map((topic) => (
              <div className="weak-topic-item" key={topic.topic_id}>
                <div>
                  <strong>{topic.topic_name}</strong>
                  <p>
                    {topic.accuracy}% accuracy · {topic.total_attempts}{" "}
                    attempts
                  </p>
                </div>
                <span>{topic.accuracy}%</span>
              </div>
            ))}
          </div>
        ) : (
          <div className="analytics-success">
            <Award size={23} />
            <div>
              <strong>No weak topics identified</strong>
              <p>
                Your assessed topics currently have accuracy of 70% or higher.
              </p>
            </div>
          </div>
        )}
      </section>

      {/* Topic progress */}
      <section className="panel analytics-panel">
        <div className="panel-heading">
          <div>
            <h3>Topic Progress Tracking</h3>
            <p>Comparison of your two most recent attempts per topic</p>
          </div>
          <Activity className="muted-icon" />
        </div>

        {progress.topic_progress?.length > 0 ? (
          <div className="analytics-progress-list">
            {progress.topic_progress.map((item) => (
              <div
                className="analytics-progress-item"
                key={item.topic_id}
              >
                <div>
                  <strong>{item.topic_name}</strong>
                  <span>{item.trend}</span>
                </div>

                <strong
                  className={
                    item.change > 0
                      ? "positive"
                      : item.change < 0
                      ? "negative"
                      : ""
                  }
                >
                  {item.trend === "Insufficient data"
                    ? "Not enough data"
                    : `${item.change > 0 ? "+" : ""}${item.change}%`}
                </strong>
              </div>
            ))}
          </div>
        ) : (
          <AnalyticsEmpty text="No topic progress available yet." />
        )}
      </section>
    </div>
  );
}

function AnalyticsStat({ label, value, icon, color }) {
  return (
    <div className="analytics-stat-card">
      <div className={`analytics-stat-icon ${color}`}>{icon}</div>
      <div>
        <span>{label}</span>
        <strong>{value}</strong>
      </div>
    </div>
  );
}

function AnalyticsEmpty({ text }) {
  return <div className="analytics-empty">{text}</div>;
}

export default Analytics;
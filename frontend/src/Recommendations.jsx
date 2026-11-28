import { useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  FileText,
  GraduationCap,
  LoaderCircle,
  RefreshCw,
  Target,
  TrendingUp,
} from "lucide-react";

import { getAnalysis } from "./api";

function Recommendations() {
  const [recommendations, setRecommendations] = useState([]);
  const [weakTopics, setWeakTopics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    loadRecommendations();
  }, []);

  const loadRecommendations = async () => {
    setLoading(true);
    setError("");

    try {
      const data = await getAnalysis();

      setRecommendations(data?.recommendations || []);
      setWeakTopics(data?.weak_topics || []);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load your recommendations."
      );
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="recommendations-loading">
        <LoaderCircle className="spin" size={30} />
        <p>Preparing your personalized study plan...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="recommendations-page">
        <div className="recommendations-error">
          <AlertCircle size={19} />
          <span>{error}</span>
          <button onClick={loadRecommendations}>Retry</button>
        </div>
      </div>
    );
  }

  const highPriority = recommendations.filter(
    (item) => item.priority === "high"
  ).length;

  const mediumPriority = recommendations.filter(
    (item) => item.priority === "medium"
  ).length;

  const lowPriority = recommendations.filter(
    (item) => item.priority === "low"
  ).length;

  return (
    <div className="recommendations-page">
      <div className="recommendations-heading">
        <div>
          <span className="eyebrow">PERSONALIZED LEARNING PLAN</span>
          <h2>Recommendations</h2>
          <p>
            Focus on the topics that need attention and follow the suggested
            actions to improve your performance.
          </p>
        </div>

        <button
          className="recommendations-refresh"
          onClick={loadRecommendations}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {/* Summary */}
      <section className="recommendation-summary">
        <div className="recommendation-summary-card">
          <div className="recommendation-summary-icon purple">
            <Target size={21} />
          </div>
          <div>
            <strong>{recommendations.length}</strong>
            <span>Total Recommendations</span>
          </div>
        </div>

        <div className="recommendation-summary-card">
          <div className="recommendation-summary-icon red">
            <AlertCircle size={21} />
          </div>
          <div>
            <strong>{highPriority}</strong>
            <span>High Priority</span>
          </div>
        </div>

        <div className="recommendation-summary-card">
          <div className="recommendation-summary-icon orange">
            <TrendingUp size={21} />
          </div>
          <div>
            <strong>{mediumPriority}</strong>
            <span>Medium Priority</span>
          </div>
        </div>

        <div className="recommendation-summary-card">
          <div className="recommendation-summary-icon green">
            <CheckCircle2 size={21} />
          </div>
          <div>
            <strong>{lowPriority}</strong>
            <span>Low Priority</span>
          </div>
        </div>
      </section>

      {/* Weak areas */}
      <section className="panel recommendations-section">
        <div className="panel-heading">
          <div>
            <h3>Topics Requiring Attention</h3>
            <p>Topics with less than 70% accuracy</p>
          </div>
          <AlertCircle className="muted-icon" />
        </div>

        {weakTopics.length > 0 ? (
          <div className="recommendation-weak-list">
            {weakTopics.map((topic) => (
              <div className="recommendation-weak-item" key={topic.topic_id}>
                <div>
                  <strong>{topic.topic_name}</strong>
                  <span>
                    {topic.correct_answers}/{topic.total_questions} correct
                    answers
                  </span>
                </div>
                <strong className="recommendation-weak-score">
                  {topic.accuracy}%
                </strong>
              </div>
            ))}
          </div>
        ) : (
          <div className="recommendations-success">
            <CheckCircle2 size={22} />
            <div>
              <strong>No weak topics identified</strong>
              <p>
                Your assessed topics currently have at least 70% accuracy.
              </p>
            </div>
          </div>
        )}
      </section>

      {/* Personalized recommendations */}
      <section className="recommendations-section">
        <div className="recommendations-section-heading">
          <div>
            <h3>Your Study Recommendations</h3>
            <p>Suggested actions based on your diagnostic performance</p>
          </div>
          <GraduationCap className="muted-icon" />
        </div>

        {recommendations.length > 0 ? (
          <div className="recommendation-cards">
            {recommendations.map((item, index) => (
              <article
                className="recommendation-card"
                key={item.topic_id}
              >
                <div className="recommendation-card-top">
                  <div className="recommendation-topic-icon">
                    <BookOpen size={21} />
                  </div>

                  <div className="recommendation-topic-heading">
                    <span>TOPIC {index + 1}</span>
                    <h3>{item.topic_name}</h3>
                  </div>

                  <span
                    className={`recommendation-priority ${item.priority}`}
                  >
                    {item.priority} priority
                  </span>
                </div>

                <div className="recommendation-performance">
                  <div>
                    <span>Current accuracy</span>
                    <strong>{item.accuracy}%</strong>
                  </div>

                  <div>
                    <span>Recommended difficulty</span>
                    <strong className="difficulty-label">
                      {item.recommended_difficulty}
                    </strong>
                  </div>
                </div>

                <div className="recommendation-action">
                  <Target size={18} />
                  <div>
                    <strong>Recommended action</strong>
                    <p>{item.action}</p>
                  </div>
                </div>

                <div className="recommendation-materials">
                  <div className="recommendation-material-heading">
                    <FileText size={18} />
                    <strong>Relevant Study Materials</strong>
                  </div>

                  {item.study_materials?.length > 0 ? (
                    <div className="recommendation-material-list">
                      {item.study_materials.map((source, sourceIndex) => (
                        <div
                          className="recommendation-material-item"
                          key={`${source.filename}-${source.page}-${sourceIndex}`}
                        >
                          <FileText size={16} />
                          <div>
                            <strong>{source.filename}</strong>
                            <span>Page {source.page}</span>
                            {source.content && (
                              <p>{source.content}</p>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="recommendation-no-material">
                      No relevant study material was retrieved for this topic.
                    </p>
                  )}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="panel recommendations-empty">
            <BookOpen size={32} />
            <h3>No recommendations available</h3>
            <p>
              Complete a diagnostic quiz to generate personalized study
              recommendations.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}

export default Recommendations;
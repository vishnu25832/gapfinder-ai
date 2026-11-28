
import { useEffect, useState } from "react";
import {
  BookOpen,
  RefreshCw,
  LoaderCircle,
  AlertCircle,
  CheckCircle2,
  FileText,
  Layers,
  GraduationCap,
} from "lucide-react";

import { getTopics, generateTopics } from "./api";

function Topics() {
  const [topics, setTopics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadTopics = async () => {
    setLoading(true);
    setError("");

    try {
      const result = await getTopics();
      setTopics(result.topics || []);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to load topics."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTopics();
  }, []);

  const handleGenerate = async () => {
    setGenerating(true);
    setError("");
    setMessage("");

    try {
      const result = await generateTopics();
      setMessage(result.message || "Topic map generated successfully.");
      await loadTopics();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        "Topic generation failed. Check that a syllabus is uploaded."
      );
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="page-content">
      <div className="page-heading topics-heading">
        <div>
          <span className="eyebrow">SYLLABUS INTELLIGENCE</span>
          <h2>Topics</h2>
          <p>Generate and explore your syllabus topic map.</p>
        </div>

        <button
          className="primary-button generate-topic-button"
          onClick={handleGenerate}
          disabled={generating}
        >
          {generating ? (
            <>
              <LoaderCircle className="spin" size={17} />
              Generating...
            </>
          ) : (
            <>
              <RefreshCw size={17} />
              Generate Topic Map
            </>
          )}
        </button>
      </div>

      <section className="topic-summary-grid">
        <div className="topic-summary-card">
          <div className="topic-summary-icon purple">
            <Layers size={22} />
          </div>
          <div>
            <span>Total Topics</span>
            <strong>{topics.length}</strong>
          </div>
        </div>

        <div className="topic-summary-card">
          <div className="topic-summary-icon blue">
            <BookOpen size={22} />
          </div>
          <div>
            <span>Main Topics</span>
            <strong>
              {topics.filter((topic) => !topic.parent_topic).length}
            </strong>
          </div>
        </div>

        <div className="topic-summary-card">
          <div className="topic-summary-icon green">
            <FileText size={22} />
          </div>
          <div>
            <span>Topics with Sources</span>
            <strong>
              {topics.filter((topic) => topic.sources?.length > 0).length}
            </strong>
          </div>
        </div>
      </section>

      {message && (
        <div className="topic-message">
          <CheckCircle2 size={18} />
          {message}
        </div>
      )}

      {error && (
        <div className="document-error">
          <AlertCircle size={18} />
          {error}
        </div>
      )}

      <section className="panel topics-panel">
        <div className="panel-heading">
          <div>
            <h3>Generated Topic Map</h3>
            <p>Topics extracted from your uploaded syllabus.</p>
          </div>
          <GraduationCap className="muted-icon" size={23} />
        </div>

        {loading ? (
          <div className="loading-state">
            <LoaderCircle className="spin" size={28} />
            <p>Loading topics...</p>
          </div>
        ) : topics.length === 0 ? (
          <div className="topics-empty">
            <BookOpen size={38} />
            <h3>No topics available</h3>
            <p>
              Upload a syllabus document and generate your topic map
              to get started.
            </p>
          </div>
        ) : (
          <div className="topics-list">
            {topics.map((topic) => (
              <article className="topic-card" key={topic.id}>
                <div className="topic-card-header">
                  <div className="topic-card-icon">
                    <BookOpen size={20} />
                  </div>

                  <div className="topic-card-title">
                    <h4>{topic.name}</h4>
                    {topic.parent_topic && (
                      <span>Under: {topic.parent_topic}</span>
                    )}
                  </div>

                  <div className="frequency-badge">
                    Exam frequency: {topic.exam_frequency ?? 0}
                  </div>
                </div>

                <div className="topic-sources">
                  <strong>
                    <FileText size={15} />
                    Source references ({topic.sources?.length || 0})
                  </strong>

                  {topic.sources?.length ? (
                    <ul>
                      {topic.sources.map((source, index) => (
                        <li key={`${source.filename}-${source.page}-${index}`}>
                          {source.filename} · Page {source.page}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p>No source references available.</p>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export default Topics;
